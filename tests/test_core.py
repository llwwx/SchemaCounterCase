import unittest, json
from pathlib import Path
from schemacountercase import audit


class Test(unittest.TestCase):
    def test_broken(self):
        self.assertFalse(
            audit(json.loads(Path("examples/broken.json").read_text(encoding="utf-8")))["pass"]
        )

    def test_safe(self):
        self.assertTrue(
            audit({"old": {"enum": ["a"]}, "new": {"enum": ["a", "b"]}})["pass"]
        )

    def test_numeric(self):
        self.assertEqual(
            audit(
                {
                    "old": {"type": "integer", "minimum": 1},
                    "new": {"type": "integer", "minimum": 2},
                }
            )["witnesses"][0]["instance"],
            1,
        )

    def test_required(self):
        self.assertFalse(
            audit(
                {
                    "old": {"type": "object"},
                    "new": {"type": "object", "required": ["x"]},
                }
            )["pass"]
        )

    def test_given(self):
        self.assertFalse(
            audit(
                {
                    "old": {"const": {"a": [3]}},
                    "new": {"const": {"a": [4]}},
                    "candidates": [{"a": [3]}],
                }
            )["pass"]
        )

    def test_ref(self):
        with self.assertRaises(ValueError):
            audit({"old": {"$ref": "https://example.com"}, "new": {}})
