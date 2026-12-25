import unittest

from jsonschema import Draft202012Validator as V

from schemacountercase import audit, minimize


class V02(unittest.TestCase):
    def test_shrink_object(self):
        old = V({"type": "object"})
        new = V({"required": ["x"]})
        self.assertEqual(minimize({"a": 2, "b": 3}, old, new), {})

    def test_required_retained(self):
        old = V({"required": ["a"]})
        new = V({"required": ["a", "b"]})
        self.assertEqual(minimize({"a": 2, "z": 0}, old, new), {"a": 2})

    def test_array(self):
        old = V({"type": "array", "minItems": 1})
        new = V({"maxItems": 0})
        self.assertEqual(len(minimize([1, 2, 3], old, new)), 1)

    def test_witness_is_still_valid(self):
        old = {"type": "object"}
        new = {"required": ["x"]}
        r = audit({"old": old, "new": new, "candidates": [{"a": 1}]})
        for w in r["witnesses"]:
            x = w["minimal_by_greedy_deletion"]
            self.assertTrue(V(old).is_valid(x))
            self.assertFalse(V(new).is_valid(x))
