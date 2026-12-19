"""Contrôle hors ligne de la série stricte, sans seconde génération ni notation de contenu."""

import argparse
import json
from collections import Counter
from audit import D, frozen_cases, require, sha
from engine import Engine
from eval import PROTOCOL, key, read, schedule, validate, write
from responses import MAX_STEPS, estimate_usd


def verify(folder, partial=False):
    rows = read(folder / "results.csv")
    cases = frozen_cases()
    plan = list(schedule(cases, "strict"))
    pending = validate(rows, plan, "strict")
    require(partial or not pending, "La série stricte est incomplète")
    require(
        json.loads((folder / "run.json").read_text())["protocol_sha256"]
        == sha(PROTOCOL),
        "Protocole différent",
    )
    e = Engine(mode="strict")
    counts = Counter()
    outcomes = Counter()
    calls = Counter()
    checked = 0
    for r in rows:
        k = key(r)
        check = lambda ok: require(ok, "Contrôle échoué pour " + str(k))
        level = k[1]
        trace = json.loads(r["trace"])
        events = json.loads(r["attempts"])
        retrieved = json.loads(r["retrieved"])
        check(len(events) <= MAX_STEPS + 1)
        check(len(trace) < MAX_STEPS and (level >= 2 or not trace))
        check(
            [ev["step"] for ev in events if ev["outcome"] == "ok"]
            == list(range(1, 2 + len(trace)))
        )
        check(sum(x["latency"] for x in events) <= float(r["latency"]) + 1e-6)
        check(sum(x.get("tokens") or 0 for x in events) == int(r["tokens"]))
        if r["usage_complete"] == "True":
            check(
                all(
                    x["input_tokens"] + x["output_tokens"] == x["tokens"]
                    for x in events
                )
            )
            check(
                abs(sum(estimate_usd(x) for x in events) - float(r["estimated_usd"]))
                < 1e-9
            )
        calls[level] += len(events)
        outcomes.update(x["outcome"] for x in events)
        seen = []
        if level == 0:
            check(not retrieved)
        if level == 1:
            check(
                len(set(retrieved)) == len(retrieved) == 5
                and all(i in e.docmap for i in retrieved)
            )
        for t in trace:
            name, args, recorded = t["tool"], t["args"], t["result"]
            counts[f"N{level}_{name}"] += 1
            if name == "search":
                check(len(recorded) == 5 and len(set(d["id"] for d in recorded)) == 5)
                for d in recorded:
                    check(e.docmap[d["id"]] == d)
                    seen.append(d["id"])
            else:
                try:
                    output = e.tool(name, args, level == 3)
                except (KeyError, ValueError) as exc:
                    output = {"error": str(exc)}
                check(recorded == output)
                checked += 1
        if level >= 2:
            check(list(dict.fromkeys(seen)) == retrieved)
    report = dict(
        trials=len(rows),
        pending=len(pending),
        attempts_in_successes=dict(calls),
        outcomes=dict(outcomes),
        tool_calls=dict(counts),
        deterministic_tools_replayed=checked,
        technical_failures=len(read(folder / "errors.csv")),
    )
    if not pending:
        report["sha256"] = sha(folder / "results.csv")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    folder = D / "strict"
    report = verify(folder, args.partial)
    if not args.partial:
        write(folder / "verification.json", report)
    print(json.dumps(report, indent=2, ensure_ascii=False))
