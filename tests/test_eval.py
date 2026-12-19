import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from audit import frozen_cases, historical
from eval import (
    PROTOCOL,
    protocol,
    schedule,
    execute,
    read,
    validate,
    annotations,
    write,
    ANNOTATIONS,
    history,
)
from responses import TechnicalError

OK = dict(
    answer="Test",
    status="answer",
    citations=[],
    retrieved=[],
    trace=[],
    tokens=22,
    latency=0.5,
    attempts=[dict(format="json_schema", outcome="ok")],
    usage_complete=True,
    estimated_usd=None,
)


class TestResume(unittest.TestCase):
    def setUp(self):
        self.cases = frozen_cases()
        self.plan = list(schedule(self.cases, "pilot"))

    def test_protocol_matches_recorded_experiment(self):
        self.assertEqual(protocol(), json.loads(PROTOCOL.read_text()))

    def test_schedule(self):
        plan = list(schedule(self.cases, "strict"))
        self.assertEqual(len(plan), 320)
        self.assertEqual(len(self.plan), 16)
        self.assertEqual(
            [len([x for x in plan if x["level"] == l]) for l in range(4)],
            [40, 40, 120, 120],
        )
        pending = validate(history(self.cases), plan, "continuation")
        self.assertEqual(len(pending), 230)
        self.assertEqual(pending[0], plan[90])

    def test_interruption(self):
        with TemporaryDirectory() as tmp, patch("builtins.print"):
            folder = Path(tmp)
            engine = Mock()
            engine.ask.side_effect = [
                OK,
                TechnicalError("quota", dict(tokens=5, trace=[])),
                OK,
            ]
            self.assertFalse(execute(folder, "pilot", engine, [], self.plan[:2], 2))
            self.assertEqual(read(folder / "errors.csv")[0]["error"], "quota")
            rows = read(folder / "results.csv")
            self.assertEqual(len(rows), 1)
            anns = annotations(folder, rows)
            anns[0]["correct"] = "1"
            write(folder / "annotations.csv", anns, ANNOTATIONS)
            pending = validate(rows, self.plan[:2], "pilot")
            self.assertEqual(pending, self.plan[1:2])
            self.assertTrue(execute(folder, "pilot", engine, rows, pending, 2))
            self.assertEqual(annotations(folder, rows)[0]["correct"], "1")
            self.assertEqual(
                validate(read(folder / "results.csv"), self.plan[:2], "pilot"), []
            )
            self.assertEqual(engine.ask.call_count, 3)
            with self.assertRaises(ValueError):
                validate(rows + rows, self.plan, "pilot")
            with self.assertRaises(ValueError):
                validate(rows, self.plan, "strict")
