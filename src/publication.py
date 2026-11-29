"""Publication-ready methods/results pack and GIS exports."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.publication")

TARGETS = [
    ("Encounter intensity (effort × phenology)", "intensity_model Poisson GLM", "outputs/tables/intensity_effort_glm.csv", "science"),
    ("Habitat selection (blocked RSF GLM)", "habitat_model independent background", "outputs/tables/habitat_rsf_metrics.csv", "science"),
    ("Prospective trap siting", "optimization holdout-year coverage", "outputs/tables/trap_prospective.csv", "science"),
    ("Spatio-temporal hotspot (lattice + zeros)", "st_hotspot Poisson vs naive", "outputs/predictions/hotspot_forecast_grid.csv", "science"),
    ("Wildlife population structure (descriptive)", "insights + pop_structure", "outputs/tables/pop_structure_sex_ratio_by_year.csv", "science"),
    ("Capture-intensity day proxy (not trap success)", "intensity_risk PROXY", "outputs/tables/intensity_risk_metrics.csv", "science"),
    ("Seasonal / weather associations", "insights + behavior_glm", "outputs/tables/behavior_glm_daily.csv", "science"),
    ("Body condition (descriptive BCI + Moran)", "BCI + Moran bci_residual", "outputs/tables/morans_i_bci.json", "science"),
    ("Citywide monthly counts (Prophet vs naive)", "log1p Prophet + seasonal naive + persistence", "outputs/tables/forecast_backtest_summary.csv", "diagnostic"),
    ("GIS decision support", "Folium + GeoPackage", "outputs/gis/captures.geojson", "tooling"),
    ("Publication pack", "publication pack", "outputs/reports/manuscript_methods.md", "tooling"),
]


def export_gis_layers(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    traps: pd.DataFrame | None = None,
    hotspot_surface: pd.DataFrame | None = None,
) -> list[Path]:
    """Export captures, traps, hotspot forecast as GeoJSON (and GPKG when possible)."""
    out_dir = Path(cfg["paths"].get("gis", "outputs/gis"))
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    try:
        import geopandas as gpd
    except ImportError:
        logger.warning("geopandas missing; skip GIS export")
        return written

    if {"lat", "lon"}.issubset(df.columns):
        sub = df.dropna(subset=["lat", "lon"]).copy()
        gdf = gpd.GeoDataFrame(
            sub,
            geometry=gpd.points_from_xy(sub["lon"], sub["lat"]),
            crs=cfg["crs"]["geographic"],
        )
        # Drop bulky/object-heavy cols for portability
        keep = [
            c
            for c in gdf.columns
            if c == "geometry"
            or c
            in {
                "record_id",
                "capture_date",
                "district",
                "sex",
                "weight_kg",
                "body_length_cm",
                "dist_water_m",
                "dist_forest_m",
                "dist_farm_m",
                "ndvi",
                "habitat_suitability",
                "habitat_rsf_prob",
                "hotspot",
            }
        ]
        path = out_dir / "captures.geojson"
        gdf[keep].to_file(path, driver="GeoJSON")
        written.append(path)
        try:
            gdf[keep].to_file(out_dir / "captures.gpkg", driver="GPKG", layer="captures")
            written.append(out_dir / "captures.gpkg")
        except Exception as exc:  # noqa: BLE001
            logger.debug("GPKG captures failed: %s", exc)

    if traps is not None and len(traps):
        t = traps.copy()
        if not {"lat", "lon"}.issubset(t.columns) and {"x_m", "y_m"}.issubset(t.columns):
            gdf = gpd.GeoDataFrame(
                t,
                geometry=gpd.points_from_xy(t["x_m"], t["y_m"]),
                crs=cfg["crs"]["projected"],
            ).to_crs(cfg["crs"]["geographic"])
            t["lon"] = gdf.geometry.x
            t["lat"] = gdf.geometry.y
            geometry = gdf.geometry
        else:
            geometry = gpd.points_from_xy(t["lon"], t["lat"])
        tg = gpd.GeoDataFrame(t, geometry=geometry, crs=cfg["crs"]["geographic"])
        path = out_dir / "optimal_traps.geojson"
        tg.to_file(path, driver="GeoJSON")
        written.append(path)

    if hotspot_surface is not None and len(hotspot_surface) and {"lat", "lon"}.issubset(hotspot_surface.columns):
        hs = hotspot_surface.dropna(subset=["lat", "lon"])
        hg = gpd.GeoDataFrame(
            hs,
            geometry=gpd.points_from_xy(hs["lon"], hs["lat"]),
            crs=cfg["crs"]["geographic"],
        )
        path = out_dir / "hotspot_forecast.geojson"
        hg.to_file(path, driver="GeoJSON")
        written.append(path)

    # Habitat suitability / RSF as point layer for QGIS
    hab_cols = [c for c in ["habitat_suitability", "habitat_rsf_prob", "lat", "lon"] if c in df.columns]
    if {"lat", "lon"}.issubset(hab_cols) and (
        "habitat_suitability" in hab_cols or "habitat_rsf_prob" in hab_cols
    ):
        sub = df.dropna(subset=["lat", "lon"]).copy()
        keep = [c for c in hab_cols if c in sub.columns]
        hg = gpd.GeoDataFrame(
            sub[keep],
            geometry=gpd.points_from_xy(sub["lon"], sub["lat"]),
            crs=cfg["crs"]["geographic"],
        )
        path = out_dir / "habitat_suitability.geojson"
        hg.to_file(path, driver="GeoJSON")
        written.append(path)

    return written


def _forecast_claim_verdict() -> tuple[str, str]:
    """Scientific coverage for citywide counts: file existence is not enough.

    Requires non-negative yhat, a naive/persistence comparator, and a recorded
    backtest winner. Prophet may still be diagnostic_only if it loses MAE.
    """
    summary_path = Path("outputs/tables/forecast_backtest_summary.csv")
    detail_path = Path("outputs/tables/forecast_backtest.csv")
    fc_path = Path("outputs/predictions/monthly_forecast.csv")
    if not (summary_path.exists() and detail_path.exists() and fc_path.exists()):
        return "pending_run", "backtest or monthly_forecast missing"

    summary = pd.read_csv(summary_path)
    fcst = pd.read_csv(fc_path)

    # Legacy unbounded Prophet: metric,value rows and no naive columns.
    if "metric" in summary.columns and "model" not in summary.columns:
        mape = float("nan")
        try:
            mape = float(summary.loc[summary["metric"] == "mape_mean", "value"].iloc[0])
        except (IndexError, ValueError, TypeError):
            pass
        return (
            "invalid",
            f"CSV exists but claim is invalid: unbounded Prophet on raw counts "
            f"(MAPE={mape:.0f}%; no naive comparator; yhat may be negative)",
        )

    yhat_cols = [c for c in ("yhat", "yhat_prophet", "yhat_naive", "yhat_persist") if c in fcst.columns]
    negatives = False
    for col in yhat_cols:
        series = pd.to_numeric(fcst[col], errors="coerce")
        if (series < -1e-6).any():
            negatives = True
            break
    if negatives:
        return "invalid", "negative monthly count forecasts; additive Prophet on raw y is not a count model"

    y_obs = pd.to_numeric(fcst["y"], errors="coerce") if "y" in fcst.columns else pd.Series(dtype=float)
    y_max = float(y_obs.max()) if y_obs.notna().any() else 1.0
    if "yhat_prophet" in fcst.columns:
        pmax = float(pd.to_numeric(fcst["yhat_prophet"], errors="coerce").max())
        if np.isfinite(pmax) and pmax > 10.0 * max(y_max, 1.0):
            return (
                "invalid",
                f"Prophet yhat still explodes after log1p (max={pmax:.0f} vs observed max={y_max:.0f})",
            )

    models = set(summary["model"].astype(str).str.lower()) if "model" in summary.columns else set()
    if not {"prophet", "seasonal_naive"}.issubset(models):
        return "invalid", "Prophet ran without a seasonal-naive comparator"

    winner = "seasonal_naive"
    if "winner" in summary.columns:
        w = summary.loc[summary["winner"].astype(str).str.lower().isin(["true", "1"]), "model"]
        if len(w):
            winner = str(w.iloc[0])
    pref = str(fcst["preferred_model"].dropna().iloc[-1]) if "preferred_model" in fcst.columns and fcst["preferred_model"].notna().any() else winner
    if pref != winner:
        return (
            "invalid",
            f"backtest winner is {winner} but monthly_forecast preferred_model is {pref}",
        )

    mae_p = float("nan")
    mae_n = float("nan")
    if "mae" in summary.columns:
        try:
            mae_p = float(summary.loc[summary["model"] == "prophet", "mae"].iloc[0])
            mae_n = float(summary.loc[summary["model"] == "seasonal_naive", "mae"].iloc[0])
        except (IndexError, ValueError, TypeError):
            pass
    if winner == "prophet":
        return (
            "supported",
            f"log1p-Prophet MAE-wins vs seasonal naive ({mae_p:.1f} < {mae_n:.1f}); "
            "DSS yhat uses Prophet; not a trap-siting claim",
        )
    return (
        "diagnostic_only",
        f"{winner} MAE-wins vs Prophet ({mae_n:.1f} vs {mae_p:.1f}); "
        "Prophet kept as comparator; DSS yhat uses the winner; not a trap-siting claim",
    )


def build_publication_pack(cfg: dict[str, Any], extras: dict[str, Any] | None = None) -> Path:
    """Write manuscript_methods.md + results_tables.md + target coverage matrix."""
    extras = extras or {}
    reports = Path(cfg["paths"]["reports"])
    reports.mkdir(parents=True, exist_ok=True)
    tables = Path(cfg["paths"]["tables"])

    lines = [
        "# Manuscript methods (auto-generated)",
        "",
        f"**Generated:** {datetime.now().isoformat(timespec='seconds')}",
        f"**Project:** {cfg.get('project', {}).get('name')} v{cfg.get('project', {}).get('version')}",
        "",
        "## Study system",
        "Ota City (太田市), Gunma, Japan — invasive raccoon (*Procyon lotor*) capture records, FY2022–2025.",
        "",
        "## Analytical targets",
        "",
        "Coverage status is a scientific verdict, not file existence. "
        "`supported` = estimand + comparator + non-invalid numbers. "
        "`diagnostic_only` = ran, but a simpler baseline wins or the claim is not operational. "
        "`invalid` = artifact exists but the numbers cannot support the claim (e.g. negative counts).",
        "",
    ]
    coverage_rows = []
    for title, method, path, role in TARGETS:
        if "Prophet" in title or "monthly counts" in title:
            status, verdict = _forecast_claim_verdict()
        elif path.endswith("manuscript_methods.md"):
            status, verdict = "available", "tooling artifact"
        else:
            exists = Path(path).exists() if not path.startswith("src/") else True
            status = "available" if exists else "pending_run"
            verdict = "artifact present" if exists else "missing artifact"
        lines += [
            f"### {title}",
            f"- **Role:** {role}",
            f"- **Method module:** `{method}`",
            f"- **Primary artifact:** `{path}`",
            f"- **Coverage:** `{status}` — {verdict}",
            "",
        ]
        coverage_rows.append(
            {
                "target": title,
                "role": role,
                "method": method,
                "artifact": path,
                "status": status,
                "verdict": verdict,
            }
        )

    lines += [
        "## Statistical conventions",
        "- Temporal train/test splits for ML; GroupKFold by district×year where noted.",
        "- Multiple testing: Benjamini–Hochberg FDR on hypothesis battery.",
        "- Biometric regression excludes tautological transforms (see `leakage_audit.json`).",
        "- Capture-intensity risk is a **proxy** — trap-nights are not in the source Excel.",
        "- Geocode precision varies (Nominatim town centroids possible).",
        "- Citywide monthly forecast is log1p-Prophet vs seasonal naive vs persistence; DSS uses the MAE winner; negative counts invalidate the claim.",
        "",
        "## Reproducibility",
        f"- Config fingerprint path: models/ and parquet meta.json",
        f"- Random seed: {cfg.get('project', {}).get('random_seed')}",
        "",
    ]
    methods_path = reports / "manuscript_methods.md"
    methods_path.write_text("\n".join(lines), encoding="utf-8")

    # Results index of key tables
    result_lines = [
        "# Results tables index",
        "",
        f"**Generated:** {datetime.now().isoformat(timespec='seconds')}",
        "",
    ]
    for p in sorted(tables.glob("*.csv"))[:80]:
        result_lines.append(f"- `{p.as_posix()}`")
    for k, v in extras.items():
        result_lines.append(f"- extra `{k}`: `{v}`")
    results_path = reports / "results_tables.md"
    results_path.write_text("\n".join(result_lines), encoding="utf-8")

    cov = pd.DataFrame(coverage_rows)
    # Self-artifact is written in this function
    cov.loc[cov["artifact"].str.endswith("manuscript_methods.md"), "status"] = "available"
    cov.to_csv(tables / "target_coverage_matrix.csv", index=False)
    (tables / "target_coverage_matrix.json").write_text(
        json.dumps(cov.to_dict(orient="records"), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info("Publication pack written to %s", methods_path)
    return methods_path


def trap_scenarios(kde_or_sites: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Diminishing-returns: share of density mass covered vs n_traps."""
    from .optimization import optimize_trap_placement

    if kde_or_sites is None or len(kde_or_sites) == 0 or "density" not in kde_or_sites.columns:
        return pd.DataFrame()
    total = float(kde_or_sites["density"].sum()) + 1e-12
    rows = []
    base_n = int(cfg["optimization"]["n_traps"])
    for n in sorted(set([5, 10, 15, 25, 40, 60, base_n])):
        cfg2 = {**cfg, "optimization": {**cfg["optimization"], "n_traps": n}}
        traps = optimize_trap_placement(kde_or_sites, cfg2, risk=kde_or_sites["density"].values)
        covered = float(traps["objective_risk"].sum()) if len(traps) and "objective_risk" in traps.columns else 0.0
        rows.append({"n_traps": n, "score_sum": covered, "share_of_top_density": covered / total})
    out = pd.DataFrame(rows)
    path = Path(cfg["paths"]["tables"]) / "trap_scenarios.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    if len(out):
        out.to_csv(path, index=False)
        try:
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(6, 4))
            ax.plot(out["n_traps"], out["share_of_top_density"], "o-", color="#d00000")
            ax.set_xlabel("n_traps")
            ax.set_ylabel("Share of candidate density mass")
            ax.set_title("Trap effort diminishing returns (proxy)")
            ax.grid(True, alpha=0.3)
            fig.tight_layout()
            fig.savefig(Path(cfg["paths"]["figures"]) / "trap_scenarios.png", dpi=150)
            plt.close(fig)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Scenario plot failed: %s", exc)
    return out
