import unittest
from engine import Engine


class TestTools(unittest.TestCase):
    def setUp(self):
        self.e = Engine.__new__(Engine)
        self.e.products = [
            {"id": "A", "categorie": "c", "sucres": 20, "fibres": 2},
            {"id": "B", "categorie": "c", "sucres": 5, "fibres": 8},
        ]
        self.e.byid = {p["id"]: p for p in self.e.products}

    def test_portion(self):
        self.assertEqual(self.e.tool("portion", {"id": "A", "grams": 40})["sucres"], 8)

    def test_missing(self):
        self.assertIsNone(self.e.tool("portion", {"id": "A", "grams": 40})["sel"])

    def test_compare(self):
        self.assertEqual(
            self.e.tool("compare", {"ids": ["A", "B"], "nutrient": "sucres"})[1][
                "value"
            ],
            5,
        )

    def test_alternative(self):
        self.assertEqual(self.e.tool("alternatives", {"id": "A"})[0]["id"], "B")


if __name__ == "__main__":
    unittest.main()
