import json
import re


def _strip_fence(text):
    # models often wrap JSON in ```json fences even when told not to
    m = re.match(r"^\s*```(?:json)?\s*\n(.*?)\n\s*```\s*$", text, re.DOTALL)
    return m.group(1) if m else text


def _load_json(text):
    try:
        return json.loads(_strip_fence(text))
    except ValueError:
        return None


def run_check(kind, arg, output):
    """Return (passed, detail) for one check."""
    if kind == "contains":
        return str(arg).lower() in output.lower(), f"contains {arg!r} (case-insensitive)"
    if kind == "not_contains":
        return str(arg).lower() not in output.lower(), f"does not contain {arg!r}"
    if kind == "regex":
        try:
            ok = re.search(str(arg), output, re.MULTILINE) is not None
        except re.error as e:
            return False, f"bad regex {arg!r}: {e}"
        return ok, f"matches /{arg}/"
    if kind == "equals":
        return output.strip() == str(arg).strip(), f"equals {arg!r}"
    if kind == "json_valid":
        return _load_json(output) is not None, "is valid JSON"
    if kind == "json_has_keys":
        keys = [arg] if isinstance(arg, str) else list(arg)
        data = _load_json(output)
        if not isinstance(data, dict):
            return False, f"JSON object has keys {keys} (output is not a JSON object)"
        missing = [k for k in keys if k not in data]
        label = f"JSON object has keys {keys}"
        return not missing, label + (f" (missing {missing})" if missing else "")
    if kind == "max_words":
        n = len(output.split())
        return n <= int(arg), f"at most {arg} words (got {n})"
    if kind == "min_words":
        n = len(output.split())
        return n >= int(arg), f"at least {arg} words (got {n})"
    return False, f"unknown check '{kind}'"


KINDS = ["contains", "not_contains", "regex", "equals", "json_valid",
         "json_has_keys", "max_words", "min_words"]


def split_check(item):
    """A check is written as {kind: arg}. json_valid may also be a bare string."""
    if isinstance(item, str):
        return item, None
    if isinstance(item, dict) and len(item) == 1:
        return next(iter(item.items()))
    raise ValueError(f"cannot read check: {item!r}")


def run_checks(checks, output):
    results = []
    for item in checks:
        try:
            kind, arg = split_check(item)
        except ValueError as e:
            results.append({"ok": False, "detail": str(e)})
            continue
        ok, detail = run_check(kind, arg, output)
        results.append({"ok": bool(ok), "detail": detail})
    return results
