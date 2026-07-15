from __future__ import annotations

import html
from collections import defaultdict
from pathlib import Path
from typing import Any


def _cards(groups: dict[int, list[dict[str, Any]]]) -> str:
    blocks = []
    for label, items in sorted(groups.items()):
        rows = "".join(
            f"<li><span>{html.escape(item['title'])}</span>"
            f"<small>Pages {', '.join(map(str, item.get('page_numbers', []))) or '—'}</small></li>"
            for item in items
        )
        blocks.append(
            f'<article class="cluster"><h3>Cluster {label + 1}<b>{len(items)} KC</b></h3><ul>{rows}</ul></article>'
        )
    return "".join(blocks)


def _line_chart(rows: list[dict[str, Any]], field: str, title: str, selected_k: int) -> str:
    points = [(int(row["k"]), row.get(field)) for row in rows if row.get(field) is not None]
    if not points:
        return ""
    width, height, left, top, bottom = 620, 260, 55, 24, 42
    values = [float(value) for _, value in points]
    low, high = min(values), max(values)
    spread = high - low or 1.0
    x_step = (width - left - 20) / max(1, len(points) - 1)
    xy = [(left + i * x_step, top + (high - float(v)) / spread * (height - top - bottom)) for i, (_, v) in enumerate(points)]
    polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{6 if k == selected_k else 4}" class="{"chosen" if k == selected_k else ""}"><title>k={k}: {float(v):.4f}</title></circle>'
        for (k, v), (x, y) in zip(points, xy)
    )
    labels = "".join(f'<text x="{x:.1f}" y="{height-15}" text-anchor="middle">{k}</text>' for (k, _), (x, _) in zip(points, xy))
    return f'''<article class="chart"><h2>{html.escape(title)}</h2><svg viewBox="0 0 {width} {height}" role="img">
<line x1="{left}" y1="{top}" x2="{left}" y2="{height-bottom}"/><line x1="{left}" y1="{height-bottom}" x2="{width-10}" y2="{height-bottom}"/>
<polyline points="{polyline}"/>{dots}{labels}<text x="12" y="18">{html.escape(field)}</text><text x="{width-20}" y="{height-15}">k</text></svg></article>'''


def generate_report(kcs: list[dict[str, Any]], result: dict[str, Any], output_path: Path) -> Path:
    by_id = {kc["kc_id"]: kc for kc in kcs}
    kmeans: dict[int, list[dict[str, Any]]] = defaultdict(list)
    hierarchical: dict[int, list[dict[str, Any]]] = defaultdict(list)
    changed = 0
    for item in result["items"]:
        kc = by_id[item["kc_id"]]
        kmeans[item["kmeans_cluster"]].append(kc)
        hierarchical[item["hierarchical_cluster"]].append(kc)
        changed += item["kmeans_cluster"] != item["hierarchical_cluster"]

    diagnostics = result.get("diagnostics", [])
    charts = _line_chart(diagnostics, "inertia", "Elbow method — WCSS / Inertia", result["k"])
    charts += _line_chart(diagnostics, "silhouette", "Silhouette score", result["k"])
    method = "maximum silhouette score" if result.get("selection_method") == "maximum_silhouette_score" else "manual k"
    page = f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>KC clustering report</title><style>
:root{{--bg:#f5f7fb;--card:#fff;--ink:#172033;--muted:#697386;--blue:#315efb;--line:#e4e8f0}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,Segoe UI,sans-serif}}
header{{padding:36px max(28px,calc((100vw - 1500px)/2));background:#172033;color:#fff}}
h1{{margin:0 0 8px;font-size:28px}} header p{{margin:0;color:#bdc7d9}}
.stats{{display:flex;gap:12px;margin-top:20px}} .stat{{background:#ffffff14;border:1px solid #ffffff20;border-radius:10px;padding:10px 16px}}
.stat b{{font-size:20px;display:block}} main{{max-width:1500px;margin:auto;padding:28px}}
.legend{{background:#eaf0ff;border-left:4px solid var(--blue);padding:12px 16px;margin-bottom:24px;border-radius:6px}}
.columns{{display:grid;grid-template-columns:1fr 1fr;gap:24px}} .method>h2{{position:sticky;top:0;z-index:2;background:var(--bg);margin:0;padding:12px 0}}
.cluster{{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:0 0 14px;overflow:hidden;box-shadow:0 2px 8px #17203308}}
.cluster h3{{display:flex;justify-content:space-between;margin:0;padding:13px 16px;background:#f9faff;font-size:16px;border-bottom:1px solid var(--line)}}
.cluster h3 b{{font-size:12px;color:var(--blue);background:#eaf0ff;border-radius:99px;padding:3px 9px}}
.charts{{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-bottom:24px}} .chart{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:15px}}
.chart h2{{font-size:17px;margin:0 0 8px}} svg{{width:100%;height:auto}} svg line{{stroke:#98a2b3;stroke-width:1}} svg polyline{{fill:none;stroke:var(--blue);stroke-width:3}} svg circle{{fill:#fff;stroke:var(--blue);stroke-width:3}} svg circle.chosen{{fill:#ffb020;stroke:#d97706}} svg text{{font-size:12px;fill:var(--muted)}}
ul{{list-style:none;margin:0;padding:5px 16px}} li{{display:flex;justify-content:space-between;gap:16px;padding:9px 0;border-bottom:1px solid #edf0f5}}
li:last-child{{border:0}} small{{color:var(--muted);white-space:nowrap}} @media(max-width:900px){{.columns{{grid-template-columns:1fr}}}}
</style></head><body><header><h1>Knowledge Component Clustering</h1><p>1-AICB_Ngay_1.pdf · K-Means và Ward Hierarchical</p>
<div class="stats"><div class="stat"><b>{len(kcs)}</b>Knowledge Components</div><div class="stat"><b>{result['k']}</b>Clusters / method</div><div class="stat"><b>2</b>Methods compared</div></div></header>
<main><div class="legend">Pipeline đang chọn k bằng <b>{method}</b>. Điểm màu cam là k={result['k']}. Elbow chart là công cụ chẩn đoán bổ sung, không phải tiêu chí chọn tự động hiện tại.</div>
<div class="charts">{charts}</div>
<div class="columns"><section class="method"><h2>K-Means</h2>{_cards(kmeans)}</section>
<section class="method"><h2>Hierarchical</h2>{_cards(hierarchical)}</section></div></main></body></html>"""
    output_path.write_text(page, encoding="utf-8")
    return output_path
