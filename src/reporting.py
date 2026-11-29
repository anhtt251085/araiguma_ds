"""Automatic Markdown/HTML research report generation."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from jinja2 import Template


REPORT_TMPL = """
# {{ title }}

**Generated:** {{ generated }}
**Config hash:** `{{ config_hash }}`
**Dataset fingerprint:** `{{ data_hash }}`
**N records:** {{ n_records }} ({{ year_min }}–{{ year_max }})

## 1. Data cleaning summary

{{ cleaning_md }}

## 2. District summary (preview)

{{ district_md }}

## 3. Hypothesis tests (FDR-controlled)

{{ tests_md }}

## 4. Model comparison — regression

{{ reg_md }}

## 5. Model comparison — classification

{{ clf_md }}

## 6. Spatial statistics

- Moran’s I: {{ moran }}
- Hotspot captures (Gi* > 1.96): {{ n_hotspots }}

## 7. Forecast preview

{{ forecast_md }}

## 8. Ecological enrichment schema (current run)

| Layer | Column(s) | Coverage / summary |
|------|-----------|--------------------|
| Waterways (OSM) | `dist_water_m`, `nearest_waterway_*` | median {{ water_median }} m; ≤200 m: {{ water_within_200 }} |
| Forest (OSM) | `dist_forest_m`, `nearest_forest_type` | median {{ forest_median }} m; ≤500 m: {{ forest_within_500 }} |
| Farmland (OSM) | `dist_farm_m`, `nearest_farm_type` | median {{ farm_median }} m; ≤100 m: {{ farm_within_100 }} |
| NDVI (Sentinel-2) | `ndvi` | coverage {{ ndvi_coverage }}; median {{ ndvi_median }} |
| Habitat score | `habitat_suitability` | median {{ habitat_median }}; mean {{ habitat_mean }}; p90 {{ habitat_p90 }} |

**Habitat formula (heuristic):**  
`0.5 + 0.2·NDVI + 0.15·forest_prox + 0.10·water_prox + 0.05·farm_prox + 0.05·breeding_season` (clipped to [0,1]).

## 9. Pipeline capabilities

- **Source:** Ota City Excel (`太田市` / sheet `アライグマ`, FY 2022–2025).
- **Geocoding:** Google Maps primary, OSM Nominatim backup; queries biased to `太田市, 群馬県`.
- **Map:** `outputs/maps/capture_heatmap.html` — capture / near-water / near-forest / NDVI / habitat heatmaps + OSM overlays.
- **Insights brief:** `outputs/reports/insights_brief.md` (trends, timing, weather, ecology, outlook).
- **Toggles:** `waterways.enabled`, `forest.enabled`, `farmland.enabled`, `ndvi.enabled` in `config.yaml`.

## 10. Research target coverage

See `outputs/tables/target_coverage_matrix.csv` and `outputs/reports/manuscript_methods.md` for the full 15-target matrix (hotspot forecast, habitat RSF, intensity-risk proxy, XAI, GIS layers, DSS).

## 11. Conclusions (template for authors)

1. Capture activity shows measurable seasonal structure; validate against local breeding phenology.
2. Landscape context is farmland- and water-proximate (see §8); prioritize irrigation / field-edge corridors.
3. Fitted habitat RSF complements the heuristic habitat score — prefer RSF probabilities for siting when AUC is adequate.
4. Body-condition residuals differ by sex/season where FDR-significant — interpret with measurement error in mind.
5. Temporal holdout / Prophet backtest metrics are the primary generalization estimate; random CV is secondary.
6. Intensity-risk classifiers predict high-capture days, **not** trap success (no trap-nights in source data).
7. Use Decision Support dashboard + forecast hotspot layer + optimized traps for operational planning.

