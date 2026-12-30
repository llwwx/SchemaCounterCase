import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator as V

from schemacountercase import audit, choices, minimize


class BranchSearch(unittest.TestCase):
    def test_removed_branch_has_an_exact_witness(self):
        for keyword in ("anyOf", "oneOf"):
            with self.subTest(keyword=keyword):
                r = audit(
                    {
                        "old": {keyword: [{"const": "retired"}, {"const": "keep"}]},
                        "new": {"const": "keep"},
                    }
                )
                self.assertEqual([w["instance"] for w in r["witnesses"]], ["retired"])

    def test_allof_candidates_are_rechecked_against_all_conditions(self):
        old = {"allOf": [{"enum": ["a", "b"]}, {"const": "b"}]}
        r = audit({"old": old, "new": {"const": "b"}})
        self.assertEqual(r["old_valid"], 1)
        self.assertTrue(r["pass"])

    def test_bound_on_branches_and_huge_integer(self):
        values = choices({"anyOf": [{"const": str(i)} for i in range(17)]})
        self.assertIn("15", values)
        self.assertNotIn("16", values)
        self.assertIn(10**500, choices({"minimum": 10**500}))

    def test_nested_objects_and_input_ownership(self):
        bundle = json.loads(
            (Path(__file__).resolve().parents[1] / "examples/nested.json").read_text(
                encoding="utf8"
            )
        )
        original = copy.deepcopy(bundle)
        w = audit(bundle, deep_minimize=True)["witnesses"][0]
        self.assertEqual(w["minimal_by_greedy_deletion"], {"request": {"limit": 1}})
        self.assertEqual(w["minimal_keyword"], "minimum")
        self.assertEqual(bundle, original)

    def test_nested_array_and_stable_rule(self):
        new = V({"required": ["a"], "properties": {"a": {"items": {"minimum": 2}}}})
        original = {"a": [9, 1, 2], "b": None}
        self.assertEqual(minimize(original, V(True), new), {})
        self.assertEqual(minimize(original, V(True), new, deep=True), {"a": [1]})

    def test_different_path_with_same_keyword(self):
        schema = V({"properties": {"a": {"minimum": 1}, "b": {"minimum": 1}}})
        self.assertEqual(minimize({"a": 0, "b": 0}, V(True), schema, deep=True), {"a": 0})

    def test_nested_deletions_share_one_budget(self):
        value = {"items": list(range(150))}
        result = minimize(value, V({"required": ["items"]}), V(False), deep=True)
        self.assertEqual(len(result["items"]), 100)
