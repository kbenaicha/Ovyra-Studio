"""Navigation et interaction sans envoyer de message au modèle."""

import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from engine import ROOT


class Interface(unittest.TestCase):
    def setUp(self):
        mocked = patch(
            "openai.OpenAI",
            side_effect=AssertionError("API interdite pendant les tests"),
        )
        mocked.start()
        self.addCleanup(mocked.stop)
        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    def page(self, name):
        self.app.radio[0].set_value(name).run()
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)

    def test_navigation(self):
        for page in self.app.radio[0].options:
            self.page(page)
        selector = next(e for e in self.app.selectbox if e.label == "Série")
        selector.set_value("historical").run()
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)
        self.assertTrue(any(x.label == "Réponse correcte" for x in self.app.selectbox))

    def test_session(self):
        self.page("Explorer")
        self.app.text_input[0].set_value("P0000554004509").run()
        self.assertEqual(self.app.metric[0].value, "1")
        self.app.button(key="explore_fav").click().run()
        self.page("Favoris")
        self.assertEqual(self.app.session_state["favorites"], ["P0000554004509"])
        self.page("Composeur de repas")
        next(
            b for b in self.app.button if b.label == "Ajouter / modifier"
        ).click().run()
        self.assertFalse(self.app.exception)
        self.assertEqual(len(self.app.session_state["meal"]), 1)

    def test_isolated_annotation(self):
        import shutil
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from eval import ANNOTATIONS, FIELDS, read, write
        from audit import D

        if not (D / "pilot/results.csv").exists():
            self.skipTest("Pilote absent")
        with TemporaryDirectory() as temp, patch("lab.D", Path(temp)):
            folder = Path(temp) / "pilot"
            folder.mkdir()
            shutil.copyfile(D / "rubric.md", Path(temp) / "rubric.md")
            shutil.copyfile(D / "pilot/run.json", folder / "run.json")
            r = read(D / "pilot/results.csv")[0]
            write(folder / "results.csv", [r], FIELDS)
            write(
                folder / "annotations.csv",
                [{k: r[k] for k in ANNOTATIONS[:3]}],
                ANNOTATIONS,
            )
            self.page("Laboratoire IA")
            next(
                x for x in self.app.selectbox if x.label == "Réponse correcte"
            ).set_value("1")
            next(
                x for x in self.app.button if x.label == "Enregistrer et recalculer"
            ).click().run()
            self.assertFalse(self.app.exception)
            self.assertEqual(read(folder / "annotations.csv")[0]["correct"], "1")
            self.assertEqual(float(read(folder / "summary.csv")[0]["accuracy"]), 1.0)

    def test_recorded_comparison(self):
        if not (ROOT / "evaluation/strict/assisted/annotations.csv").exists():
            self.skipTest("Série stricte non terminée")
        self.page("Laboratoire IA")
        next(x for x in self.app.toggle if "provisoires" in x.label).set_value(
            True
        ).run()
        self.app.selectbox(key="recorded_strict").set_value("T29").run()
        self.app.radio(key="agent_strict").set_value(2).run()
        self.assertFalse(self.app.exception)
        self.assertTrue(any("11,34" in x.value for x in self.app.text))

    def test_home_shortcuts(self):
        for shortcut, target in [
            ("tool_explorer", "Explorer"),
            ("tool_compare", "Comparateur"),
            ("tool_meal", "Composeur de repas"),
            ("home_chat", "Assistant IA"),
        ]:
            with self.subTest(target=target):
                self.app.button(key=shortcut).click().run()
                self.assertFalse(self.app.exception)
                self.assertEqual(self.app.session_state["nav"], target)
                self.page("Accueil")

    def test_chat_sends_once_and_keeps_history_for_display(self):
        answer = dict(
            answer="Exemple local",
            status="answer",
            latency=1.2,
            tokens=5,
            retrieved=[],
            trace=[],
            citations=[],
        )
        self.page("Assistant IA")
        with patch("engine.Engine.ask", return_value=answer) as ask:
            for index, question in enumerate(["Un pain", "Une pomme"], 1):
                self.app.chat_input[0].set_value(question).run()
                self.assertFalse(self.app.exception)
                self.assertFalse(self.app.error)
                self.assertEqual(ask.call_count, index)
                ask.assert_called_with(question, 3)
                self.assertEqual(len(self.app.session_state["messages"]), index)
            next(
                b for b in self.app.button if b.label == "Effacer l’historique"
            ).click().run()
            self.assertEqual(self.app.session_state["messages"], [])
            self.assertEqual(ask.call_count, 2)
