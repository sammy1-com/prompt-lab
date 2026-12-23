import argparse
import sys

from . import __version__, config, report, runner

USE_COLOUR = sys.stdout.isatty()


def paint(text, code):
    return f"\033[{code}m{text}\033[0m" if USE_COLOUR else text


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="promptlab",
        description="Run test cases against prompts on an OpenAI-compatible chat endpoint.",
    )
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run a test file and write a report")
    run.add_argument("tests", help="YAML or JSON test file")
    run.add_argument("--out", default="report.html", help="HTML report path (default report.html)")
    run.add_argument("--repeat", type=int, default=1, help="run each case N times and report the pass rate")
    run.add_argument("--temperature", type=float, default=None, help="sampling temperature sent to the model")
    run.add_argument("--timeout", type=float, default=60, help="seconds to wait per request (default 60)")
    args = ap.parse_args(argv)

    if args.repeat < 1:
        ap.error("--repeat must be at least 1")

    try:
        cfg = config.load_file(args.tests)
    except (OSError, config.ConfigError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    def show(r):
        tag = paint("PASS", "32") if r["passed"] else paint("FAIL", "31")
        extra = f"  ({r['passed_runs']}/{len(r['runs'])} runs)" if len(r["runs"]) > 1 else ""
        print(f"{tag}  {r['name']}{extra}")
        if not r["passed"]:
            first_bad = next(run for run in r["runs"] if not run["passed"])
            if first_bad["error"]:
                print(f"      {first_bad['error']}")
            for c in first_bad["checks"]:
                if not c["ok"]:
                    print(f"      failed: {c['detail']}")

    try:
        results = runner.run_all(cfg, repeat=args.repeat, temperature=args.temperature,
                                 timeout=args.timeout, progress=show)
    except config.ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    passed = sum(r["passed"] for r in results)
    meta = {"model": cfg["model"], "endpoint": cfg["endpoint"], "repeat": args.repeat}
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(report.build_html(results, meta))

    summary = f"{passed}/{len(results)} cases passed. Report: {args.out}"
    print(paint(summary, "32" if passed == len(results) else "31"))
    return 0 if passed == len(results) else 1
