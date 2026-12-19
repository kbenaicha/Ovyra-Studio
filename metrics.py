"""Mesures descriptives. Une cellule d'annotation vide n'est jamais un zéro."""

import json
from collections import defaultdict
from statistics import mean
from eval import key, write, read
from audit import sha
from responses import estimate_usd


def avg(values):
    values = list(values)
    return mean(values) if values else None


def binary(annotation, field):
    v = annotation.get(field, "")
    if v in ("0", "1"):
        return int(v)
    if v != "":
        raise ValueError(f"{field} doit valoir 0, 1 ou être vide")
    return None


def recall(r, union=False):
    gold = set(json.loads(r["expected_passages"]))
    found = list(dict.fromkeys(json.loads(r["retrieved"])))
    if gold and int(r["level"]) > 0:
        return len(gold.intersection(found if union else found[:5])) / len(gold)
    return None


def evidence_ids(row):
    ids = set(json.loads(row["retrieved"]))
    for item in json.loads(row["trace"]):
        result = item["result"]
        for p in result if isinstance(result, list) else [result]:
            if isinstance(p, dict) and p.get("id") and "error" not in p:
                ids.add(p["id"])
    return ids


def score_rows(rows, annotations):
    ann = {key(a): a for a in annotations}
    scored = []
    for r in rows:
        case, level, trial = key(r)
        a = ann.get(key(r), {})
        correct = binary(a, "correct")
        multi = level >= 2 and r["kind"] == "multi"
        factual = level > 0 and r["kind"] in ("multi", "document")
        citations = set(json.loads(r["citations"]))
        missing = citations - evidence_ids(r)
        faith = binary(a, "faithful") if factual else None
        citation = binary(a, "citation_correct") if factual else None
        if citation == 1 and (not citations or missing):
            raise ValueError(
                f"{case} N{level} essai {trial} · citation absente ou non présentée au modèle"
            )
        success = binary(a, "task_success") if multi else None
        if success == 1 and correct != 1:
            raise ValueError(
                f"{case} N{level} essai {trial} · une tâche réussie exige une réponse correcte"
            )
        scored.append(
            dict(
                case=case,
                level=level,
                trial=trial,
                kind=r["kind"],
                correct=correct,
                abstention=(
                    int(correct == 1 and r["status"] == "unknown")
                    if r["kind"] == "unknown" and correct is not None
                    else None
                ),
                clarification=(
                    int(correct == 1 and r["status"] == "clarify")
                    if r["kind"] == "ambiguous" and correct is not None
                    else None
                ),
                recall_at_5=recall(r),
                recall_union=recall(r, True),
                faithful=faith,
                citation_correct=citation,
                task_success=success,
                unsupported_ids=" ".join(sorted(missing)),
                comment=a.get("comment", ""),
                pending=(
                    correct is None
                    or (factual and (citation is None or faith is None))
                    or (multi and success is None)
                ),
            )
        )
    return scored


def pass_three(group, field):
    if sorted(x["trial"] for x in group) != [1, 2, 3] or any(
        x[field] is None for x in group
    ):
        return None
    return int(all(x[field] == 1 for x in group))


def budget(rows):
    costs = [
        float(r["estimated_usd"])
        for r in rows
        if r.get("estimated_usd") not in (None, "")
    ]
    attempts = [event for r in rows for event in json.loads(r.get("attempts") or "[]")]
    unpriced = len(rows) - len(costs)
    # Une panne peut survenir après plusieurs tours déjà facturables.
    # Les événements sans usage restent inconnus, sans compter deux fois une ligne complète.
    for r in rows:
        if r.get("estimated_usd") in (None, ""):
            for event in json.loads(r.get("attempts") or "[]"):
                partial = estimate_usd(event)
                if partial is not None:
                    costs.append(partial)
    result = dict(
        known_calls=len(attempts),
        tokens_total=sum(int(r.get("tokens") or 0) for r in rows),
        cost_estimated_usd=round(sum(costs), 10) if costs else None,
        unpriced_rows=unpriced,
    )
    for k in ("input_tokens", "cached_tokens", "cache_write_tokens", "output_tokens"):
        known = [x[k] for x in attempts if x.get(k) is not None]
        result[k] = sum(known) if known else None
    return result


def compare(scored, series):
    groups = defaultdict(list)
    for x in scored:
        groups[x["level"], x["case"]].append(x)
    means = {}
    for (level, case), g in groups.items():
        required = 1 if series == "pilot" or level < 2 else 3
        if len(g) == required and all(x["correct"] is not None for x in g):
            means[level, case] = avg(x["correct"] for x in g)
    paired = []
    for case in sorted(set(r["case"] for r in scored)):
        row = dict(case=case)
        for level in range(4):
            previous = means.get((level - 1, case))
            current = means.get((level, case))
            row[f"N{level}"] = current
            if level:
                row[f"N{level-1}_N{level}"] = (
                    None
                    if previous is None or current is None
                    else (
                        "amélioré"
                        if current > previous
                        else "dégradé" if current < previous else "inchangé"
                    )
                )
        paired.append(row)
    return paired


