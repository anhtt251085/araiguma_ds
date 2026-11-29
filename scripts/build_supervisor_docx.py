"""Supervisor-facing Japanese Word paper with figures (no filenames / config / i18n)."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "tables"
FIGDIR = ROOT / "docs" / "figures"
OUT = ROOT / "docs" / "太田市アライグマ遭遇強度_指導教員提出用.docx"

BODY = "游明朝"
HEAD = "游ゴシック"
NAVY = "#1F4E79"
TEAL = "#2E7D74"
GOLD = "#C4A35A"
RUST = "#B85C38"
GRAY = "#5C6570"
PALE = "#E8EEF4"

JP_MONTH = ["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"]
JP_DOW = ["月", "火", "水", "木", "金", "土", "日"]
RSF_LABEL = {
    "dist_water_m": "水路までの距離",
    "dist_forest_m": "森林までの距離",
    "dist_farm_m": "農地までの距離",
    "elevation_m": "標高",
    "dist_city_center_m": "市中心までの距離",
    "buf_500m_forest_pct": "500 m内・森林率",
    "buf_500m_farm_pct": "500 m内・農地率",
    "buf_500m_urban_pct": "500 m内・市街率",
    "buf_500m_water_pct": "500 m内・水面率",
    "buf_500m_shannon": "500 m内・景観多様度",
    "buf_500m_forest_edge_density": "500 m内・森林エッジ密度",
    "buf_500m_forest_connectivity": "500 m内・森林連結性",
}


def _jp_font() -> str:
    from matplotlib import font_manager

    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in ("Yu Gothic", "Yu Gothic UI", "Meiryo", "MS Gothic", "Noto Sans CJK JP"):
        if name in available:
            return name
    return "sans-serif"


def setup_mpl() -> None:
    plt.rcParams.update(
        {
            "font.family": _jp_font(),
            "axes.unicode_minus": False,
            "figure.dpi": 140,
            "savefig.dpi": 200,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": GRAY,
            "axes.labelcolor": "#1a1a1a",
            "text.color": "#1a1a1a",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": "#E5E7EB",
            "grid.linewidth": 0.6,
            "axes.axisbelow": True,
            "font.size": 10,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
        }
    )


def savefig(fig: plt.Figure, name: str) -> Path:
    FIGDIR.mkdir(parents=True, exist_ok=True)
    path = FIGDIR / name
    fig.savefig(path)
    plt.close(fig)
    return path


def style_ax(ax) -> None:
    ax.tick_params(colors="#333333", length=3)
    ax.yaxis.label.set_color("#1a1a1a")
    ax.xaxis.label.set_color("#1a1a1a")


def _load_geojson_points(path: Path) -> pd.DataFrame:
    import json

    data = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for feat in data.get("features", []):
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or [None, None]
        props = dict(feat.get("properties") or {})
        props["lon"] = coords[0]
        props["lat"] = coords[1]
        rows.append(props)
    return pd.DataFrame(rows)


def _make_geocode_figures() -> dict[str, Path]:
    figs: dict[str, Path] = {}

    fig, ax = plt.subplots(figsize=(10.2, 3.35))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 3.35)
    ax.axis("off")
    flow = [
        (0.12, 1.55, "台帳の住所\n（測位は無い）"),
        (2.18, 1.55, "検索文の組立\n市・県・国を付与"),
        (4.24, 1.55, "ジオコーダ\n主→補助"),
        (6.30, 1.55, "緯度・経度\n＋精度クラス"),
        (8.36, 1.55, "投影座標\nメートル"),
    ]
    for x, y, lab in flow:
        ax.add_patch(plt.Rectangle((x, y), 1.78, 1.35, facecolor=PALE, edgecolor=NAVY, lw=1.4, zorder=2))
        ax.text(x + 0.89, y + 0.68, lab, ha="center", va="center", fontsize=9.2, color=NAVY, zorder=3)
        if x < 8:
            ax.annotate("", xy=(x + 2.02, y + 0.68), xytext=(x + 1.82, y + 0.68), arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.4))
    ax.add_patch(plt.Rectangle((0.12, 0.18), 4.90, 1.15, facecolor="#F7F1E3", edgecolor=GOLD, lw=1.2))
    ax.text(2.57, 0.75, "失敗 → 欠測のまま残す\n市役所座標では埋めない", ha="center", va="center", fontsize=9, color="#5A4A20")
    ax.add_patch(plt.Rectangle((5.20, 0.18), 4.84, 1.15, facecolor="#E7F2F0", edgecolor=TEAL, lw=1.2))
    ax.text(7.62, 0.75, "成功点だけ地図・距離・生息地へ\n（807件中 728件、90.2%）", ha="center", va="center", fontsize=9, color=TEAL)
    figs["geocode_flow"] = savefig(fig, "fig_geocode_flow.png")

    fig, ax = plt.subplots(figsize=(10.2, 3.55))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 3.55)
    ax.axis("off")
    ax.text(0.25, 3.22, "検索文の作り方（他都市への誤ヒットを防ぐ）", fontsize=11.5, fontweight="bold", color=NAVY)
    boxes = [
        (0.25, 1.85, 2.9, 1.15, "記録", "住所：○○町1-2-3\n地区：沢野"),
        (3.55, 1.85, 6.4, 1.15, "採用する検索文", "① ○○町1-2-3，太田市，群馬県，Japan\n② ○○町1-2-3，沢野，太田市，群馬県，Japan"),
        (0.25, 0.25, 4.55, 1.35, "送らない", "番地だけ（1-2-3）\n市名の無い町名だけ\n他県の同名地名"),
        (5.05, 0.25, 4.9, 1.35, "返すもの", "緯度・経度（世界測地系）\n精度：屋上／補間／重心／概略\n失敗なら空"),
    ]
    for x, y, w, h, title, body in boxes:
        ax.add_patch(plt.Rectangle((x, y), w, h, facecolor=PALE, edgecolor=NAVY, lw=1.2))
        ax.text(x + 0.18, y + h - 0.28, title, fontsize=10, fontweight="bold", color=NAVY)
        ax.text(x + 0.18, y + 0.18, body, fontsize=9.2, color="#222", va="bottom")
    figs["geocode_query"] = savefig(fig, "fig_geocode_query.png")

    cap_path = ROOT / "outputs" / "gis" / "captures.geojson"
    trap_path = ROOT / "outputs" / "gis" / "optimal_traps.geojson"
    cap = _load_geojson_points(cap_path) if cap_path.exists() else pd.DataFrame()
    traps = _load_geojson_points(trap_path) if trap_path.exists() else pd.DataFrame()
    hall = (139.3754, 36.2911)

    if not cap.empty:
        fig, ax = plt.subplots(figsize=(8.4, 6.4))
        dw = pd.to_numeric(cap.get("dist_water_m"), errors="coerce")
        sc = ax.scatter(
            cap["lon"],
            cap["lat"],
            c=dw,
            cmap="Blues_r",
            s=18,
            alpha=0.55,
            edgecolors="none",
            vmin=0,
            vmax=800,
        )
        ax.scatter([hall[0]], [hall[1]], marker="*", s=220, color=GOLD, edgecolors="#333", linewidths=0.6, zorder=5, label="市役所（参照点）")
        cbar = fig.colorbar(sc, ax=ax, fraction=0.035, pad=0.02)
        cbar.set_label("最寄り水路までの距離（m）")
        ax.set_xlabel("経度")
        ax.set_ylabel("緯度")
        ax.set_aspect("equal", adjustable="box")
        ax.legend(frameon=False, loc="lower right")
        style_ax(ax)
        figs["capture_map"] = savefig(fig, "fig_capture_map.png")

        uniq = cap.groupby(["lat", "lon"]).size().rename("n").reset_index()
        fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.7))
        axes[0].hist(uniq["n"], bins=range(1, int(uniq["n"].max()) + 2), color=NAVY, align="left")
        axes[0].set_xlabel("同一座標に重なる捕獲件数")
        axes[0].set_ylabel("座標の数")
        axes[0].set_title(f"ユニーク座標 {len(uniq)} ／ 点 {len(cap)}")
        axes[1].hexbin(cap["lon"], cap["lat"], gridsize=28, cmap="YlOrRd", mincnt=1)
        axes[1].set_xlabel("経度")
        axes[1].set_ylabel("緯度")
        axes[1].set_title("座標の密度（六角ビン）")
        axes[1].set_aspect("equal", adjustable="box")
        for a in axes:
            style_ax(a)
        fig.tight_layout()
        figs["geocode_collapse"] = savefig(fig, "fig_geocode_collapse.png")

        cents = pd.read_csv(TABLES / "insight_yearly_centroids.csv")
        fig, ax = plt.subplots(figsize=(8.4, 6.2))
        ax.scatter(cap["lon"], cap["lat"], s=10, color="#C5D0DA", alpha=0.45, label="ジオコード点")
        if not traps.empty:
            ax.scatter(traps["lon"], traps["lat"], s=55, marker="^", color=RUST, edgecolors="white", linewidths=0.4, zorder=4, label="推奨罠（25地点）")
        ax.plot(cents["lon_mean"], cents["lat_mean"], color=NAVY, lw=1.4, zorder=5)
        ax.scatter(cents["lon_mean"], cents["lat_mean"], s=42, color=NAVY, zorder=6, label="年次重心")
        for _, r in cents.iterrows():
            ax.annotate(str(int(r["year"])), (r["lon_mean"], r["lat_mean"]), textcoords="offset points", xytext=(4, 4), fontsize=8, color=NAVY)
        ax.scatter([hall[0]], [hall[1]], marker="*", s=200, color=GOLD, edgecolors="#333", linewidths=0.5, zorder=7, label="市役所")
        ax.set_xlabel("経度")
        ax.set_ylabel("緯度")
        ax.set_aspect("equal", adjustable="box")
        ax.legend(frameon=False, loc="lower right", fontsize=8.5)
        style_ax(ax)
        figs["map_traps"] = savefig(fig, "fig_map_traps.png")

    fig, ax = plt.subplots(figsize=(10.2, 3.15))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 3.15)
    ax.axis("off")
    layers = [
        ("背景地図", "道路・地名"),
        ("核密度", "捕獲の平滑強度"),
        ("景観", "水路・森林・農地"),
        ("点", "捕獲マーカー"),
        ("意思決定", "推奨罠・予測格子"),
    ]
    for i, (title, sub) in enumerate(layers):
        y = 0.35 + i * 0.52
        ax.add_patch(plt.Rectangle((1.4, y), 7.4, 0.46, facecolor=PALE if i % 2 == 0 else "#D9E4EF", edgecolor=NAVY, lw=1.0, zorder=2))
        ax.text(5.1, y + 0.23, f"{title}　—　{sub}", ha="center", va="center", fontsize=10.5, color=NAVY, zorder=3)
    ax.text(5.1, 2.95, "地図は座標の上にレイヤを重ねて作る（下から背景、上に意思決定）", ha="center", fontsize=10, color="#333")
    figs["map_layers"] = savefig(fig, "fig_map_layers.png")
    return figs


def make_figures() -> dict[str, Path]:
    setup_mpl()
    figs: dict[str, Path] = {}

    # --- conceptual process ---
    fig, ax = plt.subplots(figsize=(10.2, 2.6))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 2.6)
    ax.axis("off")
    boxes = [
        (0.15, "生息地\n適性 (s)"),
        (3.55, "季節性\nフェノロジー (t)"),
        (6.95, "努力量\n点検カレンダー (t)"),
    ]
    for x, lab in boxes:
        ax.add_patch(
            plt.Rectangle((x, 0.55), 2.55, 1.55, facecolor=PALE, edgecolor=NAVY, lw=1.6, zorder=2)
        )
        ax.text(x + 1.275, 1.32, lab, ha="center", va="center", fontsize=11, color=NAVY, zorder=3)
    for x in (2.75, 6.15):
        ax.annotate("", xy=(x + 0.75, 1.32), xytext=(x, 1.32), arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.6))
        ax.text(x + 0.38, 1.55, "×", ha="center", color=RUST, fontsize=14, fontweight="bold")
    ax.text(5.1, 0.18, "観測強度  λ(s, t)  ＝  遭遇過程（存在 × 発見）", ha="center", fontsize=11, color="#222")
    ax.set_title("図の概念：捕獲は個体数そのものではなく、遭遇強度として観測される", loc="left", pad=8)
    figs["concept"] = savefig(fig, "fig_concept.png")

    # --- pipeline ---
    fig, ax = plt.subplots(figsize=(10.2, 2.15))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 2.15)
    ax.axis("off")
    steps = ["統合", "品質管理", "欠測補完", "空間化", "特徴量", "モデル", "評価"]
    w = 1.18
    for i, lab in enumerate(steps):
        x = 0.18 + i * 1.42
        ax.add_patch(plt.Rectangle((x, 0.55), w, 1.05, facecolor=NAVY if i in (5, 6) else PALE, edgecolor=NAVY, lw=1.3))
        ax.text(x + w / 2, 1.07, lab, ha="center", va="center", fontsize=10.5, color="white" if i in (5, 6) else NAVY, fontweight="bold")
        if i < len(steps) - 1:
            ax.annotate("", xy=(x + w + 0.22, 1.07), xytext=(x + w + 0.04, 1.07), arrowprops=dict(arrowstyle="->", color=GRAY, lw=1.3))
    ax.text(5.1, 0.18, "データサイエンスの処理連鎖（各段の出力が次段の入力。未来情報は履歴特徴に入れない）", ha="center", fontsize=9.5, color="#444")
    figs["pipeline"] = savefig(fig, "fig_pipeline.png")

    figs.update(_make_geocode_figures())

    annual = pd.read_csv(TABLES / "insight_annual_captures.csv")
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    colors = [NAVY if y < 2026 else GOLD for y in annual["year"]]
    ax.bar(annual["year"].astype(str), annual["captures"], color=colors, width=0.62)
    for x, y in zip(annual["year"].astype(str), annual["captures"]):
        ax.text(x, y + 4, str(int(y)), ha="center", fontsize=9)
    ax.set_ylabel("捕獲件数")
    ax.set_xlabel("年（2026年は3月までの部分年）")
    ax.set_ylim(0, max(annual["captures"]) * 1.18)
    style_ax(ax)
    figs["annual"] = savefig(fig, "fig_annual.png")

    monthly = pd.read_csv(TABLES / "insight_monthly_trend.csv")
    monthly["capture_date"] = pd.to_datetime(monthly["capture_date"])
    fig, ax = plt.subplots(figsize=(9.4, 3.6))
    ax.plot(monthly["capture_date"], monthly["captures"], color=NAVY, lw=1.7)
    ax.fill_between(monthly["capture_date"], monthly["captures"], color=NAVY, alpha=0.12)
    ax.set_ylabel("月次捕獲件数")
    ax.set_xlabel("年月")
    style_ax(ax)
    figs["monthly"] = savefig(fig, "fig_monthly.png")

    seas = pd.read_csv(TABLES / "insight_seasonal_profile.csv")
    fig, ax = plt.subplots(figsize=(7.2, 3.5))
    ax.bar(seas["month"], seas["avg_captures"], color=TEAL, width=0.72, yerr=seas["std_captures"], capsize=3, ecolor=GRAY)
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(JP_MONTH)
    ax.set_ylabel("年平均の月次件数")
    ax.set_xlabel("月")
    style_ax(ax)
    figs["season"] = savefig(fig, "fig_season.png")

    wd = pd.read_csv(TABLES / "intensity_effort_by_weekday.csv")
    fig, ax = plt.subplots(figsize=(6.8, 3.5))
    cols = [NAVY] * 5 + [RUST, RUST]
    ax.bar(JP_DOW, wd["mean_captures"], color=cols, width=0.7)
    ax.set_ylabel("1日あたり平均捕獲件数（ゼロ日を含む）")
    ax.set_xlabel("曜日")
    style_ax(ax)
    figs["weekday"] = savefig(fig, "fig_weekday.png")

    hr = pd.read_csv(TABLES / "insight_hour_profile.csv")
    hours = pd.DataFrame({"hour": range(24)}).merge(hr, on="hour", how="left").fillna(0)
    fig, ax = plt.subplots(figsize=(8.4, 3.5))
    ax.bar(hours["hour"], hours["captures"], color=np.where((hours["hour"] >= 9) & (hours["hour"] <= 11), NAVY, "#A9B7C6"), width=0.78)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("記録時刻（時）")
    ax.set_ylabel("件数")
    ax.set_xlim(-0.6, 23.6)
    style_ax(ax)
    figs["hour"] = savefig(fig, "fig_hour.png")

    glm = pd.read_csv(TABLES / "intensity_effort_glm.csv")
    a = glm[glm["model"] == "effort_phenology"].copy()
    a["term"] = a["term"].astype(str)
    # weekday IRR vs Monday; hide complete-separation weekend
    dow_map = {f"C(dow)[T.{i}]": JP_DOW[i] for i in range(1, 7)}
    dow_rows = [{"dow": "月", "irr": 1.0, "lo": 1.0, "hi": 1.0}]
    for _, r in a.iterrows():
        if r["term"] in dow_map:
            b, se = float(r["coef"]), float(r["stderr"])
            if abs(b) > 10:
                continue
            irr = float(np.exp(b))
            dow_rows.append({"dow": dow_map[r["term"]], "irr": irr, "lo": float(np.exp(b - 1.96 * se)), "hi": float(np.exp(b + 1.96 * se))})
    dow_rows.append({"dow": "土", "irr": 0.0, "lo": 0.0, "hi": 0.0})
    dow_rows.append({"dow": "日", "irr": 0.0, "lo": 0.0, "hi": 0.0})
    dplot = pd.DataFrame(dow_rows)
    fig, ax = plt.subplots(figsize=(6.8, 3.5))
    yerr = np.vstack([dplot["irr"] - dplot["lo"], dplot["hi"] - dplot["irr"]])
    ax.bar(dplot["dow"], dplot["irr"], color=[NAVY] * 5 + [RUST, RUST], width=0.7, yerr=yerr, capsize=3, ecolor=GRAY)
    ax.axhline(1.0, color=GRAY, ls="--", lw=0.9)
    ax.set_ylabel("月曜日を1とした発生率比")
    ax.set_xlabel("曜日（ポアソンGLM、暦日ゼロ込み）")
    style_ax(ax)
    figs["effort_irr"] = savefig(fig, "fig_effort_irr.png")

    mon_rows = [{"month": 1, "irr": 1.0, "lo": 1.0, "hi": 1.0}]
    for _, r in a.iterrows():
        t = r["term"]
        if t.startswith("C(month)[T."):
            m = int(t.split("[T.")[1].split("]")[0])
            b, se = float(r["coef"]), float(r["stderr"])
            mon_rows.append({"month": m, "irr": float(np.exp(b)), "lo": float(np.exp(b - 1.96 * se)), "hi": float(np.exp(b + 1.96 * se))})
    mplot = pd.DataFrame(mon_rows).sort_values("month")
    fig, ax = plt.subplots(figsize=(7.4, 3.5))
    yerr = np.vstack([mplot["irr"] - mplot["lo"], mplot["hi"] - mplot["irr"]])
    ax.bar(mplot["month"], mplot["irr"], color=TEAL, width=0.72, yerr=yerr, capsize=3, ecolor=GRAY)
    ax.axhline(1.0, color=GRAY, ls="--", lw=0.9)
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(JP_MONTH)
    ax.set_ylabel("1月を1とした発生率比")
    ax.set_xlabel("月（曜日を調整した残差季節性）")
    style_ax(ax)
    figs["month_irr"] = savefig(fig, "fig_month_irr.png")

    tb = pd.read_csv(TABLES / "insight_weather_temp_bins.csv")
    fig, ax = plt.subplots(figsize=(7.0, 3.5))
    ax.bar(tb["temp_bin"], tb["avg_daily_captures"], color=GOLD, width=0.65)
    ax.set_ylabel("捕獲日の平均件数")
    ax.set_xlabel("気温階級（捕獲が発生した日）")
    style_ax(ax)
    figs["temp"] = savefig(fig, "fig_temp.png")

    water = pd.read_csv(TABLES / "insight_captures_by_water_bin.csv")
    farm = pd.read_csv(TABLES / "insight_captures_by_farm_bin.csv")
    water_lab = ["≦100 m", "100–200", "200–500", "500–1000", ">1000"]
    farm_lab = ["≦50 m", "50–100", "100–200", "200–500", ">500"]
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.55))
    axes[0].bar(range(len(water)), water["share"] * 100, color=NAVY, width=0.7)
    axes[0].set_xticks(range(len(water)))
    axes[0].set_xticklabels(water_lab, rotation=20, ha="right")
    axes[0].set_ylabel("捕獲の構成比（%）")
    axes[0].set_title("最寄り水路までの距離")
    axes[1].bar(range(len(farm)), farm["share"] * 100, color=TEAL, width=0.7)
    axes[1].set_xticks(range(len(farm)))
    axes[1].set_xticklabels(farm_lab, rotation=20, ha="right")
    axes[1].set_title("最寄り農地までの距離")
    for ax in axes:
        style_ax(ax)
    fig.tight_layout()
    figs["landscape"] = savefig(fig, "fig_landscape.png")

    coef = pd.read_csv(TABLES / "habitat_rsf_coefs.csv")
    g = coef[coef["model"] == "logistic_glm"].copy()
    g["label"] = g["feature"].map(RSF_LABEL).fillna(g["feature"])
    g = g.sort_values("coef")
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    colors = [TEAL if v < 0 else RUST for v in g["coef"]]
    ax.barh(g["label"], g["coef"], color=colors, height=0.72)
    ax.axvline(0, color="#333", lw=0.8)
    ax.set_xlabel("標準化ロジスティック回帰係数（正＝存在しやすい）")
    style_ax(ax)
    figs["rsf_coef"] = savefig(fig, "fig_rsf_coef.png")

    met = pd.read_csv(TABLES / "habitat_rsf_metrics.csv")
    labels = ["GLM\n（空間ブロック）", "GLM\n（ランダム分割）", "ランダム森林\n（空間ブロック）", "ランダム森林\n（ランダム分割）"]
    vals = [
        float(met.loc[met["model"] == "logistic_glm", "roc_auc_blocked"].iloc[0]),
        float(met.loc[met["model"] == "logistic_glm", "roc_auc_random_split"].iloc[0]),
        float(met.loc[met["model"] == "random_forest", "roc_auc_blocked"].iloc[0]),
        float(met.loc[met["model"] == "random_forest", "roc_auc_random_split"].iloc[0]),
    ]
    fig, ax = plt.subplots(figsize=(7.4, 3.7))
    bars = ax.bar(labels, vals, color=[NAVY, "#7A9BB8", TEAL, "#8FBFB8"], width=0.62)
    ax.axhline(0.5, color=GRAY, ls="--", lw=0.9, label="無作為")
    ax.set_ylabel("ROC-AUC")
    ax.set_ylim(0.45, 1.05)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.2f}", ha="center", fontsize=9)
    style_ax(ax)
    figs["rsf_auc"] = savefig(fig, "fig_rsf_auc.png")

    st = pd.read_csv(TABLES / "st_hotspot_metrics.csv")
    name_map = {"persistence": "持続（先月＝予測）", "seasonal_naive": "前年同月", "poisson_glm": "ポアソンGLM", "random_forest": "ランダム森林"}
    st["label"] = st["model"].map(name_map).fillna(st["model"])
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    colors = [GOLD if m == "persistence" else NAVY for m in st["model"]]
    ax.bar(st["label"], st["rmse"], color=colors, width=0.62)
    ax.set_ylabel("ホールドアウト RMSE（セル×月）")
    style_ax(ax)
    figs["st_rmse"] = savefig(fig, "fig_st_rmse.png")

    tr = pd.read_csv(TABLES / "trap_prospective.csv")
    tmap = {
        "random": "乱数配置",
        "kde_only": "核密度のみ",
        "st_only": "時空間予測のみ",
        "rsf_only": "生息地のみ",
        "blend_default": "加重ブレンド",
        "blend_equal": "等重みブレンド",
    }
    tr["label"] = tr["method"].map(tmap).fillna(tr["method"])
    fig, ax = plt.subplots(figsize=(8.0, 3.7))
    cols = [GRAY if m == "random" else (TEAL if m == "st_only" else NAVY) for m in tr["method"]]
    ax.bar(range(len(tr)), tr["coverage_share"] * 100, color=cols, width=0.62)
    ax.set_xticks(range(len(tr)))
    ax.set_xticklabels(list(tr["label"]), rotation=18, ha="right")
    ax.set_ylabel("2025年捕獲を半径500 mで覆う割合（%）")
    style_ax(ax)
    figs["trap"] = savefig(fig, "fig_trap.png")

    fig, ax = plt.subplots(figsize=(10.2, 4.35))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 4.35)
    ax.axis("off")
    ax.text(5.1, 4.08, "予測は罠座標そのものではない。候補を採点する一つの入力である。", ha="center", fontsize=11, fontweight="bold", color=NAVY)
    steps = [
        (0.15, 2.35, "① 候補\n核密度の上位200点\n（捕獲の履歴）"),
        (2.18, 2.35, "② 実行不能を除外\n水路中心から15 m未満"),
        (4.21, 2.35, "③ 点数を付ける\n履歴0.5＋予測0.3\n＋生息地0.2"),
        (6.24, 2.35, "④ 貪欲に25点\n既選から500 m以上"),
        (8.27, 2.35, "⑤ 巡回順\n最近傍で回る"),
    ]
    for x, y, lab in steps:
        ax.add_patch(plt.Rectangle((x, y), 1.85, 1.45, facecolor=PALE, edgecolor=NAVY, lw=1.35, zorder=2))
        ax.text(x + 0.925, y + 0.72, lab, ha="center", va="center", fontsize=8.7, color=NAVY, zorder=3)
        if x < 8:
            ax.annotate("", xy=(x + 2.00, y + 0.72), xytext=(x + 1.88, y + 0.72), arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.3))
    ax.add_patch(plt.Rectangle((0.15, 0.22), 9.90, 1.85, facecolor="#E7F2F0", edgecolor=TEAL, lw=1.3))
    ax.text(
        5.1,
        1.15,
        "翌月予測の使い方：各候補の最近傍1 kmセルの予測値を0–1に正規化し、加重和に入れる。\n"
        "1 km格子の中心に檻を置くのではない。評価は「予測が高いか」ではなく、翌年の捕獲点を500 mで覆えたか。",
        ha="center",
        va="center",
        fontsize=9.2,
        color="#1a4a44",
    )
    figs["trap_logic"] = savefig(fig, "fig_trap_logic.png")

    sex = pd.read_csv(TABLES / "pop_structure_sex_ratio_by_year.csv")
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    ax.bar(sex["year"].astype(str), sex["male_share"] * 100, color=NAVY, width=0.58)
    ax.axhline(50, color=GRAY, ls="--", lw=0.9)
    ax.set_ylabel("既知性のうちオスの割合（%）")
    ax.set_xlabel("年")
    ax.set_ylim(0, 100)
    style_ax(ax)
    figs["sex"] = savefig(fig, "fig_sex.png")

    wt = pd.read_csv(TABLES / "insight_weight_by_season.csv")
    order = ["winter", "spring", "summer", "autumn"]
    jp_s = {"winter": "冬", "spring": "春", "summer": "夏", "autumn": "秋"}
    wt["ord"] = wt["season"].map({k: i for i, k in enumerate(order)})
    wt = wt.sort_values("ord")
    fig, ax = plt.subplots(figsize=(5.8, 3.5))
    ax.bar([jp_s[s] for s in wt["season"]], wt["mean"], color=TEAL, width=0.6)
    ax.set_ylabel("平均体重（kg）")
    ax.set_xlabel("季節")
    style_ax(ax)
    figs["weight"] = savefig(fig, "fig_weight.png")

    dist = pd.read_csv(TABLES / "insight_district_rank.csv").head(10)
    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    ax.barh(dist["district"][::-1], dist["captures"][::-1], color=NAVY, height=0.72)
    ax.set_xlabel("捕獲件数")
    style_ax(ax)
    figs["district"] = savefig(fig, "fig_district.png")

    return figs


def _rfonts(run, east: str, ascii_name: str | None = None) -> None:
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:eastAsia"), east)
    rFonts.set(qn("w:ascii"), ascii_name or "Times New Roman")
    rFonts.set(qn("w:hAnsi"), ascii_name or "Times New Roman")


def set_run(run, text: str, *, font: str = BODY, size: float = 10.5, bold: bool = False, italic: bool = False, color: RGBColor | None = None) -> None:
    run.text = text
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.name = "Times New Roman"
    if color is not None:
        run.font.color.rgb = color
    _rfonts(run, font)


def add_page_field(paragraph) -> None:
    run = paragraph.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)
    run.font.size = Pt(9)
    _rfonts(run, BODY)


def shade_cell(cell, hex_color: str) -> None:
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def set_cell_text(cell, text: str, *, bold: bool = False, size: float = 9.5, center: bool = False, color: RGBColor | None = None) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    set_run(run, text, font=BODY, size=size, bold=bold, color=color)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.autofit = True
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        set_cell_text(cell, h, bold=True, size=9, center=True, color=RGBColor(255, 255, 255))
        shade_cell(cell, "1F4E79")
        for p in cell.paragraphs:
            for r in p.runs:
                r.font.color.rgb = RGBColor(255, 255, 255)
                _rfonts(r, HEAD)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = table.rows[ri + 1].cells[ci]
            set_cell_text(cell, val, size=9)
            if ri % 2 == 1:
                shade_cell(cell, "F3F6F9")
    if col_widths:
        for row in table.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()


def p(doc: Document, text: str, *, size: float = 10.5, first_line: float = 0.75, space: float = 8, bold: bool = False, align: str = "justify") -> None:
    para = doc.add_paragraph()
    pf = para.paragraph_format
    pf.space_after = Pt(space)
    pf.space_before = Pt(0)
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    if first_line:
        pf.first_line_indent = Cm(first_line)
    if align == "justify":
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif align == "center":
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.first_line_indent = Cm(0)
    elif align == "left":
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.first_line_indent = Cm(0)
    run = para.add_run()
    set_run(run, text, size=size, bold=bold)


def heading(doc: Document, text: str, level: int) -> None:
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(31, 78, 121)
        run.font.size = Pt(16 if level == 1 else 13 if level == 2 else 11.5)
        _rfonts(run, HEAD)
    h.paragraph_format.space_before = Pt(16 if level == 1 else 12)
    h.paragraph_format.space_after = Pt(6)


def bullet(doc: Document, text: str) -> None:
    para = doc.add_paragraph(style="List Bullet")
    para.clear()
    para.paragraph_format.left_indent = Cm(1.0)
    para.paragraph_format.first_line_indent = Cm(0)
    para.paragraph_format.space_after = Pt(3)
    para.paragraph_format.line_spacing = 1.15
    run = para.add_run()
    set_run(run, text, size=10.5)


def numbered(doc: Document, text: str) -> None:
    para = doc.add_paragraph(style="List Number")
    para.clear()
    para.paragraph_format.left_indent = Cm(1.0)
    para.paragraph_format.space_after = Pt(4)
    run = para.add_run()
    set_run(run, text, size=10.5)


def eq(doc: Document, text: str) -> None:
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(8)
    para.paragraph_format.space_after = Pt(8)
    para.paragraph_format.first_line_indent = Cm(0)
    run = para.add_run()
    set_run(run, text, size=12)


def caption(doc: Document, text: str) -> None:
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(12)
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.first_line_indent = Cm(0)
    run = para.add_run()
    set_run(run, text, size=9, italic=True, color=RGBColor(70, 70, 70))


def add_figure(doc: Document, path: Path, cap: str, width: float = 15.4) -> None:
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.first_line_indent = Cm(0)
    para.paragraph_format.space_before = Pt(8)
    para.paragraph_format.space_after = Pt(2)
    run = para.add_run()
    run.add_picture(str(path), width=Cm(width))
    caption(doc, cap)


def build() -> Path:
    figs = make_figures()
    doc = Document()
    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)
        header = section.header
        header.is_linked_to_previous = False
        hp = header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = hp.add_run()
        set_run(r, "太田市アライグマ捕獲記録の遭遇過程モデリング", size=8, color=RGBColor(90, 90, 90), font=HEAD)
        footer = section.footer
        footer.is_linked_to_previous = False
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r0 = fp.add_run()
        set_run(r0, "— ", size=9)
        add_page_field(fp)
        r1 = fp.add_run()
        set_run(r1, " —", size=9)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.5)
    normal._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), BODY)

    for _ in range(2):
        doc.add_paragraph()
    lab = doc.add_paragraph()
    lab.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = lab.add_run()
    set_run(r, "指導教員提出用　研究報告", font=HEAD, size=12, bold=True, color=RGBColor(31, 78, 121))

    t1 = doc.add_paragraph()
    t1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t1.paragraph_format.space_before = Pt(22)
    r = t1.add_run()
    set_run(r, "太田市におけるアライグマ捕獲記録の", font=HEAD, size=20, bold=True, color=RGBColor(31, 78, 121))
    t2 = doc.add_paragraph()
    t2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t2.add_run()
    set_run(r, "遭遇過程モデリング", font=HEAD, size=22, bold=True, color=RGBColor(31, 78, 121))
    t3 = doc.add_paragraph()
    t3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t3.paragraph_format.space_before = Pt(8)
    r = t3.add_run()
    set_run(r, "努力量を分離した強度推定、生息地選択、予測的な罠配置", font=HEAD, size=12.5, color=RGBColor(70, 70, 70))

    meta = [
        ("対象種", "アライグマ（Procyon lotor）、特定外来生物"),
        ("対象地域", "群馬県太田市"),
        ("期間", "2022年4月4日〜2026年3月30日"),
        ("標本", "成功捕獲 807 件（生データ 842 件から重複除去）"),
        ("空間標本", "ジオコード成功 728 件"),
        ("文書", "方法と結果の説明（指導用。査読投稿原稿ではない）"),
        ("日付", "2026年9月21日"),
    ]
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(24)
    table = doc.add_table(rows=len(meta), cols=2)
    for i, (k, v) in enumerate(meta):
        set_cell_text(table.rows[i].cells[0], k, bold=True, size=10.5)
        set_cell_text(table.rows[i].cells[1], v, size=10.5)
        table.rows[i].cells[0].width = Cm(3.6)
        table.rows[i].cells[1].width = Cm(12.4)
        shade_cell(table.rows[i].cells[0], "E8EEF4")

    doc.add_page_break()

    heading(doc, "要旨", 1)
    p(doc, "地方自治体のアライグマ防除は箱罠による成功捕獲の台帳として残る。この記録は生態調査ではなく、職員が檻を確認したときに個体がいたという遭遇過程である。観測強度は次の積に分解できる。")
    eq(doc, "λ(s, t) ＝ 生息地適性(s) × 季節性(t) × 努力量(t)")
    add_figure(doc, figs["concept"], "図1　観測モデルの概念。捕獲件数は個体数そのものではなく、存在と発見の積である。")
    p(doc, "クリーニング後807件では、土曜日・日曜日の捕獲が0件、記録時刻のピークは10時である。時刻はアライグマの活動時刻ではなく、平日午前の檻確認時刻である。暦日ゼロを含むポアソン回帰では、月曜日を1とした発生率比が火〜金で0.47–0.66、土日は完全に0となる。曜日を調整した月効果は7月が1月の約4.1倍である。気温と件数の生相関（r＝0.20）は、月内残差では r＝0.08 まで落ち、天候より季節性・勤務カレンダーが支配的である。")
    p(doc, "台帳に測位は無い。地図と距離は、住所に市・県・国を付けてジオコードし、世界測地系の緯度経度を平面直角（メートル）へ投影して作る。成功は807件中728件（90.2%）で、失敗は市役所座標で埋めない。")
    p(doc, "生息地選択では、この728件に対し背景点を独立に置き、景観共変量を背景座標で測る。2 km空間ブロック交差検証のロジスティック回帰AUCは0.64である。ランダム分割のランダム森林AUC 0.97は空間自己相関の漏れであり、主結果にしない。標準化係数が最も大きいのは農地までの距離（負：近いほど存在しやすい）と森林エッジ密度（正）である。罠配置を2024年以前で決め2025年捕獲215件で評価すると、25地点・半径500 mのカバレッジは時空間予測のみが17.2%、乱数が16.7%、核密度のみが14.9%であり、過去の密度をなぞる規則は翌年を乱数より良く覆わない。")
    p(doc, "本稿の貢献はモデルを増やすことではなく、推定対象を三つに減らしたことである。(1) 努力量と季節性の分離、(2) 独立背景の資源選択、(3) 予測年で測る配置規則の比較。")
    p(doc, "キーワード：外来生物管理、遭遇過程、資源選択関数、時空間強度、欠測補完、特徴量工学、太田市", first_line=0, align="left", size=10)

    heading(doc, "1. はじめに", 1)
    heading(doc, "1.1 問題", 2)
    p(doc, "日本のアライグマ防除は、箱罠と自治体台帳が中心である。台帳には設置罠数、罠夜数、空振り、多くの年で檻の測位座標、点検カレンダーが無い。同じ表から「夜行性」「生息地選好」「捕獲成功予測」を同時に読むと、推定対象が混線する。本研究の立場は、観測できるのは遭遇強度だけである、ということである。")
    heading(doc, "1.2 問い", 2)
    numbered(doc, "曜日・時刻の構造は生物学か、勤務形態か。")
    numbered(doc, "農地縁・水路近傍への集中は、利用可能な景観に対する選択として再現できるか。")
    numbered(doc, "過去の核密度に罠を置く規則は、翌年の捕獲位置を無作為配置よりよく覆うか。")
    heading(doc, "1.3 本稿の構成", 2)
    p(doc, "第2節で研究デザイン、第3節で資料、第4節で前処理・欠測補完および住所から座標と地図を作る手順、第5節で特徴量工学、第6節で探索的分析、第7節でモデル、第8節で結果、第9節で考察と限界を述べる。")

    heading(doc, "2. 研究デザイン", 1)
    add_figure(doc, figs["pipeline"], "図2　分析の処理連鎖。履歴特徴は必ず1期シフトし、目的変数の関数を説明変数に入れない。")
    p(doc, "分析単位は成功捕獲1件（個体）である。目的は個体数Nでも占有ψでもなく、観測強度λである。三つの主張は入れ子である。主張1は時間方向の分解、主張2は空間方向の資源選択、主張3はλの上での意思決定規則の予測評価である。")
    add_table(
        doc,
        ["主張", "推定対象", "観測", "主モデル", "検証"],
        [
            ["1 遭遇過程", "日次強度 λ(t)", "暦日すべての件数（ゼロ含む）", "ポアソンGLM（曜日＋月）", "係数の符号・完全分離、気温残差"],
            ["2 生息地選択", "利用／利用可能", "存在点 vs 独立背景点", "ロジスティックGLM", "2 kmブロックAUC"],
            ["3 罠配置", "翌年点の被覆率", "学習年で配置、予測年で評価", "貪欲＋間隔制約", "2025年ホールドアウト"],
        ],
        [3.2, 3.4, 3.6, 3.4, 2.4],
    )
    caption(doc, "表1　三つの推定対象。混在させない。")
    p(doc, "主張しないものは次である。個体数・密度、罠あたり成功率、気温の因果効果、多目的最適化のパレート最適。性別や体長階級を分類精度で「予測」することも行わない。それらは記録そのもの、または体長の閾値だからである。")

    heading(doc, "3. 資料", 1)
    heading(doc, "3.1 一次資料", 2)
    p(doc, "太田市の捕獲台帳（Excel、複数年度）を用いる。観測は成功捕獲のみである。年によって帳票が変わる。2022年は住所のみ、2023–2024年は地区が安定、2025年は地区が無くメッシュ番号と四分割が加わる。空白列に曜日や時刻が入る年がある。ヘッダ行は先頭十余行のどこかに現れ、シート名も年で揺れる。したがって「列番号で読む」のではなく、ヘッダ文字列で列を同定し、和暦を西暦へ写し、内部の共通項目（捕獲日、時刻、住所、地区、性、体長、体重、特記）へ正規化する。")
    add_table(
        doc,
        ["項目", "内容", "年次の注意"],
        [
            ["捕獲日", "和暦または西暦", "令和n年＝2018＋n年"],
            ["時刻", "確認時刻", "活動時刻ではない"],
            ["場所", "住所文字列", "測位座標は原則無い"],
            ["地区", "行政の地区名", "2022・2025は構造的欠測"],
            ["性・体長・体重", "個体属性", "同義語と生理範囲外あり"],
            ["メッシュ", "番号と四分割", "2025年のみ"],
        ],
        [3.2, 5.5, 7.3],
    )
    caption(doc, "表2　一次資料の項目")

    heading(doc, "3.2 二次資料", 2)
    p(doc, "一次資料に測位座標は無い。地図と距離は、住所文字列から作った緯度経度に依存する（手順は第4.6–4.8節）。気象は再解析日次（気温・降水等）。天文はアジア／東京の日の出日没と月。景観はOpenStreetMapの水路中心線・森林・農地・市街。植生はSentinel-2のNDVI。標高は点抽出。距離は平面直角座標系（メートル）で測る。市役所相当（北緯36.2911、東経139.3754）は市中心までの距離の参照点であり、欠測座標の埋め草には使わない。")
    heading(doc, "3.3 標本", 2)
    p(doc, "生データ842件、重複除去後807件。体長の生理的外れ値0件、体重12件を欠測化。性別欠測28件、既知のうちオス約69%。空間解析に使うジオコード成功は728件。研究期間の暦日は1457日、うち捕獲ゼロ日は972日（66.7%）である。このゼロは欠測ではなく、点検が無い日の構造的ゼロである。")

    heading(doc, "4. 前処理と欠測補完", 1)
    p(doc, "前処理の目的は、年次帳票の不整合を共通の分析表に写し、欠測のメカニズムを区別し、後段モデルが「作られた数字」を本物の信号と誤認しないようにすることである。")

    heading(doc, "4.1 統合とスキーマ整合", 2)
    numbered(doc, "ワークブックから対象種のシートを選ぶ。")
    numbered(doc, "「捕獲日」かつ場所列を含む行をヘッダとみなす（固定行番号に依存しない）。")
    numbered(doc, "捕獲日の直後の空白列を曜日・時刻として吸収し、年次ゆらぎに耐える。")
    numbered(doc, "日本語ヘッダを共通項目名へ写し、全角空白・連続空白を正規化する。")
    numbered(doc, "出典の年度を付与して縦結合し、日付順に並べる。")

    heading(doc, "4.2 日付・時刻・カテゴリの正規化", 2)
    p(doc, "和暦を西暦へ変換する。時刻は時分表記と四桁数値の両方を分に直し、時を切り出す。性はオス／雄／♂／Mをmale、メス／雌／♀／Fをfemaleとし、それ以外は欠測にする。文字列の「nan」「不明」は欠測に戻す。住所は空白を圧縮する。ここでの時刻は後段で活動リズムの証拠としては使わない。ピークが午前9–11時に集中するためである（第6節）。")

    heading(doc, "4.3 欠測メカニズムの分類", 2)
    p(doc, "欠測を一括で平均値埋めしない。メカニズムごとに扱う。")
    add_table(
        doc,
        ["変数", "メカニズム", "扱い"],
        [
            ["地区（2022, 2025）", "構造的欠測（帳票変更）。MARに近いが年に依存", "住所の町丁字から既知年の最頻地区を学習して補完。補完フラグを残す。照合不能は町名を地区代理にする"],
            ["土日の件数ゼロ", "欠測ではない。努力量ゼロ", "暦日パネルにゼロとして残す。補完しない"],
            ["体長・体重の欠測・範囲外", "記録漏れまたは入力誤り。性・地区でMARを仮定", "生理範囲外は欠測化。性×地区の中央値、残りは全体中央値"],
            ["性の欠測", "記録漏れ", "補完せず、性比は既知分母で計算"],
            ["座標の失敗", "住所精度不足。空間解析から除外", "市中心で埋めない（生息地推定を歪める）"],
            ["気象・NDVIの欠測", "外部取得のカバレッジ。MAR", "気象項は観測日のみ。点NDVIよりバッファ平均を優先"],
        ],
        [3.4, 5.4, 7.2],
    )
    caption(doc, "表3　欠測メカニズムと補完方針。ゼロと欠測を混同しない。")

    heading(doc, "4.4 地区補完の手順", 2)
    p(doc, "地区は空間集計と履歴特徴の鍵である。無作為欠測ではないので、単純な最頻値埋めは年次バイアスを残す。手順は次である。")
    numbered(doc, "住所先頭から町丁字トークンを取る。")
    numbered(doc, "地区が既知の行（主に2023–2024）で、町丁字ごとの最頻地区を辞書にする。同一町が複数地区にまたがる場合は最頻を採る。")
    numbered(doc, "欠測行を辞書で埋める。辞書に無い町は町名そのものを地区代理とする。")
    numbered(doc, "補完された行にフラグを立て、感度分析で落とせるようにする。")
    numbered(doc, "2025年のメッシュ番号と四分割は別の空間キーとして残し、地区と混用して「精度が上がった」としない。")
    p(doc, "この補完は、地区別の記述と履歴ラグには使う。資源選択の主モデルでは地区ダミーを入れない。地区は努力量（どの地区に檻を置くか）と景観が交絡するためである。")

    heading(doc, "4.5 外れ値・重複・生体の範囲", 2)
    p(doc, "体長は20–120 cm、体重は0.5–25 kgの外を記録エラーとして欠測化する（体重12件、体長0件）。重複キーは日付・時刻・住所・性・体長・体重である。842件から35件を除き807件となる。ボディコンディション残差については、中央値からの絶対偏差の3.5倍を超える18件（2.2%）を外れフラグとするが、主分析からは機械的に落とさない。隔離林型の異常検知は約5%を印すが、座標のクラスタ印はジオコードの町丁目重心化を拾いやすく、品質指標としては過大である。")

    heading(doc, "4.6 座標の作成（住所から緯度経度へ）", 2)
    p(doc, "太田市の台帳は「どこで捕れたか」を住所（および一部の年は地区・メッシュ）で持つ。GPSの緯度経度は原則として無い。地図、水路までの距離、生息地選択、推奨罠の位置は、すべてこの住所から作った座標の上に乗る。したがって空間分析の第一歩は、測位の補完ではなく、住所の地理符号化（ジオコーディング）である。")
    add_figure(doc, figs["geocode_flow"], "図3　住所から座標を作る流れ。失敗は市中心で埋めず、空間解析から外す。")

    heading(doc, "4.6.1 なぜ座標が必要か", 3)
    p(doc, "住所のままでは、点と水路の距離も、核密度も、1 km格子も計算できない。必要なのは二つの座標系である。世界測地系（緯度・経度）は地図表示と衛星・気象の問い合わせに使う。平面直角座標系（メートル）は距離・面積・バッファ・格子に使う。後者へ投影しないと、「0.01度の差」が場所によって違う長さになり、農地までの距離が歪む。")

    heading(doc, "4.6.2 検索文の組立", 3)
    p(doc, "ジオコーダは文字列を点に写す装置であり、入力が曖昧なら他都市の同名番地に落ちる。そこで記録の住所を裸のまま送らない。市区町村と県と国を必ず付ける。地区名が住所に含まれていなければ、検索文の二番目の候補として挟む。同一の住所は一度だけ問い合わせ、結果を再利用する。")
    add_figure(doc, figs["geocode_query"], "図4　検索文の組立。番地だけの問い合わせは禁止する。")
    numbered(doc, "住所から太田市・群馬県の重複を除き、残りの番地・町丁を核にする。")
    numbered(doc, "第一候補は「住所，太田市，群馬県，Japan」。")
    numbered(doc, "地区が住所に無いとき、第二候補は「住所，地区，太田市，群馬県，Japan」。")
    numbered(doc, "日本語で問い合わせ、日本に限定する。")
    numbered(doc, "ヒットしなければ次の候補、それでも無ければ失敗（座標は空）。")

    heading(doc, "4.6.3 二つのジオコーダ", 3)
    p(doc, "主装置は住宅地図系のジオコーダである。言語を日本語、地域を日本に固定する。結果が無いときだけ、公開の地名辞書（OpenStreetMap系）へ送る。公開側は町丁目や大字の重心にスナップしやすく、屋上精度より粗い。順序を逆にすると、細かい番地が最初から町の中心へ潰れる。問い合わせ間隔を空け、同じ住所は繰り返さない。")
    add_table(
        doc,
        ["段階", "役割", "返り値"],
        [
            ["主ジオコーダ", "番地レベルの照合を優先", "緯度・経度、精度クラス（屋上／道路補間／幾何重心／概略）"],
            ["補助ジオコーダ", "主が空のときだけ", "緯度・経度。町重心になりやすい"],
            ["失敗", "両方空", "座標なし。空間モデルから除外"],
        ],
        [3.2, 5.0, 7.8],
    )
    caption(doc, "表4　地理符号化の段階。精度クラスは点の信頼度であり、個体の真の位置ではない。")

    heading(doc, "4.6.4 精度クラスと重心化", 3)
    p(doc, "屋上（建物）は最も細かい。道路補間は番地を道路上に置く。幾何重心と概略は、町・字・地区の代表点である。補助ジオコーダや粗い住所では、複数の捕獲が同じ座標に重なる。これを重心化と呼ぶ。点の植生指数や「水路まで3 m」は、このとき個体の位置ではなく町の代表点の位置である。緩和は次である。")
    numbered(doc, "点の値より、半径100／250／500／1000 mの円バッファで景観を測る。")
    numbered(doc, "同一座標の重複は地図では重なって見えるが、件数としては別個体のまま数える。")
    numbered(doc, "失敗座標を市役所で埋めない。埋めれば全市の「平均的な市街」に偽の点が集まり、生息地係数が歪む。")
    numbered(doc, "2025年のメッシュ番号は別の空間キーとして残す。メッシュを緯度経度に勝手に変換して精度が上がったことにはしない。")

    heading(doc, "4.6.5 投影と参照点", 3)
    p(doc, "成功した緯度経度を平面直角座標系へ投影し、東西・南北のメートル座標を得る。水路・森林・農地までの距離、円バッファ、1 km格子、罠の間隔500 mはすべてこのメートル座標で測る。市役所点は「市中心までの距離」という一つの説明変数を作るためだけに使う。地図の中心は、成功点の平均緯度経度である。")

    heading(doc, "4.6.6 標本", 3)
    p(doc, "クリーニング後807件のうち、座標が付いたのは728件（90.2%）である。残りの79件は住所が空、判読不能、または両方のジオコーダが空を返した。空間モデル、地図、景観距離は728件だけを使う。時間方向の遭遇強度（曜日・月）は住所が無くても使えるので、807件と暦日ゼロを対象にする。")
    if "capture_map" in figs:
        add_figure(doc, figs["capture_map"], "図5　ジオコードした捕獲点。色は最寄り水路までの距離。星は市役所（参照点であり、欠測の埋め草ではない）。")
    if "geocode_collapse" in figs:
        add_figure(doc, figs["geocode_collapse"], "図6　同一座標への重なり（左）と点密度（右）。町丁目重心化があると左の分布が右へ伸びる。")

    heading(doc, "4.7 地図の作り方", 2)
    p(doc, "地図は座標表を絵にしたものであり、新しい位置情報を発明しない。手順は次である。")
    numbered(doc, "緯度経度が空の行を落とす。")
    numbered(doc, "残った点の平均を地図の中心とし、背景（道路・地名）を敷く。")
    numbered(doc, "点の核密度をヒートマップにする（捕獲の平滑強度）。")
    numbered(doc, "水路200 m以内、森林500 m以内、農地200 m以内の点を、距離の逆数で重み付けしたヒートマップにする。")
    numbered(doc, "植生指数とヒューリスティック適性がある点は、値を重みにしたヒートマップを別レイヤにする。")
    numbered(doc, "OpenStreetMapの水路・森林・農地を線・面として重ね、距離計算に使った幾何と地図を一致させる。")
    numbered(doc, "捕獲点を円で打ち、水路距離で色を分ける。点が多いときはクラスタ表示にする。")
    numbered(doc, "地区ごとの平均座標に件数ラベルを置く（地区の行政界そのものではない）。")
    numbered(doc, "推奨罠はメートル座標で選んだあと、緯度経度へ戻して印にする。")
    numbered(doc, "翌月の格子予測はセル中心を緯度経度へ戻し、予測値で円の大きさを変える。")
    add_figure(doc, figs["map_layers"], "図7　地図レイヤの重ね順。下の背景から、上の意思決定へ。")
    if "map_traps" in figs:
        add_figure(doc, figs["map_traps"], "図8　ジオコード点、年次重心の移動、推奨罠25地点。罠の座標は密度格子のメートル座標を緯度経度へ戻したものである。")
    p(doc, "インタラクティブな地図は、現場がレイヤのオン／オフで「水路の近く」「農地縁」「推奨罠」を切り替えるための面である。論文の主張は、この地図の見た目ではなく、第7–8節の係数とホールドアウトである。重心化した点は地図上で重なるため、見た目の「ホットスポット」は町の代表点の集まりであり得る。")

    heading(doc, "4.8 天文時刻の扱い", 2)
    p(doc, "日の出日没は、ジオコードした各点の緯度経度とアジア／東京の時刻で計算する。記録時刻との差を区間（−12, 12］時間に折り返す。タイムゾーンを付けないと、午前10時の確認が「日没後約1時間」に見え、夜行性74%という偽の結論になる。座標が無い行は天文を計算しない。修正後も、ピークが17時以降に移らない限り夜行性は主張しない。")

    heading(doc, "5. 特徴量工学", 1)
    p(doc, "特徴量は「手元にある列を全部入れる」のではなく、主張ごとに役割を決める。時間特徴は主張1、景観は主張2、平滑強度と選択確率は主張3の入力である。履歴は未来参照を禁止する。")

    heading(doc, "5.1 時間・カレンダー", 2)
    p(doc, "年・月・四半期・週・曜日、週末フラグ、日本の祝日、春夏秋冬、朝（5–11時）昼夕夜のビン、研究開始からの日数、全市の7／30／90日ローリング件数を作る。ローリングは当日を含み得る記述用と、1日シフトした予測用を分ける。月の正弦・余弦は格子モデルの季節性に使う。繁殖月・収穫月・食料豊富期（6–11月）は生態カレンダーの事前知識であり、データから学習した季節性の代わりにはしない。")

    heading(doc, "5.2 生体とコンディション", 2)
    p(doc, "ボディコンディションは体重／体長、体重／体長²、および性ごとの対数体長に対する対数体重の線形残差である。")
    eq(doc, "ε_i ＝ log W_i − (a_sex ＋ b_sex log L_i)")
    p(doc, "残差εは「同じ体長の同性より重いか」を表す。年齢階級は体長閾値（幼獣≤45 cm、亜成獣≤55 cm）の代理変数であり、分類の目的変数にしてはならない。体長から復元できるからである。四分位の体長・体重クラスも同様に、元の連続量の関数である。")

    heading(doc, "5.3 地区履歴（リーケージ防止）", 2)
    p(doc, "地区別に日次件数のカレンダーを作り、欠測日は0で埋める。前日までの7／30／365日和、前年同月付近、移動平均と移動標準偏差、30日成長率、連続捕獲日数を計算する。すべて1日シフトする。当日の件数や「その日の全市件数」を高強度日の説明変数に入れない。これを怠ると、分類器は天気ではなく当日の集計そのものを当てる。")

    heading(doc, "5.4 景観", 2)
    p(doc, "景観量は、第4.6節で作ったメートル座標の上で測る。点距離は水路中心線・森林ポリゴン・農地ポリゴンへの最近傍距離である（上限10 km）。中心線距離であり堤防までの距離ではない。半径100／250／500／1000 mで面積率、パッチ数、エッジ密度、連結性、Shannon多様度を取る。ジオコードが町丁目重心に潰れているときは、点の値よりバッファを優先する。資源選択の主モデルでは500 m圏を代表スケールとし、ヒューリスティックな適性スコア（NDVIと近接の加重和、0–1）は説明変数から外す。構成要素との共線性で符号が逆転するためである。分散膨脹係数は森林エッジ密度で約8.7、500 m森林率で約5.9と高めであり、解釈は「森林かエッジか」を同時に強くは言わない。")

    heading(doc, "5.5 気象の季節除去", 2)
    p(doc, "日次気温・降水を月平均から引いた偏差（アノマリー）を作る。生の気温は季節の代理になりやすい。降水7日和で乾燥／湿潤フラグを付ける。天候効果は、曜日と月を入れたあとの残差として読む。")

    heading(doc, "5.6 リーク監査", 2)
    p(doc, "体重を予測するとき、対数体重、BCI、性×体重、体重クラスを落とす。体長を予測するとき、年齢階級と対数体長を落とす。高強度日を予測するとき、その日の件数そのものを落とす。監査後の体重回帰が最良でも決定係数0.29であることは、生体サイズが景観・天候から十分には決まらないこと、およびリークを除いた正直な上限を示す。")

    heading(doc, "6. 探索的分析", 1)
    p(doc, "年次件数は96（2022）、206、228、243（2025）、部分年34（2026年1–3月）である。月次の線形傾きは＋0.17件／月（p＝0.10）で、強い増加とは言い切れない。直近90日の日次率は直前90日より35.8%低い。ピーク月は7月（年平均31.3件）、谷は1–2月（7.8件）である。")
    add_figure(doc, figs["annual"], "図9　年次捕獲件数。2026年は3月までの部分年。")
    add_figure(doc, figs["monthly"], "図10　月次時系列。夏と10月に山、冬に谷。")
    add_figure(doc, figs["season"], "図11　月別の年平均件数（誤差棒は年次標準偏差）。")
    p(doc, "曜日は月255、火168、水129、木118、金137、土0、日0である。暦日ゼロを含む日次平均は月1.22件から木0.57件へ単調に落ち、土日は0である。記録時刻は9時232件、10時277件、11時137件で、9–11時が全体の約80%を占める。夜（21時–5時）は0件である。これは夜行性の反証ではなく、確認業務が昼間であることである。")
    add_figure(doc, figs["weekday"], "図12　曜日別の1日平均件数（ゼロ日を含む）。土日は構造的ゼロ。")
    add_figure(doc, figs["hour"], "図13　記録時刻の分布。色の濃い棒は9–11時。勤務時間帯である。")
    p(doc, "空間では上位3地区（沢野66、尾島63、生品50）が全体の22%を占める。ハーフィンダール指数は0.035で、単一地区への極端な集中ではない。捕獲点の中央距離は農地96 m（100 m以内47%）、水路147 m（200 m以内54%）、森林992 m（500 m以内27%）である。NDVIの取得率は83%、中央値0.17である。")
    add_figure(doc, figs["district"], "図14　捕獲件数上位10地区。")
    add_figure(doc, figs["landscape"], "図15　捕獲点の水路距離・農地距離の構成。農地縁と用水路が現場の主舞台である。")

    heading(doc, "7. モデリング", 1)
    heading(doc, "7.1 主張1　遭遇強度（努力量×季節性）", 2)
    p(doc, "対象は研究期間のすべての暦日である。応答 n_t は日次捕獲件数。主モデルAは")
    eq(doc, "n_t 〜 Poisson( exp( α ＋ β_{曜日(t)} ＋ γ_{月(t)} ) )")
    p(doc, "である。リンクは対数、平均と分散は等しいと仮定する。土日は観測がすべて0のため、係数は完全分離に近づき、標準誤差が極端に大きい。これは失敗ではなく、点検が無いという事実の数値化である。報告では発生率比（月曜日＝1、1月＝1）を使い、土日は0と書く。")
    p(doc, "モデルBは気温を加えるが、気象が付いた日は453日で、かつゼロ日が落ちる。したがってBは「捕獲があった日の天候」であり、Aより努力量の推定が弱い。気温係数は0.013／℃（p＝0.19）で有意でない。")
    p(doc, "高強度日の二値分類（全市件数の上側四分位、閾値2件）は、罠成功率の代理ではない。ロジスティックAUC 0.58、木モデルでも0.62程度である。主結果はモデルAの曜日・月係数である。")

    heading(doc, "7.2 主張2　資源選択（利用対利用可能）", 2)
    p(doc, "存在は第4.6節で座標が付いた728点である。背景は存在点の外接矩形（5%パッド）上の一様乱数600点である。共変量は背景のメートル座標で独立に抽出する。存在点の値を最近傍コピーしない。説明変数は水路・森林・農地距離、標高、市中心距離、500 m圏の組成・多様度・森林エッジと連結である。ヒューリスティック適性、点NDVI、地区は入れない。")
    p(doc, "主モデルは標準化ロジスティック回帰である。補助にランダム森林を置き、非線形と交互作用を点検する。検証は2 km格子識別子によるグループ交差検証のAUCである。同じ点が訓練と試験に入りやすいランダム分割は楽観的として併記するだけである。空間ブロック後もAUCが0.5を十分に超え、係数の符号が生態仮説と一致すれば、選択があると言える。")

    heading(doc, "7.3 時空間格子", 2)
    p(doc, "セル辺1 km。パネルは捕獲範囲の全セル×全月で、構造的ゼロを含む（訓練10080、試験224）。特徴は前月件数、過去3ヶ月平均、月の正弦・余弦、当月件数である。ポアソンGLMとランダム森林を、持続（当月＝予測）および前年同月ナイーブと比較する。モデルが持続に勝てなければ「予測性能」と書かない。Getis-Ord Gi*の有意ホットスポットは本標本で0%であり、核密度は平滑化強度であってホットスポット検定の再発見ではない。全市の加法モデルによる1ヶ月先予測は過大な絶対誤差を出し、現場指標にしない。")

    heading(doc, "7.4 主張3　予測から罠位置を決める理由と手順", 2)
    p(doc, "翌月予測の格子は、罠の座標そのものではない。格子は「来月どこで遭遇が多そうか」という粗い強度面である。セル辺は1 kmで、ゼロのセルも含み、持続モデルの方が当てはまりが良い。その中心に檻を置くと、(i) 川の中や市街の内部に落ちる、(ii) 檻同士が1 km格子のまま並ぶ、(iii) 先月捕れたセルをなぞるだけになる。したがって予測は配置の答えではなく、候補点を採点する一つの材料である。")
    p(doc, "履歴の核密度は「これまでどこで捕れたか」、資源選択は「景観として使いやすいか」、予測は「直近の時間構造を足すか」である。三つを混ぜる理由は、どれか一つだと欠けるからである。密度だけだと去年の檻の跡を固定する。予測だけだと1 kmの粗い面と先月のコピーに引っ張られる。生息地だけだと、実際には点検していない適地に点を散らす。")
    add_figure(doc, figs["trap_logic"], "図16　罠推奨の決定手順。予測格子の点をそのまま推奨位置にはしない。")
    p(doc, "手順は次である。")
    numbered(doc, "捕獲点の核密度（バンド幅500 m）を、範囲を覆う細かい格子で計算する。密度の高い上位200点を候補とする。ここが罠の座標の母集団である。")
    numbered(doc, "水路の中心線から15 m未満の候補を除く。川の中に檻を置かないためである。")
    numbered(doc, "各候補について、最も近い1 km予測セルの翌月予測値と、最も近い捕獲点の生息地確率を取る。それぞれ最大値で割って0–1にする。")
    numbered(doc, "合成点＝0.5×履歴密度＋0.3×翌月予測＋0.2×生息地確率。")
    numbered(doc, "点の高い順に見る。すでに選んだ檻から500 m以上離れていれば採る。25点に足りなければ間隔を緩めて埋める。")
    numbered(doc, "選んだ25点を最近傍法で巡回順にする。これは点検の便宜であり、生態モデルではない。")
    eq(doc, "blend ＝ 0.5・KDE ＋ 0.3・翌月予測 ＋ 0.2・生息地")
    p(doc, "評価も予測の高さでは行わない。2024年以前の点だけで上の規則を走らせ、2025年の捕獲215件が半径500 mに入る割合を、乱数・密度のみ・予測のみ・生息地のみ・加重・等重みと比較する。地図上の推奨印は、この規則の出力である。")

    heading(doc, "7.5 記述として残す補助分析", 2)
    p(doc, "性比の年次、季節体重、体長–体重相関、Benjamini–HochbergのFDR、体重のMoran's I、コンディション残差のMoran's I、隔離林型の異常印である。体重回帰（リッジ、ランダム森林、勾配ブースティング）はリーク監査の健全性確認であり、運用予測器ではない。")

    heading(doc, "8. 結果", 1)
    heading(doc, "8.1 努力量と季節性", 2)
    p(doc, "モデルA（n＝1457日、AIC＝2433）で、火曜日の対数発生率は月曜日より −0.41（p＜10⁻⁴）、水曜日 −0.68、木曜日 −0.76、金曜日 −0.61である。発生率比はおおよそ 0.66、0.51、0.47、0.54 である。土日は観測0のため発生率比0である。月効果は7月が最大（対数係数 1.41、発生率比約4.1）、次いで6月（3.3）、10月（3.0）、5月（2.6）である。2月と12月は1月と区別できない。")
    add_figure(doc, figs["effort_irr"], "図17　曜日の発生率比（月曜日＝1）。土日は完全ゼロ。95%信頼区間。")
    add_figure(doc, figs["month_irr"], "図18　月の発生率比（1月＝1、曜日調整後）。7月が最大。")
    p(doc, "捕獲日に限った気温階級では、≦5℃で1.31件／日、＞25℃で1.86件／日である。しかし月内残差相関は0.08、モデルBの気温は非有意である。濡れた日1.93対乾いた日1.65も、降水との相関は0.03に過ぎない。天候は二次的である。")
    add_figure(doc, figs["temp"], "図19　気温階級と捕獲日の平均件数。季節と交絡しており、因果効果ではない。")

    heading(doc, "8.2 生息地選択", 2)
    p(doc, "ブロックAUCはロジスティック0.64、ランダム森林0.68である。同じデータでもランダム分割は0.68と0.97に跳ねる。0.97を「高精度な生息地モデル」とは呼ばない。空間的に近い点が特徴もラベルも似ているだけである。")
    add_figure(doc, figs["rsf_auc"], "図20　資源選択のAUC。主結果は左端の空間ブロックGLM（0.64）。右端の0.97は楽観的。")
    p(doc, "標準化係数で絶対値が大きいのは、農地距離 −1.35（近いほど存在）、森林エッジ密度 ＋0.91、500 m森林率 −0.50、水路距離 −0.28、森林連結 ＋0.35、標高 ＋0.22 である。農地率そのものは負で、距離の負と合わせると「広い畑の内部」より「縁」が整合する。森林率の負とエッジの正も、奥山林より縁の利用と読む。")
    add_figure(doc, figs["rsf_coef"], "図21　資源選択GLMの標準化係数。負は距離が大きいほど存在しにくい（近いほど存在）。")

    heading(doc, "8.3 格子予測は持続に負ける", 2)
    p(doc, "試験RMSEは持続0.40、ランダム森林0.47、ポアソン0.49、前年同月0.51である。決定係数も持続0.38に対しポアソン0.06である。1 km・月という粗さでは、先月の件数をコピーする方が、季節項を足すより良い。これは否定的結果として残す。")
    add_figure(doc, figs["st_rmse"], "図22　セル×月の予測RMSE。金色の持続モデルが最小誤差。")

    heading(doc, "8.4 予測年の罠被覆", 2)
    p(doc, "25地点・半径500 mで、2025年捕獲215件のうち覆えた割合は、時空間予測のみ17.2%、乱数16.7%、加重ブレンド15.3%、核密度のみ14.9%、資源選択のみ14.4%である。予測を材料にしても、翌年を乱数より大きくは覆わない。これは予測格子が粗いことと、密度が努力量の痕跡であることと整合する。地図の推奨印は「来月必ず捕れる点」ではなく、第7.4節の規則が出した25候補である。学習期内では25地点が歴史点の約15%、60地点で約35%を覆うが、これは配置性能ではない。")
    add_figure(doc, figs["trap"], "図23　2025年ホールドアウトの被覆率。灰色は乱数。時空間予測のみがわずかに上回る。")

    heading(doc, "8.5 個体群の記述", 2)
    p(doc, "既知性のオス比は2022年0.60から2024年0.72へ上がり、2025年0.68である。箱罠の行動圏・誘引バイアスとして読む。幼獣比は2022年1%から2023年7%へ上がり、以降6%前後である。平均体重は夏4.43 kg、冬6.88 kg。季節の分散分析はFDR 5%で有意、性差の体重は非有意（t検定 p＝0.24）。体長と体重のPearson相関は0.73である。体重のMoran's Iは0.11（p＝0.001, n＝728）、コンディション残差は0.09（p＝0.001, n＝714）で、弱い正の空間自己相関がある。")
    add_figure(doc, figs["sex"], "図24　年次オス比（既知性）。50%の破線は均等。")
    add_figure(doc, figs["weight"], "図25　季節別平均体重。夏に軽く冬に重い。")
    add_table(
        doc,
        ["検定", "統計量", "p", "FDR 5%"],
        [
            ["体重の性差（t）", "−1.18", "0.24", "棄却せず"],
            ["体重の季節（ANOVA）", "41.6", "5×10⁻²⁵", "棄却"],
            ["性と季節（χ²）", "23.0", "4×10⁻⁵", "棄却"],
            ["体長–体重（Pearson）", "0.73", "10⁻¹³⁷", "棄却"],
        ],
        [5.5, 3.2, 3.5, 3.8],
    )
    caption(doc, "表5　多重比較をFDR制御した仮説検定。")
    add_table(
        doc,
        ["課題", "主指標", "数値", "読み"],
        [
            ["遭遇強度", "月発生率比（7月／1月）", "約 4.1", "曜日調整後の季節性"],
            ["遭遇強度", "土日発生率比", "0", "勤務カレンダー"],
            ["資源選択", "ブロックAUC（GLM）", "0.64", "主結果。弱い〜中程度の識別"],
            ["資源選択", "ランダム森林・ランダム分割", "0.97", "報告しない"],
            ["格子予測", "RMSE 持続 vs ポアソン", "0.40 vs 0.49", "持続が勝つ"],
            ["罠配置", "2025被覆 時空間 vs 乱数", "17.2% vs 16.7%", "核密度は乱数以下"],
            ["体重回帰", "最良 R²（リーク除去後）", "0.29", "運用予測器にしない"],
            ["高強度日", "AUC", "0.58–0.62", "罠成功ではない"],
        ],
        [3.2, 4.6, 3.6, 4.6],
    )
    caption(doc, "表6　主結果の一覧。良い数字と悪い数字を同じ表に置く。")

    heading(doc, "9. 考察", 1)
    heading(doc, "9.1 何が分かったか", 2)
    p(doc, "第一に、太田市の台帳は平日運用の遭遇ログである。土日ゼロと10時ピークを夜行性や週末の低活動と読むと、点検日を増やす判断と、夜間捕獲を増やす判断を取り違える。第二に、農地縁と水路近傍への集中は、独立背景の選択モデルでも再現する。AUC 0.64は「地図が個体を当てる」水準ではなく、「利用可能な景観の中で縁に寄る」水準である。第三に、過去の捕獲密度に罠を置くことは、翌年の点を乱数より良く覆わない。分布が年で動くか、ジオコードと1 km格子が粗すぎるか、あるいは密度そのものが努力量の痕跡だからである。")
    heading(doc, "9.2 データサイエンス上の含意", 2)
    p(doc, "精度の高い分類器を足すほど論文が強くなる、という直感はここでは逆である。性別分類の完全予測、ランダム分割AUC 0.97、学習期内被覆35%は、いずれもリークか分布の再利用である。強くしたのは、(i) ゼロと欠測の区別、(ii) 構造的欠測への辞書補完とフラグ、(iii) 座標を市区町村平均で埋めないこと、(iv) 履歴のシフト、(v) 目的変数の関数を説明変数から除くこと、(vi) 空間ブロックと予測年ホールドアウト、(vii) ナイーブ基準の併記、である。")
    heading(doc, "9.3 限界", 2)
    numbered(doc, "罠夜数が無い。点検日が1年分でも得られれば、主張1は真の捕獲成功モデルに上がる。")
    numbered(doc, "OpenStreetMapの欠落。農業用水路や社寺林の未記入は距離を過大にする。")
    numbered(doc, "住所の重心化。バッファは緩和であり、個体の座標ではない。")
    numbered(doc, "背景の一様性。真の利用可能域は道路と私有地で制限される。")
    numbered(doc, "1 km格子と単一市。他自治体への転移は未検証である。")
    numbered(doc, "ポアソンの等分散。過分散があれば負の二項が次の候補である。土日の完全分離はゼロ過剰の形でも書ける。")
    p(doc, "現場へ依頼したい最小セットは、設置檻の座標またはメッシュ、設置・撤去・点検日（罠夜数）、空振りの有無、確認時刻と捕獲判定時刻の区別である。")

    heading(doc, "10. 結論", 1)
    p(doc, "太田市のアライグマ台帳は生態調査データではなく、平日午前に檻を確認した遭遇ログである。分析を強くするにはモデルを増やすのではなく、推定対象を三つに減らす。第一に、暦日ゼロを残した強度で努力量と季節性を分ける。第二に、背景景観を独立に測った回帰で農地縁・水路への選択を測る。第三に、翌年の捕獲位置で配置規則を試す。結果は、勤務カレンダーが曜日を支配すること、縁の景観が空間を部分的に説明すること、過去密度への配置が翌年を乱数以上には覆わないこと、である。ご指導いただきたい点は、(i) 遭遇過程としての定式化、(ii) 空間ブロックGLMを生息地の主結果とすること、(iii) 予測的被覆を第三の結果として残すこと、の三点である。")

    out = Path(OUT)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        doc.save(out)
    except PermissionError:
        out = out.with_name("太田市アライグマ遭遇強度_指導教員提出用_改訂.docx")
        doc.save(out)
    return out


if __name__ == "__main__":
    path = build()
    print("wrote", path.exists(), path.stat().st_size)
