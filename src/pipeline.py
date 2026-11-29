"""Single-command reproducible end-to-end pipeline."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

# Headless plotting before any matplotlib/pyplot import chain
os.environ.setdefault("MPLBACKEND", "Agg")

import pandas as pd

# Allow `python -m src.pipeline` and `python src/pipeline.py`
if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.enrichment import enrich_all
from src.explainability import (
    annotate_traps_why,
    explain_best_classification,
    explain_best_regression,
    explain_habitat_rsf,
)
from src.feature_engineering import build_features
from src.geocoding import geocode_addresses
from src.habitat_model import fit_habitat_rsf
from src.insights import generate_insights
from src.modeling import (
    anomaly_detection,
    apply_preferred_forecast,
    build_anomaly_report,
    evaluate_classification,
    evaluate_intensity_risk,
    evaluate_regression,
    forecast_backtest,
    forecast_monthly,
    spatial_temporal_cv_scores,
    write_leakage_audit,
)
from src.intensity_model import fit_effort_intensity
from src.optimization import (
    blend_site_scores,
    candidate_sites_from_hotspots,
    exclude_infeasible_sites,
    optimize_inspection_route,
    optimize_trap_placement,
    prospective_trap_evaluation,
    trap_counterfactual,
)
from src.preprocessing import clean, load_raw
from src.publication import build_publication_pack, export_gis_layers, trap_scenarios
from src.reporting import generate_report
from src.spatial_stats import cluster_captures, getis_ord_gi_star, kde_risk_grid, morans_i
from src.st_hotspot import forecast_st_hotspots
from src.statistical_analysis import (
    behavior_glm_daily,
    district_summary,
    normality_and_stationarity,
    population_structure_analysis,
    run_hypothesis_tests,
)
from src.utils import (
    config_fingerprint,
    dataframe_fingerprint,
    ensure_dirs,
    load_config,
    save_parquet,
    set_seeds,
    setup_logging,
)
from src.visualization import (
    make_folium_map,
    plot_correlation_matrix,
    plot_district_comparison,
    plot_forecast,
    plot_monthly_captures,
    plot_weight_length_by_sex,
)

logger = logging.getLogger("raccoon_ds.pipeline")


def run(config_path: str = "config.yaml", from_enriched: bool = False) -> None:
    cfg = load_config(config_path)
    setup_logging()
    set_seeds(cfg["project"]["random_seed"])
    ensure_dirs(cfg)
    cfg_hash = config_fingerprint(cfg)

    if from_enriched:
        enriched_path = Path(cfg["paths"]["enriched"]) / "captures_enriched.parquet"
        logger.info("=== From enriched: %s ===", enriched_path)
        featured = pd.read_parquet(enriched_path)
        if "capture_date" in featured.columns:
            featured["capture_date"] = pd.to_datetime(featured["capture_date"], errors="coerce")
        from types import SimpleNamespace

        report = SimpleNamespace(to_dict=lambda: {"from_enriched": True})
        # Refresh additive landscape features if toggled (no re-geocode)
        if cfg.get("landscape", {}).get("enabled", True):
            try:
                from src.landscape_features import enrich_landscape_features

                featured = enrich_landscape_features(featured, cfg)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Landscape refresh on --from-enriched failed: %s", exc)
        if cfg.get("ndvi", {}).get("enabled", False) and cfg.get("ndvi", {}).get("buffer_radii_m"):
            try:
                from src.enrichment import enrich_ndvi

                featured = enrich_ndvi(featured, cfg)
            except Exception as exc:  # noqa: BLE001
                logger.warning("NDVI buffer refresh on --from-enriched failed: %s", exc)
    else:
        logger.info("=== Step 1–2: Load & clean ===")
        raw = load_raw(cfg)
        cleaned, report = clean(raw, cfg)
        save_parquet(
            cleaned,
            Path(cfg["paths"]["processed"]) / "captures_clean.parquet",
            meta={"config_hash": cfg_hash, "cleaning": report.to_dict()},
        )

        logger.info("=== Step 5: Geocode ===")
        geo = geocode_addresses(cleaned, cfg)

        logger.info("=== Step 6: Weather / astro enrichment ===")
        enriched = enrich_all(geo, cfg)

        logger.info("=== Steps 2–4, 7: Feature engineering ===")
        featured = build_features(enriched, cfg)
        featured = cluster_captures(featured, cfg)
        featured = anomaly_detection(featured, cfg)
        try:
            featured = getis_ord_gi_star(featured)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Gi* failed: %s", exc)

    tables = Path(cfg["paths"]["tables"])
    tables.mkdir(parents=True, exist_ok=True)
    if not from_enriched:
        build_anomaly_report(featured, cfg)
    else:
        featured = anomaly_detection(featured, cfg)
        build_anomaly_report(featured, cfg)

    logger.info("=== Habitat RSF ===")
    hotspot_surface = None
    try:
        hab = fit_habitat_rsf(featured, cfg)
        if isinstance(hab.get("df"), pd.DataFrame):
            featured = hab["df"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Habitat RSF failed: %s", exc)

    logger.info("=== ST hotspot forecast ===")
    try:
        st = forecast_st_hotspots(featured, cfg)
        if isinstance(st.get("surface"), pd.DataFrame):
            hotspot_surface = st["surface"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("ST hotspot failed: %s", exc)

    data_hash = dataframe_fingerprint(featured)
    save_parquet(
        featured,
        Path(cfg["paths"]["enriched"]) / "captures_enriched.parquet",
        meta={"config_hash": cfg_hash, "data_hash": data_hash},
    )

    logger.info("=== Steps 8–9: Statistics & spatial ===")
    dist = district_summary(featured)
    dist.to_csv(tables / "district_summary.csv", index=False)
    tests = run_hypothesis_tests(featured)
    tests.to_csv(tables / "hypothesis_tests.csv", index=False)
    diag = normality_and_stationarity(featured)
    (tables / "diagnostics.json").write_text(
        json.dumps(diag, default=str, indent=2), encoding="utf-8"
    )
    try:
        population_structure_analysis(featured, cfg)
        behavior_glm_daily(featured, cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Pop structure / behavior GLM failed: %s", exc)

    value_col = "weight_kg" if "weight_kg" in featured.columns else "body_length_cm"
    moran = morans_i(featured, value_col=value_col) if value_col in featured.columns else {}
    (tables / "morans_i.json").write_text(json.dumps(moran, indent=2), encoding="utf-8")
    if "bci_residual" in featured.columns:
        try:
            moran_bci = morans_i(featured, value_col="bci_residual")
            (tables / "morans_i_bci.json").write_text(
                json.dumps(moran_bci, indent=2), encoding="utf-8"
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Moran BCI failed: %s", exc)

    kde = kde_risk_grid(featured, cfg)
    if len(kde):
        kde.to_csv(tables / "kde_grid.csv", index=False)

    logger.info("=== Step 10: Modeling ===")
    reg_frames = []
    for t in cfg["modeling"]["targets"]["regression"]:
        if t in featured.columns:
            reg_frames.append(evaluate_regression(featured, t, cfg))
        elif t == "captures_next_30d":
            logger.warning("Skipping tautological target captures_next_30d (misnamed lag of prev_30d)")
    reg = pd.concat(reg_frames, ignore_index=True) if reg_frames else pd.DataFrame()
    if len(reg):
        reg.to_csv(tables / "regression_metrics.csv", index=False)
    write_leakage_audit(cfg, reg if len(reg) else None)

    clf_frames = []
    feat2 = featured.copy()
    tautological = {"sex", "age_class", "high_risk_district"}
    for t in cfg["modeling"]["targets"]["classification"]:
        if t in tautological:
            logger.warning("Skipping tautological classification target %s", t)
            continue
        if t in feat2.columns:
            clf_frames.append(evaluate_classification(feat2, t, cfg))
    clf = pd.concat(clf_frames, ignore_index=True) if clf_frames else pd.DataFrame()
    if len(clf):
        clf.to_csv(tables / "classification_metrics.csv", index=False)

    try:
        fit_effort_intensity(featured, cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Effort intensity GLM failed: %s", exc)

    if cfg.get("intensity_risk", {}).get("enabled", True):
        try:
            evaluate_intensity_risk(featured, cfg)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Intensity risk failed: %s", exc)

    if "weight_kg" in featured.columns:
        cv = spatial_temporal_cv_scores(featured, "weight_kg", cfg)
        if len(cv):
            cv.to_csv(tables / "spatial_temporal_cv.csv", index=False)

    logger.info("=== Explainability ===")
    if len(reg) and "weight_kg" in featured.columns:
        try:
            xai = explain_best_regression(cfg, featured, "weight_kg", reg)
            (tables / "explainability_weight.json").write_text(
                json.dumps(xai, default=str, indent=2), encoding="utf-8"
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Explainability failed: %s", exc)
    try:
        explain_habitat_rsf(cfg, featured)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Habitat RSF XAI failed: %s", exc)
    if cfg.get("intensity_risk", {}).get("enabled", True):
        try:
            # Rebuild daily frame briefly for feature matrix if model exists
            ir = tables / "intensity_risk_metrics.csv"
            if ir.exists():
                irm = pd.read_csv(ir)
                # attach label onto a day-level frame via evaluate path artifacts
                data = featured.dropna(subset=["capture_date"]).copy()
                data["day"] = pd.to_datetime(data["capture_date"]).dt.floor("D")
                daily = data.groupby("day").size().rename("n_captures").reset_index()
                q75 = float(daily["n_captures"].quantile(0.75))
                daily["high_intensity_day"] = (daily["n_captures"] >= q75).astype(int)
                daily["capture_date"] = daily["day"]
                weather_cols = [
                    c
                    for c in [
                        "temperature_2m",
                        "precipitation",
                        "relative_humidity_2m",
                        "wind_speed_10m",
                        "cloud_cover",
                        "moon_illumination",
                        "day_length_h",
                    ]
                    if c in data.columns
                ]
                if weather_cols:
                    daily = daily.merge(
                        data.groupby("day")[weather_cols].mean().reset_index(), on="day", how="left"
                    )
                daily["month"] = pd.to_datetime(daily["day"]).dt.month
                daily["dow"] = pd.to_datetime(daily["day"]).dt.dayofweek
                explain_best_classification(cfg, daily, "high_intensity_day", irm)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Intensity-risk XAI failed: %s", exc)

    fcst = forecast_monthly(featured, cfg)
    pred_dir = Path(cfg["paths"]["predictions"])
    pred_dir.mkdir(parents=True, exist_ok=True)
    try:
        forecast_backtest(featured, cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Forecast backtest failed: %s", exc)
    summary_path = Path(cfg["paths"]["tables"]) / "forecast_backtest_summary.csv"
    summary = pd.read_csv(summary_path) if summary_path.exists() else None
    if len(fcst):
        fcst = apply_preferred_forecast(fcst, summary)
        fcst.to_csv(pred_dir / "monthly_forecast.csv", index=False)

    logger.info("=== Step 12: Optimization ===")
    sites = candidate_sites_from_hotspots(featured, kde)
    sites = exclude_infeasible_sites(sites, cfg)
    sites = blend_site_scores(
        sites,
        cfg,
        hotspot_surface=hotspot_surface,
        rsf_points=featured if "habitat_rsf_prob" in featured.columns else None,
    )
    risk = sites["blend_score"].values if "blend_score" in sites.columns else None
    traps = optimize_trap_placement(sites, cfg, risk=risk)
    traps = annotate_traps_why(traps)
    traps = optimize_inspection_route(traps)
    if len(traps):
        traps.to_csv(pred_dir / "optimal_traps.csv", index=False)
        try:
            trap_counterfactual(traps, featured, cfg)
            trap_scenarios(sites if "density" in sites.columns else kde, cfg)
            prospective_trap_evaluation(featured, cfg, hotspot_surface=hotspot_surface)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Trap counterfactual/scenarios failed: %s", exc)

    logger.info("=== Step 14: Visualization ===")
    plot_monthly_captures(featured, cfg)
    plot_district_comparison(featured, cfg)
    plot_weight_length_by_sex(featured, cfg)
    plot_correlation_matrix(featured, cfg)
    plot_forecast(fcst, cfg)
    make_folium_map(
        featured,
        cfg,
        traps=traps if len(traps) else None,
        hotspot_forecast=hotspot_surface,
    )

    logger.info("=== GIS + publication pack ===")
    try:
        export_gis_layers(featured, cfg, traps=traps, hotspot_surface=hotspot_surface)
        if cfg.get("publication", {}).get("enabled", True):
            build_publication_pack(cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Publication/GIS export failed: %s", exc)

    logger.info("=== Step 16: Report ===")
    n_hot = int(featured["hotspot"].sum()) if "hotspot" in featured.columns else 0
    generate_report(
        cfg=cfg,
        cleaning=report.to_dict(),
        district=dist,
        tests=tests,
        reg=reg,
        clf=clf,
        moran=moran,
        forecast=fcst,
        n_hotspots=n_hot,
        data_hash=data_hash,
        config_hash=cfg_hash,
        df=featured,
    )

    logger.info("=== Insights brief (+ optional LLM) ===")
    try:
        generate_insights(featured, cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Insights generation failed: %s", exc)

    logger.info("Pipeline complete. Report: outputs/reports/research_report.md")


def main() -> None:
    parser = argparse.ArgumentParser(description="Raccoon capture research pipeline")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument(
        "--from-enriched",
        action="store_true",
        help="Skip load/geocode/enrich; start from data/enriched/captures_enriched.parquet",
    )
    args = parser.parse_args()
    run(args.config, from_enriched=args.from_enriched)


if __name__ == "__main__":
    main()
