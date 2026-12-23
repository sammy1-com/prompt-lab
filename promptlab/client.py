import json
import os
import time
import urllib.error
import urllib.request


class ModelError(Exception):
    pass


def chat(endpoint, model, messages, temperature=None, timeout=60, api_key_env=None):
    """One non-streaming call to an OpenAI-compatible /chat/completions endpoint."""
    body = {"model": model, "messages": messages, "stream": False}
    if temperature is not None:
        body["temperature"] = temperature
    headers = {"Content-Type": "application/json"}
    if api_key_env:
        key = os.environ.get(api_key_env)
        if not key:
            raise ModelError(f"environment variable {api_key_env} is not set")
        headers["Authorization"] = "Bearer " + key

    req = urllib.request.Request(
        endpoint.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:200]
        raise ModelError(f"HTTP {e.code}: {detail}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ModelError(f"could not reach {endpoint}: {getattr(e, 'reason', e)}")
    except ValueError:
        raise ModelError("server did not return JSON")
    elapsed = time.perf_counter() - start

    try:
        text = payload["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise ModelError("response has no choices[0].message.content")
    return text, elapsed
