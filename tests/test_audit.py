import json
import unittest
from unittest.mock import patch
from audit import check_cases, frozen_cases
from engine import Engine
from eval import D, PROTOCOL, protocol, read
from verify_results import verify


class Audit(unittest.TestCase):
    def test_reference(self):
        cases = frozen_cases()
        engine = Engine()
        check_cases(cases, engine)
        cases[20]["expected"] = "incorrect"
        with self.assertRaises(ValueError):
            check_cases(cases, engine)

    def test_protocol(self):
        self.assertEqual(json.loads(PROTOCOL.read_text()), protocol())

    @unittest.skipUnless((D / "strict/results.csv").exists(), "Série stricte absente")
    def test_data_and_costs(self):
        report = verify(D / "strict", partial=True)
        self.assertEqual(report["trials"] + report["pending"], 320)

    def test_rerank_candidates(self):
        import numpy as np
        from unittest.mock import Mock

        e = Engine.__new__(Engine)
        e.docs = [{"id": i, "text": str(i)} for i in range(25)]
        e.vectors = np.arange(25).reshape(25, 1)
        e.embed = Mock()
        e.embed.encode.return_value = np.array([[1]])
        e.cross = Mock()
        e.cross.predict.return_value = np.arange(20)
        with patch.object(e, "prepare_search"):
            self.assertEqual([x["id"] for x in e.search("q")], [24, 23, 22, 21, 20])
            e.cross.predict.assert_not_called()
            self.assertEqual([x["id"] for x in e.search("q", True)], [5, 6, 7, 8, 9])
            self.assertEqual(len(e.cross.predict.call_args.args[0]), 20)