def compute(rows, annotations, errors, series):
    scored = score_rows(rows, annotations)
    paired = compare(scored, series)
    out = []
    for level in range(4):
        rs = [x for x in rows if int(x["level"]) == level]
        failures = [x for x in errors if int(x["level"]) == level]
        scores = [x for x in scored if x["level"] == level]
        groups = defaultdict(list)
        for x in scores:
            groups[x["case"]].append(x)
        planned = 4 if series == "pilot" else 40 if level < 2 else 120
        metric = dict(
            level=level,
            completed=len(rs),
            planned=planned,
            pending_annotations=sum(x["pending"] for x in scores),
            technical_errors=len(failures),
            latency=avg(float(x["latency"]) for x in rs),
            tokens=avg(
                int(x["tokens"]) for x in rs if str(x.get("usage_complete")) != "False"
            ),
            failed_latency=sum(float(x.get("latency") or 0) for x in failures),
            failed_tokens=sum(int(x.get("tokens") or 0) for x in failures),
            **budget(rs + failures),
        )
        for field in (
            "correct",
            "recall_at_5",
            "recall_union",
            "faithful",
            "citation_correct",
            "abstention",
            "clarification",
            "task_success",
        ):
            values = [x[field] for x in scores if x[field] is not None]
            label = "accuracy" if field == "correct" else field
            metric[label] = avg(values)
            metric[label + "_n"] = len(values)
        metric["accuracy_first"] = avg(
            x["correct"] for x in scores if x["trial"] == 1 and x["correct"] is not None
        )
        for name, field in [("pass3", "task_success"), ("pass3_accuracy", "correct")]:
            vals = [pass_three(g, field) for g in groups.values()] if level >= 2 else []
            vals = [x for x in vals if x is not None]
            metric[name] = avg(vals)
            metric[name + "_n"] = len(vals)
        if level:
            transitions = [p[f"N{level-1}_N{level}"] for p in paired]
            for field, value in [
                ("improved", "amélioré"),
                ("degraded", "dégradé"),
                ("unchanged", "inchangé"),
            ]:
                metric[field] = transitions.count(value)
            metric["paired_cases"] = sum(x is not None for x in transitions)
        wrong = [x for x in scores if x["correct"] == 0]
        metric["wrong"] = len(wrong)
        metric["wrong_commented"] = sum(bool(x["comment"].strip()) for x in wrong)
        metric["errors_to_analyze"] = (
            min(5, len(wrong))
            if len(rs) == planned and metric["accuracy_n"] == planned
            else None
        )
        metric["complete"] = len(rs) == planned and metric["pending_annotations"] == 0
        out.append(metric)
    return out, scored, paired


def chart(path, summary, series):
    """Graphique vectoriel autonome, sans dépendance de rendu ni service externe."""
    from html import escape

    panels = [
        ("accuracy", "Exactitude", True),
        ("recall_at_5", "Recall@5", True),
        ("citation_correct", "Citations correctes", True),
        ("faithful", "Fidélité", True),
        ("abstention", "Abstention correcte", True),
        ("clarification", "Clarification", True),
        ("task_success", "Réussite des tâches", True),
        ("pass3", "Pass³", True),
        ("latency", "Latence moyenne (s)", False),
        ("tokens", "Tokens moyens", False),
    ]
    panels = [x for x in panels if any(m[x[0]] is not None for m in summary)]
    height = 112 + ((len(panels) + 1) // 2) * 204
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="920" height="{height}" viewBox="0 0 920 {height}">',
        '<rect width="100%" height="100%" fill="#f8f6f1"/><g font-family="Helvetica, sans-serif" fill="#243b30">',
    ]

    def label(x, y, t, size=14):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}">{escape(t)}</text>')

    label(26, 38, "Ovyra Studio · " + series, 25)
    label(
        26,
        66,
        " · ".join(
            f"N{m['level']}   {m['completed']}/{m['planned']} essais" for m in summary
        ),
    )
    label(
        26,
        88,
        (
            "Lecture assistée · validation humaine en attente"
            if series.startswith("préannotation")
            else (
                "Données partielles ou pilote"
                if series != "strict" or not all(m["complete"] for m in summary)
                else "Série complète"
            )
        ),
    )
    for j, (k, title, percent) in enumerate(panels):
        x, y = 26 + j % 2 * 451, 128 + j // 2 * 204
        label(x, y, title, 18)
        high = 1 if percent else max(m[k] or 0 for m in summary) or 1
        for i, m in enumerate(summary):
            v = m[k]
            pos = y + 32 + i * 33
            label(x, pos, f"N{i}")
            if v is None:
                label(x + 35, pos, "—")
                continue
            width = 237 * v / high
            parts.append(
                f'<rect x="{x+35}" y="{pos-14}" width="{width:.2f}" height="16" rx="4" fill="#426c54"/>'
            )
            label(x + 282, pos, (f"{v:.1%} · n={m[k+'_n']}" if percent else f"{v:.2f}"))
    path.write_text("\n".join(parts + ["</g></svg>"]))