---
*Reproducible pipeline `raccoon_ds` v{{ version }}*
"""


def _md_table(df: pd.DataFrame, max_rows: int = 20) -> str:
    if df is None or len(df) == 0:
        return "_none_"
    try:
        return df.head(max_rows).to_markdown(index=False)
    except Exception:  # noqa: BLE001
        return df.head(max_rows).to_string(index=False)


def _fmt_median(series: pd.Series) -> str:
    s = pd.to_numeric(series, errors="coerce")
    if not s.notna().any():
        return "n/a"
    return f"{s.median():.0f}"


def _fmt_share(series: pd.Series, thr: float) -> str:
    s = pd.to_numeric(series, errors="coerce")
    if not s.notna().any():
        return "n/a"
    return f"{100 * (s <= thr).mean():.0f}%"


def generate_report(
    cfg: dict[str, Any],
    cleaning: dict[str, Any],
    district: pd.DataFrame,
    tests: pd.DataFrame,
    reg: pd.DataFrame,
    clf: pd.DataFrame,
    moran: dict[str, Any],
    forecast: pd.DataFrame,
    n_hotspots: int,
    data_hash: str,
    config_hash: str,
    df: pd.DataFrame,
) -> Path:
    cleaning_json = pd.Series(cleaning).to_json(force_ascii=False, indent=2)

    water_median = forest_median = farm_median = "n/a"
    water_within_200 = forest_within_500 = farm_within_100 = "n/a"
    ndvi_coverage = ndvi_median = "n/a"
    habitat_median = habitat_mean = habitat_p90 = "n/a"

    if "dist_water_m" in df.columns:
        water_median = _fmt_median(df["dist_water_m"])
        water_within_200 = _fmt_share(df["dist_water_m"], 200)
    if "dist_forest_m" in df.columns:
        forest_median = _fmt_median(df["dist_forest_m"])
        forest_within_500 = _fmt_share(df["dist_forest_m"], 500)
    if "dist_farm_m" in df.columns:
        farm_median = _fmt_median(df["dist_farm_m"])
        farm_within_100 = _fmt_share(df["dist_farm_m"], 100)
    if "ndvi" in df.columns:
        n = pd.to_numeric(df["ndvi"], errors="coerce")
        ndvi_coverage = f"{100 * n.notna().mean():.0f}%"
        ndvi_median = f"{n.median():.2f}" if n.notna().any() else "n/a"
    if "habitat_suitability" in df.columns:
        h = pd.to_numeric(df["habitat_suitability"], errors="coerce")
        if h.notna().any():
            habitat_median = f"{h.median():.2f}"
            habitat_mean = f"{h.mean():.2f}"
            habitat_p90 = f"{h.quantile(0.9):.2f}"

    md = Template(REPORT_TMPL).render(
        title=cfg["reporting"]["title"],
        generated=datetime.now().isoformat(timespec="seconds"),
        config_hash=config_hash,
        data_hash=data_hash,
        n_records=len(df),
        year_min=int(df["year"].min()) if "year" in df.columns else "NA",
        year_max=int(df["year"].max()) if "year" in df.columns else "NA",
        cleaning_md="```json\n" + cleaning_json + "\n```",
        district_md=_md_table(district, 15),
        tests_md=_md_table(tests),
        reg_md=_md_table(reg),
        clf_md=_md_table(clf),
        moran=moran,
        n_hotspots=n_hotspots,
        forecast_md=_md_table(forecast.tail(8) if forecast is not None else pd.DataFrame()),
        water_median=water_median,
        water_within_200=water_within_200,
        forest_median=forest_median,
        forest_within_500=forest_within_500,
        farm_median=farm_median,
        farm_within_100=farm_within_100,
        ndvi_coverage=ndvi_coverage,
        ndvi_median=ndvi_median,
        habitat_median=habitat_median,
        habitat_mean=habitat_mean,
        habitat_p90=habitat_p90,
        version=cfg["project"]["version"],
    )
    out = Path(cfg["paths"]["reports"]) / "research_report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    html = (
        "<html><body><pre style='font-family:ui-monospace,monospace;"
        "white-space:pre-wrap'>"
        + md.replace("<", "&lt;").replace(">", "&gt;")
        + "</pre></body></html>"
    )
    out.with_suffix(".html").write_text(html, encoding="utf-8")
    return out
