import json
import re

DEFAULT_ENDPOINT = "http://localhost:11434/v1"


class ConfigError(Exception):
    pass


def load_file(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if path.lower().endswith(".json"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ConfigError(f"{path}: invalid JSON: {e}")
    else:
        try:
            import yaml
        except ImportError:
            raise ConfigError("YAML files need PyYAML (pip install pyyaml), or use a .json test file")
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as e:
            raise ConfigError(f"{path}: invalid YAML: {e}")
    return validate(data)


def validate(data):
    if not isinstance(data, dict):
        raise ConfigError("test file must be a mapping at the top level")
    if not data.get("model"):
        raise ConfigError("'model' is required")
    prompts = data.get("prompts")
    if not isinstance(prompts, dict) or not prompts:
        raise ConfigError("'prompts' must be a mapping of name -> template")
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ConfigError("'cases' must be a non-empty list")

    # a prompt can be a bare string or {template, system}
    clean = {}
    for name, p in prompts.items():
        if isinstance(p, str):
            p = {"template": p}
        if not isinstance(p, dict) or "template" not in p:
            raise ConfigError(f"prompt '{name}' needs a 'template'")
        clean[name] = {"template": str(p["template"]), "system": p.get("system")}

    for i, case in enumerate(cases, 1):
        if case.get("prompt") not in clean:
            raise ConfigError(f"case {i}: unknown prompt '{case.get('prompt')}'")
        if not isinstance(case.get("checks"), list) or not case["checks"]:
            raise ConfigError(f"case {i}: 'checks' must be a non-empty list")

    out = dict(data)
    out["prompts"] = clean
    out.setdefault("endpoint", DEFAULT_ENDPOINT)
    return out


def render(template, variables):
    """Fill {{var}} placeholders. A missing variable is an error, not a blank."""
    def sub(m):
        key = m.group(1)
        if key not in variables:
            raise ConfigError(f"template uses {{{{{key}}}}} but the case does not set it")
        return str(variables[key])

    return re.sub(r"\{\{\s*(\w+)\s*\}\}", sub, template)
