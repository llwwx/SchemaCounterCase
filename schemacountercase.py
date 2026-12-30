"""Bounded search for old-valid/new-invalid JSON Schema witnesses."""

import json

from jsonschema import Draft202012Validator


def walk_refs(x):
    if isinstance(x, dict):
        if "$ref" in x or "$dynamicRef" in x:
            raise ValueError("references are not supported")
        for y in x.values():
            walk_refs(y)
    elif isinstance(x, list):
        for y in x:
            walk_refs(y)


def choices(s, depth=0):
    if not isinstance(s, dict) or depth > 3:
        return [None, {}, [], 0, ""]
    out = [None, True, False, 0, 1, -1, 0.5, "", "x", [], {}]
    out += s.get("enum", []) + s.get("examples", [])
    if "const" in s:
        out.append(s["const"])
    for k in ["minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum"]:
        if k in s:
            v = s[k]
            out.extend([v - 1, v, v + 1])
            if abs(v) < 2**52:
                out.extend([v - 0.5, v + 0.5])
    for k in ["minLength", "maxLength"]:
        v = s.get(k)
        if isinstance(v, int) and v <= 4096:
            out.extend("x" * n for n in {max(0, v - 1), v, v + 1})
    # Branches supply examples, but only the complete schemas can admit a witness.
    for keyword in ("anyOf", "oneOf", "allOf"):
        for branch in s.get(keyword, [])[:16]:
            if len(out) >= 2000:
                return out[:2000]
            out.extend(choices(branch, depth + 1)[:64])
    props = s.get("properties", {})
    if props and len(props) <= 30:
        opts = {k: choices(t, depth + 1) for k, t in props.items()}

        def first_valid(k):
            v = Draft202012Validator(props[k])
            return next((x for x in opts[k] if v.is_valid(x)), None)

        req = {k: first_valid(k) for k in s.get("required", []) if k in props}
        full = {k: first_valid(k) for k in props}
        out.extend([req, full, {**full, "__extra__": 1}])
        for k, vs in opts.items():
            out.append({x: y for x, y in full.items() if x != k})
            for v in vs[:100]:
                out.extend([{**req, k: v}, {**full, k: v}])
    if "items" in s and isinstance(s["items"], dict):
        it = choices(s["items"], depth + 1)
        for n in {
            0,
            1,
            2,
            min(100, s.get("minItems", 0)),
            min(100, s.get("maxItems", 0) + 1),
        }:
            out.extend([v] * n for v in it[:15])
    return out[:2000]


def _deletions(value, *, nested, depth=0):
    """Yield shallow copies, replacing only the branch under consideration."""
    if not isinstance(value, (dict, list)):
        return
    keys = value.keys() if isinstance(value, dict) else range(len(value))
    for key in keys:
        candidate = value.copy()
        del candidate[key]
        yield candidate
    if nested and depth < 16:
        for key in keys:
            for child in _deletions(value[key], nested=True, depth=depth + 1):
                candidate = value.copy()
                candidate[key] = child
                yield candidate


def minimize(instance, old_validator, new_validator, *, deep=False):
    """Greedy deletion witness reduction; never invent a proof."""

    def failure(value):
        error = next(new_validator.iter_errors(value), None)
        if error is None:
            return None
        return error.validator, tuple(error.absolute_schema_path)

    original = failure(instance) if deep else None
    value = instance
    budget = 100
    while budget:
        for candidate in _deletions(value, nested=deep):
            budget -= 1
            if old_validator.is_valid(candidate):
                reason = failure(candidate)
                if reason is not None and (not deep or reason == original):
                    value = candidate
                    break
            if budget == 0:
                return value
        else:
            break
    return value


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def _finite_number(token):
    import math

    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite JSON number")
    return value


def _read_json(text):
    import json

    return json.loads(
        text,
        object_pairs_hook=_unique_object,
        parse_constant=_finite_number,
        parse_float=_finite_number,
    )


def audit(b, *, deep_minimize=False):
    if not isinstance(b, dict):
        raise ValueError("JSON object required")
    if not {"old", "new"} <= b.keys():
        raise ValueError("old and new schemas required")
    old, new = b["old"], b["new"]
    walk_refs(old)
    walk_refs(new)
    for s in (old, new):
        try:
            Draft202012Validator.check_schema(s)
        except Exception as e:
            raise ValueError("invalid Draft 2020-12 schema") from e
    vo, vn = Draft202012Validator(old), Draft202012Validator(new)
    supplied = b.get("candidates", [])
    if not isinstance(supplied, list) or len(supplied) > 2000:
        raise ValueError("candidates must be list <=2000")
    seen = set()
    w = []
    witness_count = 0
    tested = 0
    old_valid = 0
    for x in supplied + choices(old) + choices(new):
        k = json.dumps(x, sort_keys=True, allow_nan=False)
        if k in seen:
            continue
        seen.add(k)
        tested += 1
        if vo.is_valid(x):
            old_valid += 1
            error = next(vn.iter_errors(x), None)
            if error is not None:
                witness_count += 1
                if len(w) >= 30:
                    continue
                reduced = minimize(x, vo, vn, deep=deep_minimize)
                reduced_error = next(vn.iter_errors(reduced))
                w.append(
                    {
                        "instance": x,
                        "minimal_by_greedy_deletion": reduced,
                        "minimal_keyword": reduced_error.validator,
                        "keyword": error.validator,
                        "schema_path": list(error.absolute_schema_path),
                        "instance_path": list(error.absolute_path),
                    }
                )
    return {
        "pass": witness_count == 0,
        "tested": tested,
        "old_valid": old_valid,
        "witness_count": witness_count,
        "witnesses": w,
        "conclusion": "witness_found" if w else "no_witness_in_bounded_search",
    }


__version__ = "0.2.1"


def main(argv=None):
    import argparse
    import json
    import sys
    from pathlib import Path

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=f"schemacountercase {__version__}")
    output = p.add_mutually_exclusive_group()
    output.add_argument("--summary", action="store_true", help="Print a one-line verdict")
    output.add_argument("--json", action="store_true", help="Print the full JSON report (default)")
    p.add_argument(
        "--deep-minimize",
        action="store_true",
        help="Try nested deletions while retaining the first failing schema rule",
    )
    p.add_argument("bundle", type=Path)
    a = p.parse_args(argv)
    try:
        if a.bundle.stat().st_size > 16_000_000:
            raise ValueError("input exceeds 16 MB")
        b = _read_json(a.bundle.read_text(encoding="utf-8"))
        r = audit(b, deep_minimize=a.deep_minimize)
        if a.summary:
            verdict = "PASS" if r["pass"] else "REVIEW"
            print(
                f"{verdict}  tested={r['tested']}  old_valid={r['old_valid']}  witnesses={r['witness_count']}"
            )
        else:
            print(json.dumps(r, indent=2, ensure_ascii=True, allow_nan=False))
        return 0 if r["pass"] else 1
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        ImportError,
        OverflowError,
        AttributeError,
        IndexError,
        ArithmeticError,
        RecursionError,
    ) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
