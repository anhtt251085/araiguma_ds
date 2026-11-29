# -*- coding: utf-8 -*-
"""Build a static DSS folder (map + tables) for free static hosts."""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deploy" / "huggingface" / "_stage"


def _esc(x) -> str:
    return html.escape("" if x is None or (isinstance(x, float) and pd.isna(x)) else str(x))


def table(df: pd.DataFrame, cols: list[str] | None = None, fmt: dict | None = None, n: int | None = None) -> str:
    use = df.copy()
    if cols:
        use = use[[c for c in cols if c in use.columns]]
    if n:
        use = use.head(n)
    fmt = fmt or {}
    th = "".join(f"<th>{_esc(c)}</th>" for c in use.columns)
    rows = []
    for _, r in use.iterrows():
        tds = []
        for c in use.columns:
            v = r[c]
            if c in fmt and pd.notna(v):
                tds.append(f"<td>{fmt[c].format(v)}</td>")
            else:
                tds.append(f"<td>{_esc(v)}</td>")
        rows.append("<tr>" + "".join(tds) + "</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def build() -> Path:
    if OUT.exists():
        import shutil

        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    maps = ROOT / "outputs" / "maps" / "capture_heatmap.html"
    (OUT / "map.html").write_bytes(maps.read_bytes())

    wd = pd.read_csv(ROOT / "outputs" / "tables" / "intensity_effort_by_weekday.csv")
    bt = pd.read_csv(ROOT / "outputs" / "tables" / "forecast_backtest_summary.csv")
    pr = pd.read_csv(ROOT / "outputs" / "tables" / "trap_prospective.csv")
    rsf = pd.read_csv(ROOT / "outputs" / "tables" / "habitat_rsf_metrics.csv")
    traps = pd.read_csv(ROOT / "outputs" / "predictions" / "optimal_traps.csv")
    fc = pd.read_csv(ROOT / "outputs" / "predictions" / "monthly_forecast.csv")

    glm_auc = float(rsf.loc[rsf["model"] == "logistic_glm", "roc_auc_blocked"].iloc[0])
    naive_mae = float(bt.loc[bt["model"] == "seasonal_naive", "mae"].iloc[0])
    prophet_mae = float(bt.loc[bt["model"] == "prophet", "mae"].iloc[0])
    st_cov = float(pr.loc[pr["method"] == "st_only", "coverage_share"].iloc[0])
    rnd_cov = float(pr.loc[pr["method"] == "random", "coverage_share"].iloc[0])

    traps_html = table(
        traps.sort_values("route_order"),
        ["route_order", "trap_id", "blend_score", "why_this_site"],
        {"blend_score": "{:.3f}"},
        25,
    )
    effort_html = table(
        wd,
        ["day", "n_days", "mean_captures", "share_zero"],
        {"mean_captures": "{:.2f}", "share_zero": "{:.0%}"},
    )
    backtest_html = table(
        bt,
        ["model", "mae", "rmse", "mape", "winner"],
        {"mae": "{:.2f}", "rmse": "{:.2f}", "mape": "{:.1f}"},
    )
    cov_html = table(
        pr,
        ["method", "n_traps", "coverage_share", "radius_m"],
        {"coverage_share": "{:.1%}"},
    )
    fc_html = table(
        fc.tail(18),
        ["ds", "y", "yhat", "yhat_naive", "yhat_prophet", "preferred_model"],
        {"y": "{:.0f}", "yhat": "{:.1f}", "yhat_naive": "{:.1f}", "yhat_prophet": "{:.1f}"},
    )

    page = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>太田市アライグマ DSS</title>
<style>
:root {{ --navy:#1F4E79; --teal:#2E7D74; --gold:#C4A35A; --ink:#1a1a1a; --bg:#f6f8fa; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family:"Yu Gothic","YuGothic","Noto Sans JP",sans-serif; color:var(--ink); background:var(--bg); }}
header {{ background:var(--navy); color:#fff; padding:1.1rem 1.4rem; }}
header p {{ margin:.25rem 0 0; opacity:.85; font-size:.95rem; }}
.wrap {{ max-width:1200px; margin:0 auto; padding:1rem 1.2rem 2.5rem; }}
.kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:.75rem; margin:1rem 0 1.25rem; }}
.kpi {{ background:#fff; border:1px solid #d5dee6; border-radius:10px; padding:.85rem 1rem; }}
.kpi b {{ display:block; font-size:1.35rem; color:var(--navy); }}
.kpi span {{ font-size:.8rem; color:#555; }}
.panel {{ background:#fff; border:1px solid #d5dee6; border-radius:12px; padding:1rem; margin:1rem 0; }}
h2 {{ margin:.2rem 0 .8rem; font-size:1.15rem; color:var(--navy); }}
iframe {{ width:100%; height:640px; border:0; border-radius:8px; background:#fff; }}
table {{ border-collapse:collapse; width:100%; font-size:.85rem; }}
th,td {{ border-bottom:1px solid #e6edf2; padding:.4rem .5rem; text-align:left; }}
th {{ background:#f0f5f8; }}
.note {{ font-size:.85rem; color:#444; line-height:1.5; }}
footer {{ font-size:.8rem; color:#666; margin-top:1.5rem; }}
</style>
</head>
<body>
<header>
  <h1 style="margin:0;font-size:1.35rem;">太田市アライグマ — Decision Support</h1>
  <p>Encounter process · habitat · trap recommendations · 事前計算済み結果</p>
</header>
<div class="wrap">
  <div class="kpis">
    <div class="kpi"><b>807</b><span>捕獲レコード（842→重複除去）</span></div>
    <div class="kpi"><b>{glm_auc:.2f}</b><span>生息地 GLM AUC（2 km block）</span></div>
    <div class="kpi"><b>{naive_mae:.1f}</b><span>DSS 翌月件数 MAE（seasonal naive）</span></div>
    <div class="kpi"><b>{100*st_cov:.1f}%</b><span>2025 予測的被覆（ST / 乱数 {100*rnd_cov:.1f}%）</span></div>
  </div>

  <div class="panel">
    <h2>地図（OSM / 衛星由来レイヤ + 推奨罠）</h2>
    <iframe src="map.html" title="capture heatmap"></iframe>
    <p class="note">ピンは推奨檻。ヒートは捕獲密度。1 km 予測面は座標そのものではない。</p>
  </div>

  <div class="panel">
    <h2>推奨罠（25地点・ルート順）</h2>
    {traps_html}
  </div>

  <div class="panel">
    <h2>努力量（曜日プロキシ）</h2>
    <p class="note">罠夜数は台帳に無い。暦日ゼロ込みの日次件数。土日は構造的ゼロ（点検カレンダー）。</p>
    {effort_html}
  </div>

  <div class="panel">
    <h2>翌月件数のバックテスト</h2>
    <p class="note">Prophet MAE {prophet_mae:.1f}。勝者は seasonal naive。DSS の yhat は勝者を使う。人員計画には使わない。</p>
    {backtest_html}
  </div>

  <div class="panel">
    <h2>予測的カバレッジ（学習≤2024、評価 2025、25地点・500 m）</h2>
    {cov_html}
  </div>

  <div class="panel">
    <h2>月次件数（DSS = seasonal naive）</h2>
    {fc_html}
  </div>

  <p class="note">個体数 N と檻あたり成功率は、この台帳からは識別できない。強度 λ(s,t)＝生息地×季節性×努力量。</p>
  <footer>静的ミラー（Streamlit 全文の代替）。データは太田市捕獲台帳に基づく。</footer>
</div>
</body>
</html>
"""
    (OUT / "index.html").write_text(page, encoding="utf-8")
    readme = """---
title: Ota Raccoon DSS
emoji: 🗺️
colorFrom: green
colorTo: blue
sdk: static
pinned: false
---

太田市アライグマ DSS（静的ミラー：地図・推奨罠・努力量・予測）。
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print("wrote", OUT)
    return OUT


if __name__ == "__main__":
    build()
