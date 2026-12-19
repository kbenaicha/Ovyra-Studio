"""Diagnostic postérieur à l'expérience. Même requête et mêmes candidats avant et après reclassement."""

import json
from statistics import mean

import numpy as np

from audit import D, frozen_cases, require
from engine import Engine
from eval import read, write


def run():
    cases = frozen_cases()
    rows = read(D / "strict/results.csv")
    require(len(rows) == 320, "Exécuter le diagnostic après la campagne chronométrée.")
    baseline = {
        r["case"]: json.loads(r["retrieved"]) for r in rows if r["level"] == "1"
    }
    engine = Engine()
    engine.prepare_search(True)
    records = []
    for c in cases:
        gold = set(c["passages"])
        if not gold:
            continue

        def recall(ids):
            return len(gold.intersection(ids)) / len(gold)

        query = c["question"]
        vector = engine.embed.encode([query], normalize_embeddings=True)[0]
        idx = np.argsort(-(engine.vectors @ vector))[:20]
        candidates = [engine.docs[i]["id"] for i in idx]
        original = candidates[:5]
        require(baseline[c["id"]] == original, "Classement N1 différent · " + c["id"])
        reranked = [d["id"] for d in engine.search(query, True)]
        require(
            len(reranked) == 5 and set(reranked) <= set(candidates),
            "Ensemble candidat incompatible",
        )
        category = (
            "science" if c["id"] <= "T05" else "fiche" if c["id"] <= "T20" else "multi"
        )
        records.append(
            dict(
                case=c["id"],
                category=category,
                recall_5=recall(original),
                recall_20=recall(candidates),
                reranked_5=recall(reranked),
                candidates=json.dumps(candidates),
                reranked=json.dumps(reranked),
            )
        )
    out = []
    for cat in ["science", "fiche", "multi", "ensemble"]:
        group = [r for r in records if r["category"] == cat or cat == "ensemble"]
        deltas = [r["reranked_5"] - r["recall_5"] for r in group]
        out.append(
            dict(
                category=cat,
                n=len(group),
                improved=sum(x > 0 for x in deltas),
                degraded=sum(x < 0 for x in deltas),
                unchanged=deltas.count(0),
                **{
                    k: mean(r[k] for r in group)
                    for k in ("recall_5", "recall_20", "reranked_5")
                },
            )
        )
    write(D / "strict/retrieval_check.csv", records, list(records[0]))
    write(D / "strict/retrieval_check.json", out)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    run()
