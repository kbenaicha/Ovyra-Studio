"""Plan par défaut. Les appels API exigent --run et une série explicite."""

import argparse
import csv
import json
import os
import platform
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import version

from audit import D, LEGACY_SHA, frozen_cases, historical, require, sha
from engine import Engine, ROOT, EMBED_REV, CROSS_REV
from responses import MODEL, MAX_STEPS, MAX_REPAIRS, MAX_OUTPUT, TechnicalError, Answer

PILOT = ("T01", "T21", "T31", "T36")
SERIES = ("pilot", "strict", "continuation", "historical")
BASE = [
    "case",
    "kind",
    "level",
    "trial",
    "seed",
    "question",
    "expected",
    "expected_status",
    "expected_passages",
]
MEASURES = [
    "retrieved",
    "trace",
    "tokens",
    "latency",
    "attempts",
    "usage_complete",
    "estimated_usd",
]
FIELDS = BASE + ["answer", "status", "citations"] + MEASURES + ["origin", "error"]
ERRORS = BASE + MEASURES + ["origin", "error", "utc"]
ANNOTATIONS = [
    "case",
    "level",
    "trial",
    "correct",
    "faithful",
    "citation_correct",
    "task_success",
    "comment",
]
PROTOCOL = D / "protocol.json"


def protocol():
    inputs = [
        "engine.py",
        "catalog.py",
        "responses.py",
        "eval.py",
        "audit.py",
        "evaluation/freeze.json",
        "evaluation/rubric.md",
        "data/manifest.json",
        "data/mode.txt",
    ]
    return dict(
        model=MODEL,
        embeddings=EMBED_REV,
        cross_encoder=CROSS_REV,
        top_k=5,
        candidates=20,
        trials=[1, 1, 3, 3],
        pilot=list(PILOT),
        max_steps=MAX_STEPS,
        strict_last_step="answer_only",
        max_repairs=MAX_REPAIRS,
        max_output=MAX_OUTPUT,
        sha256={s: sha(ROOT / s) for s in inputs},
        corpus=json.loads((D / "freeze.json").read_text()),
        original_results=LEGACY_SHA,
        evaluation="Exactitude sur tous les essais. Comparaison sur la moyenne des répétitions par cas. Pass³ sur les 10 multi avec task_success. Recall sur les cinq premiers identifiants distincts et union séparée.",
        costs_usd_per_million=dict(
            input=0.1, output=0.5, cached=0.01, cache_write=0.125
        ),
    )


def runtime():
    return dict(
        python=platform.python_version(),
        packages={
            p: version(p)
            for p in (
                "numpy",
                "torch",
                "sentence-transformers",
                "transformers",
                "openai",
                "pydantic",
                "duckdb",
                "pandas",
            )
        },
    )


