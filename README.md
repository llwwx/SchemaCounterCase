# SchemaCounterCase

![Actual positive/negative fixture demo](assets/demo.png)

**Find executable counterexamples to tool JSON Schema compatibility.**

## Why
A schema diff may say a tool contract narrowed; a concrete JSON value that passes the old schema but fails the new one is stronger evidence. The tool validates each candidate with Draft 2020-12 and reports only actual witnesses.

```sh
python schemacountercase.py examples/broken.json
python schemacountercase.py examples/safe.json
```
Exit 1 = observed old-valid/new-invalid witness; exit 0 = no witness in bounded search, **not** proof of compatibility; 2 = input/schema error. Inputs: old, new, optional candidates (array). Remote/local references are rejected, no network fetching. Candidate synthesis uses enums, constants, boundary values, strings, shallow object/property substitutions and explicitly supplied examples. Complex combinators and deep recursive structures need user-provided witnesses. Related: [Sentry JSON Schema Diff](https://github.com/getsentry/json-schema-diff).

中文：不是仅看 Schema 字段不同，而是构造真实反例交给标准验证器，证明旧版允许、新版拒绝。未找到反例不能证明完全兼容。

## Development

Run `python -m unittest discover -s tests -v` from this directory. Install from this checkout with `python -m pip install .` to use `schemacountercase`. Not a published registry package. License: 0BSD.

## Release example

Actual CLI output is saved in `examples/safe-report.json` and `examples/broken-report.json`. The demos deliberately exercise positive and negative cases; these are synthetic fixtures, not performance benchmarks. Both exit codes are tested.

GitHub Actions builds the sdist and wheel on Linux, macOS and Windows (Python 3.11/3.12), installs the wheel and verifies the console entry point outside the source tree. Hosted CI has not run yet. For a local release check, use a fresh virtual environment: install `build`, run `python -m build`, then `python tools/check_release.py --install` and the tests from the repository root.

## v0.2.0 improvements

Every reported witness now includes a greedily reduced object/array witness (at most 100 deletion checks), validated against both schemas after each reduction. Not a globally minimal witness. 自动缩减反例并保持旧合约通过、新合约失败。

### Regenerate the demonstration graphic

`python -m pip install matplotlib` then `python assets/render_demo.py`. The included PNG and editable SVG come from the saved local fixture reports, not invented benchmarks.
