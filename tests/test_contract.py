"""Exercise the checkout as users do and compare both controls with their reports."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from jsonschema import Draft202012Validator as Validator

from schemacountercase import audit, choices, main, minimize

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf8"))


def run_cli(*args):
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=90,
    )


class TestContract(unittest.TestCase):
    def test_direct_and_module_version(self):
        for command in (["schemacountercase.py"], ["-m", "schemacountercase"]):
            p = run_cli(*command, "--version")
            self.assertEqual((p.returncode, p.stdout.strip()), (0, "schemacountercase 0.2.1"))

    def test_cli_and_saved_reports(self):
        cases = [
            (["examples/safe.json"], "safe-report", 0, "PASS  tested=13  old_valid=1  witnesses=0"),
            (
                ["examples/broken.json"],
                "broken-report",
                1,
                "REVIEW  tested=61  old_valid=9  witnesses=5",
            ),
        ]
        for arguments, report_name, code, summary in cases:
            with self.subTest(arguments=arguments):
                obj = run_cli("-m", "schemacountercase", *arguments, "--json")
                self.assertEqual(obj.returncode, code, obj.stderr)
                got, expected = json.loads(obj.stdout), load(report_name)

                self.assertEqual(got, expected)
                report = run_cli("schemacountercase.py", *arguments, "--summary")
                self.assertEqual(report.returncode, code, report.stderr)
                self.assertEqual(report.stdout.strip(), summary)
                for suffix in ("", ".zh-CN"):
                    self.assertIn(
                        summary, (ROOT / f"assets/demo{suffix}.svg").read_text(encoding="utf8")
                    )

    def test_ambiguous_output_mode(self):
        p = run_cli("-m", "schemacountercase", *["examples/safe.json"], "--summary", "--json")
        self.assertEqual(p.returncode, 2)
        self.assertIn("--summary", p.stderr)

    def test_invalid_input_never_looks_like_a_finding(self):
        valid = (ROOT / "examples" / "safe.json").read_text(encoding="utf8").lstrip()
        extra = [
            '"x":1,"x":2',
            '"x":NaN',
            '"x":Infinity',
            '"x":-Infinity',
            '"x":1e999',
            '"x":{"k":1,"k":2}',
        ]
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bad.json"
            for payload in (
                "{",
                "{}",
                "null",
                "[]",
                "true",
                *("{" + s + "," + valid[1:] for s in extra),
            ):
                with self.subTest(payload=payload[:30]), redirect_stderr(io.StringIO()) as err:
                    path.write_text(payload, encoding="utf8")
                    self.assertEqual(main([str(path)]), 2)
                    self.assertIn("error:", err.getvalue())
            with path.open("wb") as f:
                f.truncate(16_000_001)
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main([str(path)]), 2)
            self.assertIn("16 MB", err.getvalue())
            self.assertEqual(
                run_cli("-m", "schemacountercase", str(path.with_name("absent.json"))).returncode, 2
            )

    def test_determinism_and_input_ownership(self):
        for name in ("safe", "broken"):
            b = load(name)
            first = audit(b)
            self.assertEqual(b, load(name))
            self.assertEqual(audit(b), first)
            self.assertEqual(first, load(name + "-report"))


class TestSchemaBoundaries(unittest.TestCase):
    def test_detail_limit_keeps_total(self):
        b = {"old": {"type": "integer"}, "new": {"type": "string"}, "candidates": list(range(2000))}
        report = audit(b)
        self.assertEqual(len(report["witnesses"]), 30)
        self.assertEqual(report["witness_count"], 2001)
        self.assertEqual(
            report["tested"], audit(dict(b, candidates=b["candidates"][::-1]))["tested"]
        )
        b["candidates"].append(2000)
        with self.assertRaises(ValueError):
            audit(b)

    def test_arrays_and_length_boundaries(self):
        self.assertIn("xxx", choices({"maxLength": 2}))
        self.assertIn([None] * 3, choices({"items": {}, "minItems": 3}))
        r = audit({"old": {"type": "array", "items": {"type": "number"}}, "new": {"maxItems": 1}})
        self.assertFalse(r["pass"])
        self.assertTrue(all(len(w["minimal_by_greedy_deletion"]) == 2 for w in r["witnesses"]))

    def test_budget_preserves_counterexample(self):
        reduced = minimize(list(range(150)), Validator(True), Validator(False))
        self.assertEqual(len(reduced), 50)

    def test_invalid_schema_reference_and_candidates(self):
        for patch in (
            {"old": {"type": "missing"}},
            {"new": {"allOf": [{"$dynamicRef": "#a"}]}},
            {"candidates": "bad"},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit({**load("safe"), **patch})
        self.assertTrue(audit({"old": False, "new": False})["pass"])

    def test_exhausted_budget_keeps_required_entries(self):
        obj = {str(i): i for i in range(110)}
        old = Validator({"type": "object", "required": list(obj)})
        self.assertEqual(minimize(obj, old, Validator(False)), obj)

    def test_layered_interfaces(self):
        import io
        from contextlib import redirect_stdout

        from schemacountercase import main

        args = ["examples/safe.json"]
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(args), 0)
        self.assertTrue(json.loads(stream.getvalue())["pass"])
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main([*args, "--summary"]), 0)
        self.assertTrue(stream.getvalue().startswith("PASS  "))

    def test_json_fraction_is_finite(self):
        from schemacountercase import _read_json

        self.assertEqual(_read_json('{"value": 1.25}')["value"], 1.25)
