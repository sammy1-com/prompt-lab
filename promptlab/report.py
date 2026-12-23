import html
import statistics
import time

CSS = """
:root{--paper:#f4f0e4;--ink:#23271f;--rule:#c9d3d8;--margin:#d9a0a0;--pass:#2f6b3c;--fail:#a8321f;--mute:#6b6f63}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;
 background-image:repeating-linear-gradient(to bottom,transparent 0,transparent 27px,var(--rule) 27px,var(--rule) 28px);}
main{max-width:1040px;margin:0 auto;padding:32px 24px 64px 64px;border-left:2px solid var(--margin);min-height:100vh;background:rgba(244,240,228,.55)}
h1,h2{font-family:Georgia,"Times New Roman",serif;font-weight:700;margin:0}
h1{font-size:30px}
.sub{color:var(--mute);margin:4px 0 20px;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:13px}
.summary{display:flex;gap:28px;flex-wrap:wrap;margin:0 0 24px;padding:12px 0;border-top:2px solid var(--ink);border-bottom:2px solid var(--ink)}
.summary div{min-width:90px}
.summary b{display:block;font:700 26px Georgia,serif}
.summary span{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--mute)}
.pass{color:var(--pass)}.fail{color:var(--fail)}
table{width:100%;border-collapse:collapse;background:var(--paper)}
th{text-align:left;font:700 12px ui-monospace,Menlo,Consolas,monospace;text-transform:uppercase;letter-spacing:.06em;
 border-bottom:2px solid var(--ink);padding:6px 8px;color:var(--mute)}
td{padding:8px;border-bottom:1px solid var(--rule);vertical-align:top}
td.num{font-family:ui-monospace,Menlo,Consolas,monospace;white-space:nowrap}
.tag{display:inline-block;font:700 12px ui-monospace,Menlo,Consolas,monospace;padding:1px 7px;border:2px solid;letter-spacing:.05em}
.tag.pass{border-color:var(--pass)}.tag.fail{border-color:var(--fail)}
ul.checks{list-style:none;margin:0;padding:0;font-size:13px}
ul.checks li{padding-left:18px;position:relative}
ul.checks li::before{position:absolute;left:0;font-weight:700}
ul.checks li.ok::before{content:"+";color:var(--pass)}
ul.checks li.bad::before{content:"x";color:var(--fail)}
details{margin-top:6px;font-size:13px}
summary{cursor:pointer;color:var(--mute)}
pre{white-space:pre-wrap;word-break:break-word;margin:6px 0 0;padding:8px;background:#ebe6d4;border-left:3px solid var(--ink);
 font:12.5px/1.45 ui-monospace,Menlo,Consolas,monospace}
.err{color:var(--fail);font-size:13px}
footer{margin-top:28px;color:var(--mute);font-size:13px}
@media(max-width:640px){main{padding:20px 12px 40px 22px}table,thead,tbody,tr,td{display:block}thead{display:none}
 td{border-bottom:0;padding:4px 0}tr{border-bottom:1px solid var(--ink);padding:10px 0}}
"""


def e(s):
    return html.escape(str(s), quote=True)


def _run_block(n, run, show_label):
    label = f"Run {n}: " if show_label else ""
    state = "pass" if run["passed"] else "fail"
    parts = [f'<div><span class="tag {state}">{label}{state.upper()}</span></div>']
    if run["error"]:
        parts.append(f'<p class="err">{e(run["error"])}</p>')
    else:
        items = "".join(
            f'<li class="{"ok" if c["ok"] else "bad"}">{e(c["detail"])}</li>' for c in run["checks"]
        )
        parts.append(f'<ul class="checks">{items}</ul>')
        parts.append(f'<details><summary>Model output ({run["latency"]*1000:.0f} ms)</summary><pre>{e(run["output"])}</pre></details>')
    return "".join(parts)


def build_html(results, meta):
    total = len(results)
    passed = sum(r["passed"] for r in results)
    all_runs = [run for r in results for run in r["runs"]]
    lat = [run["latency"] for run in all_runs if not run["error"]]
    run_pass = sum(run["passed"] for run in all_runs)
    rate = 100 * run_pass / len(all_runs) if all_runs else 0
    median = f"{statistics.median(lat)*1000:.0f} ms" if lat else "n/a"
    repeat = meta["repeat"]

    rows = []
    for r in results:
        state = "pass" if r["passed"] else "fail"
        blocks = "".join(_run_block(i, run, repeat > 1) for i, run in enumerate(r["runs"], 1))
        rate_cell = f'{r["passed_runs"]}/{len(r["runs"])}'
        run_lat = [run["latency"] for run in r["runs"] if not run["error"]]
        lat_cell = f"{statistics.mean(run_lat)*1000:.0f} ms" if run_lat else "n/a"
        rows.append(
            f'<tr><td class="num">{r["index"]}</td>'
            f'<td><strong>{e(r["name"])}</strong><details><summary>Prompt sent</summary><pre>{e(r["input"])}</pre></details></td>'
            f'<td class="num"><span class="tag {state}">{state.upper()}</span><br>{rate_cell}</td>'
            f'<td>{blocks}</td><td class="num">{lat_cell}</td></tr>'
        )

    verdict_cls = "pass" if passed == total else "fail"
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime())
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>prompt-lab report</title><style>{CSS}</style></head>
<body><main>
<h1>Prompt test report</h1>
<p class="sub">{e(meta["model"])} at {e(meta["endpoint"])} | {when} | repeat {repeat}{e(meta.get("note", ""))}</p>
<div class="summary">
<div><b class="{verdict_cls}">{passed}/{total}</b><span>cases passed</span></div>
<div><b>{rate:.0f}%</b><span>run pass rate</span></div>
<div><b>{median}</b><span>median latency</span></div>
<div><b>{len(all_runs)}</b><span>model calls</span></div>
</div>
<table><thead><tr><th>#</th><th>Case</th><th>Result</th><th>Checks</th><th>Avg latency</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<footer>A case passes only if every repeat passes. Check matching for contains/not_contains ignores case.</footer>
</main></body></html>
"""
