"""Render plain text or a portable, script-free HTML report."""

from decimal import Decimal
from html import escape


def summary(result):
    counts = "  ".join(f"{k}={v}" for k, v in result["counts"].items())
    return f"{result['name']}  |  {counts}"


def text_report(result):
    lines = [summary(result)]
    for item in result["results"]:
        if item["status"] == "PASS":
            continue
        got = "—" if item["value_v"] is None else item["value_v"] + " V"
        lines.append(
            f"{item['run']} / {item['point']}  {item['status']}  {got}"
            f"  [{item['min_v']}, {item['max_v']}] V"
        )
    return "\n".join(lines)


_CSS = """
*{box-sizing:border-box}
body{margin:0;background:#f4f6f6;color:#172b3b;font:16px/1.5 system-ui,sans-serif}
main{max-width:950px;margin:0 auto;padding:4vw}
header{border-top:5px solid #0c6f68;padding:1rem 0}
h1{margin:.25em 0;font-size:clamp(1.6rem,4vw,2.3rem)}
h1,h2,strong,span{overflow-wrap:anywhere}
h2{font-size:1.1rem;margin:1.6rem 0 .4rem}
p{margin:.5em 0;color:#435469}
aside{display:flex;flex-wrap:wrap;gap:1.5rem;font-family:monospace}
aside b{font-size:1.1rem}
article{background:white;border-top:1px solid #d7e0e3;padding:1rem;
display:grid;grid-template-columns:1.3fr 1fr 1.4fr .65fr;gap:1rem;align-items:center;
break-inside:avoid;font-variant-numeric:tabular-nums}
strong,small{display:block}
small{color:#4a5868}
.pass{color:#086957}
.high,.low{color:#a13027}
.missing{color:#86500e}
.track{display:block;background:#dce3e6;height:8px;position:relative;margin:8px 0 10px}
.band{position:absolute;left:25%;width:50%;height:100%;background:#a7d9ce}
.dot{position:absolute;width:4px;top:-4px;bottom:-4px;transform:translateX(-50%);
background:currentColor}
@media(max-width:650px){article{grid-template-columns:1fr 1fr;gap:.6rem}
aside{gap:.8rem}main{padding:1rem}}
@media print{body{background:white}main{padding:0}h2{break-after:avoid}
*{print-color-adjust:exact}}
"""


def _row(item):
    low = Decimal(item["min_v"])
    high = Decimal(item["max_v"])
    status = item["status"]
    marker = ""
    label = "未测"
    deviation = "缺少记录"
    if item["value_v"] is not None:
        v = Decimal(item["value_v"])
        left = max(0, min(100, 25 + 50 * (v - low) / (high - low)))
        marker = f'<i class="dot" style="left:{left:.3f}%"></i>'
        label = f"{item['value_v']} V"
        deviation = "范围内" if status == "PASS" else f"越界 {item['outside_v']} V"
    return f"""
    <article>
      <span><strong>{escape(item['point'])}</strong><small>{escape(item['net'])}</small></span>
      <span><strong>{label}</strong><small>{deviation}</small></span>
      <span class="{status.lower()}">
        <span class="track" aria-hidden="true"><i class="band"></i>{marker}</span>
        <small>{item['min_v']} ~ {item['max_v']} V</small>
      </span>
      <strong class="{status.lower()}">{status}</strong>
    </article>"""


def html_report(result):
    title = escape(result["name"])
    counts = "".join(
        f'<b class="{k.lower()}">{k} {v}</b>' for k, v in result["counts"].items()
    )
    parts = [f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Boardlog</title><style>{_CSS}</style></head>
<body><main><header><strong>BOARDLOG / VOLTAGE CHECK</strong>
<h1>{title}</h1><aside>{counts}</aside></header>
<p>每行浅绿色区间为该测点的允许范围。竖线表示读数，超出图示范围时停在端点。</p>"""]
    previous = None
    for item in result["results"]:
        if item["run"] != previous:
            previous = item["run"]
            parts.append(f"<h2>批次 {escape(previous)}</h2>")
        parts.append(_row(item))
    parts.append("<p>仅比较已记录的直流电压。未提供任何读数的批次不会出现在报告中。</p></main></body></html>")
    return "\n".join(parts)
