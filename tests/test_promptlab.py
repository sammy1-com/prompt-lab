import json
import os
import subprocess
import sys
import textwrap

import pytest

sys.path.insert(0, os.path.dirname(__file__))
import fake_server  # noqa: E402

from promptlab import checks, config  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(__file__))


@pytest.fixture()
def server():
    s = fake_server.start()
    yield s
    s.shutdown()


def write_tests(tmp_path, server, cases, name="tests.json", extra=None):
    cfg = {
        "endpoint": f"http://127.0.0.1:{server.server_port}/v1",
        "model": "fake",
        "prompts": {"capital": {"template": "What is the capital of {{country}}?", "system": "Be brief."}},
        "cases": cases,
    }
    cfg.update(extra or {})
    p = tmp_path / name
    p.write_text(json.dumps(cfg))
    return p


def cli(tests, out, *args):
    return subprocess.run(
        [sys.executable, "-m", "promptlab", "run", str(tests), "--out", str(out), *args],
        cwd=ROOT, capture_output=True, text=True,
    )


def test_all_pass_exit_zero_and_report(tmp_path, server):
    t = write_tests(tmp_path, server, [
        {"prompt": "capital", "vars": {"country": "France"}, "checks": [{"contains": "paris"}, {"max_words": 10}]},
    ])
    out = tmp_path / "r.html"
    r = cli(t, out)
    assert r.returncode == 0, r.stdout + r.stderr
    page = out.read_text()
    assert "1/1" in page and "Paris" in page
    # system message and rendered template reached the server
    msgs = server.requests[0]["body"]["messages"]
    assert msgs[0] == {"role": "system", "content": "Be brief."}
    assert msgs[1]["content"] == "What is the capital of France?"


def test_failure_exit_one(tmp_path, server):
    t = write_tests(tmp_path, server, [
        {"prompt": "capital", "vars": {"country": "Japan"}, "checks": [{"contains": "Tokyo"}]},
    ])
    r = cli(t, tmp_path / "r.html")
    assert r.returncode == 1
    assert "FAIL" in r.stdout


def test_repeat_and_temperature(tmp_path, server):
    t = write_tests(tmp_path, server, [
        {"prompt": "capital", "vars": {"country": "France"}, "checks": [{"contains": "Paris"}]},
    ])
    r = cli(t, tmp_path / "r.html", "--repeat", "3", "--temperature", "0.2")
    assert r.returncode == 0
    assert len(server.requests) == 3
    assert server.requests[0]["body"]["temperature"] == 0.2


def test_server_error_counts_as_failure(tmp_path):
    s = fake_server.start(fail=True)
    try:
        t = write_tests(tmp_path, s, [
            {"prompt": "capital", "vars": {"country": "France"}, "checks": [{"contains": "Paris"}]},
        ])
        out = tmp_path / "r.html"
        r = cli(t, out)
        assert r.returncode == 1
        assert "HTTP 500" in out.read_text()
    finally:
        s.shutdown()


def test_unreachable_server(tmp_path):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({
        "endpoint": "http://127.0.0.1:9/v1", "model": "m",
        "prompts": {"a": "hi"}, "cases": [{"prompt": "a", "checks": [{"contains": "x"}]}],
    }))
    r = cli(p, tmp_path / "r.html", "--timeout", "2")
    assert r.returncode == 1
    assert "could not reach" in r.stdout


def test_output_is_escaped_in_report(tmp_path, server):
    t = write_tests(tmp_path, server, [
        {"prompt": "capital", "vars": {"country": "<script>alert(1)</script>"}, "checks": [{"contains": "sure"}]},
    ])
    out = tmp_path / "r.html"
    cli(t, out)
    assert "<script>alert(1)" not in out.read_text()


def test_yaml_file_and_api_key(tmp_path, server):
    pytest.importorskip("yaml")
    p = tmp_path / "t.yaml"
    p.write_text(textwrap.dedent(f"""
        endpoint: http://127.0.0.1:{server.server_port}/v1
        model: fake
        api_key_env: PL_TEST_KEY
        prompts:
          capital: "What is the capital of {{{{country}}}}?"
        cases:
          - prompt: capital
            vars: {{country: France}}
            checks:
              - contains: Paris
    """))
    env = dict(os.environ, PL_TEST_KEY="secret")
    r = subprocess.run([sys.executable, "-m", "promptlab", "run", str(p), "--out", str(tmp_path / "r.html")],
                       cwd=ROOT, capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert server.requests[0]["auth"] == "Bearer secret"


def test_bad_config_exit_two(tmp_path):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"model": "m", "prompts": {"a": "x"}, "cases": [{"prompt": "nope", "checks": ["json_valid"]}]}))
    r = cli(p, tmp_path / "r.html")
    assert r.returncode == 2
    assert "unknown prompt" in r.stderr


def test_missing_var_is_config_error():
    with pytest.raises(config.ConfigError):
        config.render("hello {{name}}", {})


@pytest.mark.parametrize("kind,arg,output,expected", [
    ("contains", "Paris", "it is paris", True),
    ("not_contains", "Kyoto", "Kyoto", False),
    ("regex", r"^\d+$", "a\n42x", False),
    ("regex", r"\d+", "a 42", True),
    ("equals", "yes", " yes\n", True),
    ("json_valid", True, '{"a": 1}', True),
    ("json_valid", True, "not json", False),
    ("json_valid", True, '```json\n{"a": 1}\n```', True),
    ("json_has_keys", ["a", "b"], '{"a": 1}', False),
    ("json_has_keys", ["a"], '{"a": 1}', True),
    ("json_has_keys", ["a"], "[1]", False),
    ("max_words", 3, "one two three", True),
    ("max_words", 2, "one two three", False),
    ("min_words", 3, "one two", False),
])
def test_checks(kind, arg, output, expected):
    assert checks.run_check(kind, arg, output)[0] is expected