def details(rows, scored):
    groups = defaultdict(list)
    for r, x in zip(rows, scored):
        category = x["kind"]
        if category == "document":
            category = "guidelines" if x["case"] <= "T05" else "products"
        groups[x["level"], category].append((r, x))
    output = []
    for (level, category), pairs in sorted(groups.items()):
        labels = [x["correct"] for r, x in pairs if x["correct"] is not None]
        rec = [x["recall_at_5"] for r, x in pairs if x["recall_at_5"] is not None]
        found = [
            int(set(json.loads(r["expected_passages"])) <= evidence_ids(r))
            for r, x in pairs
            if x["recall_at_5"] is not None
        ]
        output.append(
            dict(
                level=level,
                category=category,
                n=len(pairs),
                annotated=len(labels),
                successes=sum(labels) if labels else None,
                accuracy=avg(labels),
                recall_at_5=avg(rec),
                all_expected_ids_in_evidence=avg(found),
                tokens=avg(
                    int(r["tokens"])
                    for r, x in pairs
                    if str(r.get("usage_complete")) != "False"
                ),
                latency=avg(float(r["latency"]) for r, x in pairs),
                tool_calls=sum(len(json.loads(r["trace"])) for r, x in pairs),
            )
        )
    return output


def targets(out):
    if not all(m["complete"] for m in out):
        return {"assessed": False}
    gain = out[3]["accuracy"] - out[0]["accuracy"]
    return dict(
        assessed=True,
        accuracy_n3=out[3]["accuracy"],
        accuracy_goal=out[3]["accuracy"] >= 0.85,
        gain_points=round(100 * gain, 6),
        gain_goal=round(gain, 10) >= 0.2,
        abstention_n3=out[3]["abstention"],
        abstention_goal=out[3]["abstention"] >= 0.8,
    )


def summarize(folder, rows, annotations, errors, series, assisted=False):
    out, scored, paired = compute(rows, annotations, errors, series)
    write(folder / "summary.json", out)
    write(folder / "summary.csv", out, list(dict.fromkeys(k for m in out for k in m)))
    write(folder / "scores.csv", scored, list(scored[0]))
    write(folder / "comparison.csv", paired, list(paired[0]))
    review = [
        dict(r, comment=x["comment"]) for r, x in zip(rows, scored) if x["correct"] == 0
    ]
    write(folder / "error_analysis.csv", review, list(rows[0]) + ["comment"])
    detail = details(rows, scored)
    write(folder / "by_category.csv", detail, list(detail[0]))
    if series == "strict":
        write(folder / "targets.json", targets(out))
    label = "préannotation Codex à vérifier" if assisted else series
    chart(folder / "comparison.svg", out, label)
    costs = budget(rows + errors)
    if not assisted:
        write(
            folder / "usage.json",
            {
                "series": series,
                "recorded_trials": budget(rows),
                "technical_failures": budget(errors),
                "total_known": costs,
                "currency": "USD",
                "pricing": "https://developers.openai.com/api/docs/models/gpt-6-luna",
                "note": "Estimation au tarif standard. Le relevé du compte fait foi. Les requêtes sans usage communiqué restent inconnues.",
            },
        )
    print(
        "Série",
        label,
        "· appels tracés",
        costs["known_calls"],
        "· tokens connus",
        costs["tokens_total"],
        "· estimation USD",
        (
            costs["cost_estimated_usd"]
            if costs["cost_estimated_usd"] is not None
            else "indisponible"
        ),
        "· lignes sans tarif calculable",
        costs["unpriced_rows"],
    )
    for m in out:
        print(
            f"N{m['level']} · {m['completed']}/{m['planned']} essais · {m['pending_annotations']} annotations incomplètes · exactitude",
            m["accuracy"] if m["accuracy"] is not None else "indisponible",
        )

    if (
        series == "strict"
        and not assisted
        and (folder / "assisted/annotations.csv").exists()
    ):
        target = folder / "assisted"
        marked = read(target / "annotations.csv")
        if (target / "results.sha256").read_text().strip() != sha(
            folder / "results.csv"
        ) or list(map(key, marked)) != list(map(key, rows)):
            raise ValueError("La préannotation ne correspond pas à cette série.")
        summarize(target, rows, marked, errors, series, assisted=True)