def read(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields=None):
    """Un remplacement atomique protège la dernière version en cas d'interruption."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        dir=path.parent,
        encoding="utf-8",
        suffix=".tmp",
        delete=False,
        newline="",
    ) as f:
        if fields is None:
            f.write(
                json.dumps(rows, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            )
        else:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


@contextmanager
def locked(folder):
    import fcntl

    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "run.lock").open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Une exécution utilise déjà ce dossier.")
        yield


def key(r):
    return r["case"], int(r["level"]), int(r["trial"])


def schedule(cases, series):
    for level in range(4):
        for c in cases:
            if series == "pilot" and c["id"] not in PILOT:
                continue
            for t in range(1, 2 if level < 2 or series == "pilot" else 4):
                yield dict(
                    case=c["id"],
                    kind=c["kind"],
                    level=level,
                    trial=t,
                    seed=41 + t,
                    question=c["question"],
                    expected=c["expected"],
                    expected_status=c["status"],
                    expected_passages=json.dumps(c["passages"]),
                )


def validate(rows, plan, series):
    expected = {key(r): r for r in plan}
    seen = set()
    for r in rows:
        k = key(r)
        require(
            k in expected and k not in seen and r["error"] == "",
            "Essai dupliqué, inconnu ou en erreur",
        )
        require(
            all(str(r[f]) == str(expected[k][f]) for f in BASE),
            "Référence différente du gel",
        )
        Answer(
            answer=r["answer"], status=r["status"], citations=json.loads(r["citations"])
        )
        require(
            isinstance(json.loads(r["trace"]), list)
            and isinstance(json.loads(r["retrieved"]), list),
            "Trace invalide",
        )
        require(
            int(r["tokens"]) >= 0 and float(r["latency"]) >= 0, "Télémétrie invalide"
        )
        if r.get("origin") == "historical":
            require(series in ("historical", "continuation"), "Historique incompatible")
        else:
            require(r.get("origin") == series, "Mélange de versions interdit")
            events = json.loads(r["attempts"])
            mode = "json_object" if series == "continuation" else "json_schema"
            require(
                events
                and all(x["format"] == mode for x in events)
                and events[-1]["outcome"] == "ok",
                "Format incompatible",
            )
        seen.add(k)
    return [r for r in plan if key(r) not in seen]


def history(cases):
    return [
        dict(r, origin="historical", attempts="", usage_complete="", estimated_usd="")
        for r in historical(cases)
    ]


def load_series(folder, series, cases):
    path = folder / "results.csv"
    if series == "historical":
        return history(cases)
    if path.exists():
        rows = read(path)
        require((folder / "run.json").exists(), "Métadonnées de série absentes")
        if series == "continuation":
            require(
                rows[:90] == history(cases), "Historique modifié dans la continuation"
            )
        return rows
    return history(cases) if series == "continuation" else []


def annotations(folder, rows):
    path = folder / "annotations.csv"
    existing = read(path)
    indexed = {key(r): r for r in existing}
    require(
        len(indexed) == len(existing) and set(indexed) <= set(map(key, rows)),
        "Annotations dupliquées ou sans essai",
    )
    for a in existing:
        require(set(a) == set(ANNOTATIONS), "En-tête des annotations invalide")
        require(
            all(a[f] in ("", "0", "1") for f in ANNOTATIONS[3:-1]),
            "Annotation attendue vide, 0 ou 1",
        )
    if len(existing) < len(rows):
        existing = [
            indexed.get(key(r), {f: r[f] for f in ANNOTATIONS[:3]}) for r in rows
        ]
        write(path, existing, ANNOTATIONS)
    return read(path)


def serial(stats):
    return {
        k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v
        for k, v in stats.items()
    }


def execute(folder, series, engine, rows, pending, total):
    failures = read(folder / "errors.csv")
    annotations(folder, rows)
    for job in pending:
        n = len(rows)
        bar = "#" * int(25 * n / total)
        print(
            f"[{bar:<25}] {n}/{total} · N{job['level']} · {job['case']}/40 · essai {job['trial']}",
            flush=True,
        )
        try:
            result = engine.ask(job["question"], job["level"], job["seed"])
        except TechnicalError as exc:
            failures.append(
                dict(
                    job,
                    **serial(exc.stats),
                    origin=series,
                    error=exc.kind,
                    utc=datetime.now(timezone.utc).isoformat(),
                )
            )
            write(folder / "errors.csv", failures, ERRORS)
            print(
                f"Interruption technique ({exc.kind}) · essai en attente. Consulter errors.csv."
            )
            return False
        rows.append(dict(job, **serial(result), origin=series, error=""))
        write(folder / "results.csv", rows, FIELDS)
        annotations(folder, rows)
    print(f"[{'#'*25}] {len(rows)}/{total} · série enregistrée")
    return True


def run(folder, series, rows, pending, total):
    require(series != "historical", "L'historique est en lecture seule")
    require(
        PROTOCOL.exists() and json.loads(PROTOCOL.read_text()) == protocol(),
        "Protocole modifié, reprise bloquée",
    )
    if not pending:
        return True
    mode = "json" if series == "continuation" else "strict"
    info = dict(
        series=series, mode=mode, protocol_sha256=sha(PROTOCOL), runtime=runtime()
    )
    meta = folder / "run.json"
    if meta.exists():
        require(
            json.loads(meta.read_text()) == info,
            "Configuration ou version incompatible",
        )
    else:
        write(meta, info)
    engine = Engine(mode=mode)
    # Charger les poids avant les chronos et détecter tout problème local avant de payer.
    engine.prepare_search(True)
    return execute(folder, series, engine, rows, pending, total)


def describe(series, rows, pending):
    maximum = sum((1 if j["level"] < 2 else MAX_STEPS) + MAX_REPAIRS for j in pending)
    print(
        f"{series} · {len(rows)} enregistrés · {len(pending)} restants · {sum(int(r['tokens']) for r in rows):,} tokens enregistrés"
    )
    if pending and series != "historical":
        k = key(pending[0])
        print(
            f"Prochain essai N{k[1]} {k[0]} répétition {k[2]}. Pour finir en un passage, {len(pending)} à {maximum} appels, {MAX_OUTPUT} tokens de sortie maximum par appel. Entrées variables."
        )
    if series == "continuation":
        print(
            "Série exploratoire. Les 90 essais d'origine précèdent la validation renforcée en mode json_object."
        )
    if series == "historical":
        print(
            "Archive incomplète en lecture seule. La reprise en mode JSON se fait dans continuation."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--quick",
        action="store_const",
        dest="series",
        const="pilot",
        help="4 cas × 4 niveaux, séparés",
    )
    group.add_argument("--series", choices=SERIES)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--run", action="store_true", help="Consomme le quota API")
    action.add_argument("--summary", action="store_true", help="Calcul hors ligne")
    args = parser.parse_args()
    cases = frozen_cases()
    if args.run and args.series in (None, "historical"):
        parser.error(
            "Indiquer --quick, --series strict ou --series continuation pour exécuter."
        )
    series = args.series or (
        "strict" if (D / "strict/results.csv").exists() else "historical"
    )
    folder = D / series
    plan = list(schedule(cases, series))
    with locked(folder):
        rows = load_series(folder, series, cases)
        pending = validate(rows, plan, series)
        describe(series, rows, pending)
        if args.run:
            if not run(folder, series, rows, pending, len(plan)):
                raise SystemExit(1)
        if args.summary or args.run:
            if not rows:
                print("Aucun essai à synthétiser.")
                return
            from metrics import summarize

            summarize(
                folder,
                rows,
                annotations(folder, rows),
                read(folder / "errors.csv"),
                series,
            )
        elif not args.series:
            print(
                "Aucun appel. --quick pour le plan du pilote, --summary pour les métriques disponibles."
            )


if __name__ == "__main__":
    main()
