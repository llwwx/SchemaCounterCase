<h1 align="center">SchemaCounterCase</h1>

<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="examples/">Examples</a> · <a href="tests/">Tests</a></p>

<p align="center"><img src="assets/banner.svg" alt="The old anyOf accepts both values. The new enum only allows keep." width="960"></p>

<p align="center"><strong>Replay an old client request against a new JSON Schema.</strong></p>

<p align="center"><img src="assets/badges.svg" alt="Python 3.10+ · Dependencies 1 · Version 0.2.1 · Ruff 0.17.8 · License 0BSD" width="635"></p>

**Find a counterexample**  ·  In the [contract pair](examples/removed-branch.json), an old client can send `"retired"` or `"keep"`. Run the bounded search from the checkout with `jsonschema` installed.

```bash
python schemacountercase.py examples/removed-branch.json --summary
```

```text
REVIEW  tested=13  old_valid=2  witnesses=1
```

Exit `1`. Omit `--summary` to get the rejected instance `"retired"`. A witness demonstrates a break. A search with no witnesses cannot prove compatibility.

[Quick start](#quick-start) · [Integration](#integration) · [Data contract](#data-contract) · [CLI reference](#cli-reference) · [Scope and limits](#scope-and-limits) · [Development and verification](#development-and-verification)

## Why SchemaCounterCase?

The new schema requires `limit` and raises its minimum from 1 to 2. A previously valid query with no limit now fails. The fixture produces 5 distinct counterexamples among 61 tested values.

- A defaulted field becomes mandatory in a new tool version.
- A numeric bound excludes requests from an older client.
- A complex failing request contains many unrelated fields that distract from the incompatible change.

![An empty query still satisfies the old schema. The new schema also requires limit.](assets/concept.svg)

## Quick start

From the repository root, use Python 3.10+ · `jsonschema>=4.18`.

```bash
python -m pip install .
schemacountercase examples/safe.json --summary
python -m schemacountercase examples/safe.json --json
```

To exercise a deliberate failure directly from the checkout, run the next command. Exit `1` is expected. Omit `--summary` for the full JSON report.

```bash
python schemacountercase.py examples/broken.json --summary
```

![Widening an enum finds no break. Adding a required field finds five. Removing a branch finds one.](assets/demo.svg)

[Passing report](examples/safe-report.json) · [Failing report](examples/broken-report.json) · [Original plot](assets/demo.png). Both controls use synthetic data.

## Integration

The checker tests supplied values first, then generates enum members, constants, boundary values and shallow objects and arrays. It deduplicates values by serialized JSON. For each recorded witness it attempts up to 100 top-level deletions while preserving old-valid and new-invalid behavior.

```python
from schemacountercase import audit

report = audit(
    {
        "old": {"type": "integer", "minimum": 1},
        "new": {"type": "integer", "minimum": 2},
        "candidates": [1],
    }
)
assert report["witnesses"][0]["instance"] == 1
```

After installing the project in CI, add this step. Replace the control with your own input when auditing a real run.

```yaml
- name: Check SchemaCounterCase control
  run: python -m schemacountercase examples/safe.json --summary
```

### Isolate the nested rule

```bash
python schemacountercase.py examples/nested.json --deep-minimize
```

The [captured request](examples/nested.json) reduces to `{"request":{"limit":1}}`. The reduced request still violates the same `minimum` rule. Use `audit(bundle, deep_minimize=True)` to keep the first error’s keyword and schema path while trying deletions through 16 nested levels. All levels share 100 attempts per witness. Ordinary reduction is top-level only.

Candidate generation explores up to 16 branches of each `anyOf`, `oneOf` and `allOf`, taking up to 64 candidates from each within the overall cap of 2,000 per schema. The checker first validates each unique candidate against the complete old schema. Only those accepted by the old schema are tested against the complete new schema. A rejection at that point is a counterexample.

## Data contract

| Field | Contract |
|---|---|
| `old, new` | Draft 2020-12 schemas. `$ref` and `$dynamicRef` are rejected throughout. |
| `candidates` | Optional list of at most 2,000 JSON values. Add real, non-sensitive requests here. |
| `tested, old_valid, witness_count` | Unique candidates, those valid under the old schema, and those rejected by the new one among them. |
| `witnesses` | Up to 30 examples. Inspect `keyword`, `schema_path`, `instance_path` and `minimal_by_greedy_deletion`. |

First `witnesses` record from the failing report

```json
{
  "instance": {
    "query": ""
  },
  "minimal_by_greedy_deletion": {
    "query": ""
  },
  "minimal_keyword": "required",
  "keyword": "required",
  "schema_path": [
    "required"
  ],
  "instance_path": []
}
```

## CLI reference

| Argument | Behavior |
|---|---|
| `bundle` | UTF-8 JSON file up to 16,000,000 bytes. Rejects duplicate keys and nonfinite numbers. |
| `--deep-minimize` | Try nested deletions without switching the first failing schema rule. |
| `--summary` | Print a one-line verdict and counts. |
| `--json` | Print the full report. This is the default. |
| `--version` | Show the release version. |
| `-h, --help` | List options and usage. |

| Exit | Meaning |
|---|---|
| `0` | No witness among the tested candidates, or information requested. |
| `1` | A valid run produced findings. |
| `2` | Invalid arguments, data or input file. |

## Scope and limits

A clean run only covers the tested values. Deep combinations may need explicit candidates. Greedy deletion can change the failing keyword and gives no global minimality guarantee.

[Sentry JSON Schema Diff](https://github.com/getsentry/json-schema-diff)

## Development and verification

Use a fresh environment and a clean `dist/` directory. [CI](.github/workflows/ci.yml) covers Python 3.11 and 3.12 on Linux, Windows and macOS.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python tools/check_release.py --install
python -m unittest discover -s tests -v
```

The [release check](tools/check_release.py) runs the installed command from a temporary directory. To regenerate the original plot separately, install `matplotlib` and run `python assets/render_demo.py`. This writes `demo.png` and `fixture-chart.svg` under `assets/`.

[Changelog](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/SchemaCounterCase/actions/workflows/ci.yml)

## License

[0BSD](LICENSE)
