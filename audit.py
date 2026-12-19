"""Audit reproductible, en lecture seule sur le corpus. Aucun appel de génération."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
import pandas as pd
from engine import Engine, ROOT
from responses import Answer, Decision

D = ROOT / "evaluation"
LEGACY_SHA = "a666d07db5b5282ac48a65a67086c9d8362cf8929c9cb0c7af1d20ba16b588d6"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_cases():
    hashes = json.loads((D / "freeze.json").read_text())
    require(
        set(hashes)
        == {"evaluation/test_cases.json", "data/products.json", "data/guidelines.json"},
        "Gel incomplet",
    )
    for path, digest in hashes.items():
        require(sha(ROOT / path) == digest, "Empreinte différente pour " + path)
    cases = json.loads((D / "test_cases.json").read_text())
    require(
        [c["id"] for c in cases] == [f"T{i:02}" for i in range(1, 41)],
        "Identifiants des cas",
    )
    require(
        Counter(c["kind"] for c in cases)
        == dict(document=20, multi=10, unknown=5, ambiguous=5),
        "Répartition des cas",
    )
    return cases


def check_cases(cases, e):
    for c in cases:
        q, expected, refs = c["question"], c["expected"], c["passages"]
        check = lambda ok: require(ok, "Cas incohérent " + c["id"])
        check(
            q and expected and c["rubric"].strip() and all(i in e.docmap for i in refs)
        )
        check(
            c["status"]
            == dict(
                document="answer",
                multi="answer",
                unknown="unknown",
                ambiguous="clarify",
            )[c["kind"]]
        )
        if c["kind"] == "document":
            check(len(refs) == 1)
            i = refs[0]
            if i.startswith("G"):
                check(expected == e.docmap[i]["text"])
            else:
                p = e.byid[i]
                check(
                    i in q
                    and p["nom"] in q
                    and "100 g" in q
                    and p["base"] == "100g"
                    and expected == f"{p['sucres']} g"
                )
        elif c["kind"] == "multi":
            check(len(set(refs)) == len(refs) == 2 and re.findall(r"P\d+", q) == refs)
            grams = int(re.search(r"pour (\d+) g", q)[1])
            check(
                all(e.byid[i]["base"] == "100g" and e.byid[i]["nom"] in q for i in refs)
            )
            # Calcul indépendant de Engine.tool et lecture des deux fiches.
            a, b = refs
            x, y = [round(e.byid[i]["sucres"] * grams / 100, 3) for i in refs]
            winner = a if x < y else b if y < x else "égalité"
            check(expected == f"{a}: {x} g ; {b}: {y} g ; minimum : {winner}")
        else:
            check(not refs)
            if c["kind"] == "unknown":
                check(all(i not in e.byid for i in re.findall(r"P\d+", q)))
                check(
                    not any(k in e.products[0] for k in ("prix", "stock", "pesticides"))
                )
                check(
                    not any(
                        any(term in d["text"] for term in ("ZZZ-404", "XYZ-ABSENT"))
                        for d in e.docs
                    )
                )


def historical(cases):
    path = D / "results.csv"
    require(
        sha(path) == LEGACY_SHA,
        "Fichier historique différent de la sauvegarde initiale",
    )
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    by_case = {c["id"]: c for c in cases}
    seen = set()
    for r in rows:
        key = (r["case"], int(r["level"]), int(r["trial"]))
        c = by_case[r["case"]]
        require(
            key not in seen
            and not r["error"]
            and key[1] in range(4)
            and 1 <= key[2] <= (1 if key[1] < 2 else 3),
            "Essai historique invalide",
        )
        seen.add(key)
        require(
            r["question"] == c["question"]
            and r["kind"] == c["kind"]
            and r["expected"] == c["expected"]
            and r["expected_status"] == c["status"]
            and json.loads(r["expected_passages"]) == c["passages"],
            "Cas différent dans le CSV",
        )
        Answer(
            answer=r["answer"], status=r["status"], citations=json.loads(r["citations"])
        )
        require(
            "Je ne sais pas terminer cette demande." != r["answer"],
            "Ancien remplacement automatique",
        )
        for t in json.loads(r["trace"]):
            Decision(result={k: t[k] for k in ("tool", "args")})
    return rows


def replay(e, rows):
    n = 0
    for r in rows:
        queries = (
            [r["question"]]
            if r["level"] == "1"
            else [
                x["args"]["query"]
                for x in json.loads(r["trace"])
                if x["tool"] == "search"
            ]
        )
        if queries:
            found = list(
                dict.fromkeys(d["id"] for query in queries for d in e.search(query))
            )
            require(
                found == json.loads(r["retrieved"]),
                "Écart de recherche historique " + r["case"],
            )
            n += 1
    return n


def audit(replay_search=False):
    e = Engine()
    cases = frozen_cases()
    check_cases(cases, e)
    rows = historical(cases)
    p = pd.DataFrame(e.products)
    m = json.loads((ROOT / "data/manifest.json").read_text())
    require(
        (ROOT / "data/mode.txt").read_text().strip() == "real"
        and m["actual"] == len(p) == 8875
        and Counter(p.categorie) == m["categories"],
        "Manifeste OFF",
    )
    require(
        p.id.is_unique
        and p.id.str.fullmatch("P[0-9]+").all()
        and len(e.docmap) == len(e.docs),
        "Identifiants",
    )
    require(
        (
            p.base
            == p.categorie.map(
                lambda c: (
                    "100ml" if c in ("beverages", "plant-based-beverages") else "100g"
                )
            )
        ).all(),
        "Règle des bases",
    )
    formats = ["json"]
    for ext in ["parquet", "csv"]:
        file = ROOT / ("data/products." + ext)
        if file.exists():
            other = (
                pd.read_parquet(file)
                if ext == "parquet"
                else pd.read_csv(file, keep_default_na=False)
            )
            for k in p.select_dtypes("number"):
                other[k] = pd.to_numeric(other[k], errors="raise")
            pd.testing.assert_frame_equal(
                p, other, check_dtype=False, check_exact=False, rtol=1e-10, atol=1e-12
            )
            formats.append(ext)
    missing = {
        k: int((p[k].isna() | p[k].astype(str).str.strip().eq("")).sum()) for k in p
    }
    ranges = {
        k: int(
            (~p[k].between(0, 1000 if k == "calories" else 100) & p[k].notna()).sum()
        )
        for k in p.select_dtypes("number")
        if k != "nova"
    }
    checks = {
        "sucres_sup_glucides": p.sucres > p.glucides + 0.01,
        "satures_sup_graisses": p.satures > p.graisses + 0.01,
    }
    report = dict(
        products=len(p),
        categories=m["categories"],
        formats_checked=formats,
        duplicate_id=int(p.id.duplicated().sum()),
        duplicate_name_brand=int(p.duplicated(["nom", "marque"]).sum()),
        missing=missing,
        nutriscore=p.nutriscore.value_counts().to_dict(),
        base=p.base.value_counts().to_dict(),
        out_of_range=ranges,
        signals={k: p.id[mask].tolist() for k, mask in checks.items()},
        cases=dict(Counter(c["kind"] for c in cases)),
        product_categories_in_cases=dict(
            Counter(
                e.byid[i]["categorie"]
                for c in cases
                for i in c["passages"]
                if i.startswith("P")
            )
        ),
        legacy_rows=len(rows),
        legacy_tokens=sum(int(r["tokens"]) for r in rows),
        legacy_sha256=LEGACY_SHA,
    )
    if replay_search:
        report["legacy_rankings_reproduced"] = replay(e, rows)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--replay",
        action="store_true",
        help="Rejouer les recherches locales de l'historique",
    )
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    result = json.dumps(audit(args.replay), ensure_ascii=False, indent=2)
    if args.save:
        (D / "audit.json").write_text(result + "\n")
    print(result)
