import json
import unittest
from metrics import compute, recall, pass_three, score_rows, budget


def row(level, trial=1, case="T21", kind="multi"):
    return dict(
        case=case,
        level=level,
        trial=trial,
        kind=kind,
        status="answer",
        tokens=20,
        latency=1.0,
        expected_passages='["P1","P2"]',
        retrieved='["P1","P3","P4","P5","P6","P2"]',
        trace="[]",
        citations='["P1"]',
        attempts="[]",
        estimated_usd="0.0001",
    )


def ann(r, correct):
    return dict(
        case=r["case"],
        level=r["level"],
        trial=r["trial"],
        correct=str(correct),
        task_success=str(correct),
        comment="",
        faithful="",
        citation_correct="",
    )


class TestMetrics(unittest.TestCase):
    def test_denominators(self):
        rows = [row(2, t, c) for c in ("T21", "T22") for t in (1, 2, 3)]
        annotations = [ann(r, v) for r, v in zip(rows, [1, 1, 1, 1, 0, 1])]
        out, _, _ = compute(rows, annotations, [], "strict")
        m = out[2]
        self.assertAlmostEqual(m["accuracy"], 5 / 6)
        self.assertEqual(m["accuracy_first"], 1)
        self.assertEqual(m["pass3"], 0.5)
        self.assertEqual(m["pass3_n"], 2)
        self.assertEqual(m["task_success"], 5 / 6)
        self.assertIsNone(m["citation_correct"])
        self.assertIsNone(m["faithful"])
        self.assertEqual(m["recall_at_5"], 0.5)
        self.assertEqual(m["recall_union"], 1)
        self.assertEqual(m["pending_annotations"], 6)
        self.assertFalse(m["complete"])
        m = compute(rows, annotations[:-1], [], "strict")[0][2]
        self.assertEqual(m["pass3_n"], 1)
        self.assertEqual(m["pass3"], 1)
        self.assertEqual(m["accuracy_n"], 5)

    def test_no_proof_without_source(self):
        r = row(1)
        r["citations"] = '["P999"]'
        a = ann(r, 1)
        self.assertEqual(score_rows([r], [a])[0]["unsupported_ids"], "P999")
        a["citation_correct"] = "1"
        with self.assertRaises(ValueError):
            score_rows([r], [a])
        r["trace"] = '[{"tool":"portion","result":{"id":"P999"}}]'
        self.assertEqual(score_rows([r], [a])[0]["citation_correct"], 1)

    def test_changes(self):
        rows = [row(l, 1, c) for l in [0, 1] for c in ["T21", "T22", "T23"]]
        a = [ann(r, v) for r, v in zip(rows, [1, 0, 1, 0, 1, 1])]
        out, scored, paired = compute(rows, a, [], "strict")
        m = out[1]
        self.assertEqual(
            [m[k] for k in ["improved", "degraded", "unchanged"]], [1, 1, 1]
        )
        self.assertEqual(out[2]["paired_cases"], 0)
        self.assertEqual(len(paired), 3)
        self.assertIsNone(out[0]["recall_at_5"])
        self.assertIsNone(out[1]["task_success"])

    def test_status_not_enough(self):
        a, b = row(0, case="T31", kind="unknown"), row(0, case="T36", kind="ambiguous")
        a["status"] = "unknown"
        b["status"] = "clarify"
        out = compute([a, b], [ann(a, 0), ann(b, 1)], [], "strict")[0][0]
        self.assertEqual(out["abstention"], 0)
        self.assertEqual(out["clarification"], 1)

    def test_technical(self):
        failure = dict(level=1, tokens=12, latency=2.0, attempts="[]")
        m = compute([row(1)], [], [failure], "strict")[0][1]
        self.assertEqual(m["tokens_total"], 32)
        self.assertEqual(m["tokens"], 20)
        self.assertEqual(m["technical_errors"], 1)
        self.assertEqual(m["unpriced_rows"], 1)
        self.assertEqual(m["latency"], 1.0)
        self.assertIsNone(m["accuracy"])

    def test_objectives_only_when_complete(self):
        from metrics import targets

        out = [
            dict(complete=True, accuracy=x, abstention=0.8)
            for x in (0.65, 0.65, 0.7, 0.85)
        ]
        self.assertTrue(targets(out)["gain_goal"])
        self.assertTrue(targets(out)["accuracy_goal"])
        out[2]["complete"] = False
        self.assertFalse(targets(out)["assessed"])

    def test_partial_cost_before_network_failure(self):
        failure = dict(
            tokens=110,
            estimated_usd="",
            attempts=json.dumps(
                [
                    dict(
                        input_tokens=100,
                        output_tokens=10,
                        cache_write_tokens=0,
                        cached_tokens=0,
                    ),
                    dict(outcome="network"),
                ]
            ),
        )
        result = budget([failure, row(3)])
        self.assertEqual(result["unpriced_rows"], 1)
        self.assertAlmostEqual(result["cost_estimated_usd"], 0.000115)
