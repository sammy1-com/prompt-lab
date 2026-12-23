from . import client, config
from .checks import run_checks


def run_all(cfg, repeat=1, temperature=None, timeout=60, progress=None):
    """Run every case `repeat` times. Returns a list of case results."""
    results = []
    for idx, case in enumerate(cfg["cases"], 1):
        prompt = cfg["prompts"][case["prompt"]]
        variables = case.get("vars") or {}
        user_text = config.render(prompt["template"], variables)
        messages = []
        if prompt.get("system"):
            messages.append({"role": "system", "content": config.render(prompt["system"], variables)})
        messages.append({"role": "user", "content": user_text})

        runs = []
        for _ in range(repeat):
            try:
                output, latency = client.chat(
                    cfg["endpoint"], cfg["model"], messages,
                    temperature=temperature, timeout=timeout,
                    api_key_env=cfg.get("api_key_env"),
                )
                checks = run_checks(case["checks"], output)
                runs.append({"output": output, "latency": latency, "error": None,
                             "checks": checks, "passed": all(c["ok"] for c in checks)})
            except client.ModelError as e:
                runs.append({"output": "", "latency": 0.0, "error": str(e),
                             "checks": [], "passed": False})
        passed = sum(r["passed"] for r in runs)
        result = {
            "index": idx,
            "name": case.get("name") or f"{case['prompt']} #{idx}",
            "prompt": case["prompt"],
            "input": user_text,
            "runs": runs,
            "passed_runs": passed,
            # a case only passes if every repeat passed
            "passed": passed == len(runs),
        }
        results.append(result)
        if progress:
            progress(result)
    return results
