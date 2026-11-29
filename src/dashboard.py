"""Streamlit decision-support dashboard for raccoon capture research (EN / JA)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.i18n import translator

TFn = Callable[..., str]


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENRICHED = ROOT / "data" / "enriched" / "captures_enriched.parquet"
REPORTS = ROOT / "outputs" / "reports"
FIGURES = ROOT / "outputs" / "figures"
TABLES = ROOT / "outputs" / "tables"
MAPS = ROOT / "outputs" / "maps"
PREDICTIONS = ROOT / "outputs" / "predictions"


def _load_df(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    if "capture_date" in df.columns:
        df["capture_date"] = pd.to_datetime(df["capture_date"], errors="coerce")
    if "year" not in df.columns and "capture_date" in df.columns:
        df["year"] = df["capture_date"].dt.year
    if "month" not in df.columns and "capture_date" in df.columns:
        df["month"] = df["capture_date"].dt.month
    return df


def _metric_fmt(val: float | None, fmt: str = ".1f", fallback: str = "—") -> str:
    if val is None or (isinstance(val, float) and not np.isfinite(val)):
        return fallback
    try:
        return format(float(val), fmt)
    except (TypeError, ValueError):
        return fallback


def _forecast_figure(fcdf: pd.DataFrame, title: str):
    fig = go.Figure()
    if "y" in fcdf.columns:
        obs = fcdf.dropna(subset=["y"])
        if len(obs):
            fig.add_trace(go.Scatter(x=obs["ds"], y=obs["y"], name="observed", mode="lines+markers"))
    if "yhat_prophet" in fcdf.columns:
        fig.add_trace(
            go.Scatter(x=fcdf["ds"], y=fcdf["yhat_prophet"], name="Prophet (log1p)", mode="lines+markers")
        )
    if "yhat_naive" in fcdf.columns:
        fig.add_trace(go.Scatter(x=fcdf["ds"], y=fcdf["yhat_naive"], name="seasonal naive", mode="lines+markers"))
    if "yhat" in fcdf.columns:
        pref = "DSS"
        if "preferred_model" in fcdf.columns and fcdf["preferred_model"].notna().any():
            pref = f"DSS ({fcdf['preferred_model'].dropna().iloc[-1]})"
        fig.add_trace(go.Scatter(x=fcdf["ds"], y=fcdf["yhat"], name=pref, mode="lines", line=dict(width=3)))
    fig.update_layout(title=title, yaxis_title="captures", height=360)
    return fig


def _page_decision_support(df: pd.DataFrame, t: TFn) -> None:
    st.subheader(t("ds.subheader"))
    st.caption(t("ds.caption"))
    with st.expander(t("ds.how_title"), expanded=True):
        st.markdown(t("ds.how_body"))
    c1, c2, c3, c4, c5 = st.columns(5)
    fc = PREDICTIONS / "monthly_forecast.csv"
    if fc.exists():
        fcdf = pd.read_csv(fc, parse_dates=["ds"])
        nxt = fcdf.tail(1)
        pref = str(nxt["preferred_model"].iloc[0]) if "preferred_model" in nxt.columns else "yhat"
        c1.metric(t("ds.next_forecast"), _metric_fmt(float(nxt["yhat"].iloc[0]), ".1f"), delta=pref)
    else:
        c1.metric(t("ds.next_forecast"), "—")
    traps = PREDICTIONS / "optimal_traps.csv"
    tdf = pd.read_csv(traps) if traps.exists() else pd.DataFrame()
    c2.metric(t("ds.traps"), len(tdf) if len(tdf) else "—")
    rsf = TABLES / "habitat_rsf_metrics.csv"
    if rsf.exists():
        m = pd.read_csv(rsf)
        col = "roc_auc_blocked" if "roc_auc_blocked" in m.columns else "roc_auc"
        glm = m[m["model"] == "logistic_glm"] if "model" in m.columns else m
        val = float((glm if len(glm) else m)[col].iloc[0])
        c3.metric(t("ds.rsf"), _metric_fmt(val, ".2f"))
    else:
        c3.metric(t("ds.rsf"), "—")
    cf = TABLES / "trap_counterfactual.csv"
    if cf.exists():
        cov = pd.read_csv(cf)
        c4.metric(t("ds.coverage"), f"{100 * float(cov['coverage_share'].iloc[0]):.0f}%")
    else:
        c4.metric(t("ds.coverage"), "—")
    pr = TABLES / "trap_prospective.csv"
    if pr.exists():
        pdf = pd.read_csv(pr)
        best = pdf.loc[pdf["coverage_share"].idxmax()]
        c5.metric(t("ds.prospective"), f"{100 * float(best['coverage_share']):.0f}%")
    else:
        c5.metric(t("ds.prospective"), "—")

    map_path = MAPS / "capture_heatmap.html"
    if map_path.exists():
        st.markdown(f"#### {t('ds.map')}")
        components.html(map_path.read_text(encoding="utf-8"), height=620, scrolling=True)

    left, right = st.columns(2)
    with left:
        if fc.exists():
            fcdf = pd.read_csv(fc, parse_dates=["ds"])
            st.plotly_chart(_forecast_figure(fcdf, t("ds.monthly_fc")), use_container_width=True)
        bt = TABLES / "forecast_backtest_summary.csv"
        if bt.exists():
            st.markdown(f"#### {t('ds.backtest')}")
            st.dataframe(pd.read_csv(bt), use_container_width=True)
    with right:
        if len(tdf):
            st.markdown(f"#### {t('ds.trap_table')}")
            show = [c for c in ["trap_id", "route_order", "objective_risk", "blend_score", "score_kde", "score_st", "score_rsf"] if c in tdf.columns]
            st.dataframe(tdf[show] if show else tdf.head(25), use_container_width=True)
        sc = TABLES / "trap_scenarios.csv"
        if sc.exists():
            sdf = pd.read_csv(sc)
            fig = px.line(sdf, x="n_traps", y="share_of_top_density", markers=True, title=t("ds.effort_curve"))
            st.plotly_chart(fig, use_container_width=True)

    llm = REPORTS / "insights_llm.md"
    if llm.exists():
        text = llm.read_text(encoding="utf-8")
        # Show recommended decisions section if present
        if "## Recommended decisions" in text:
            chunk = text.split("## Recommended decisions", 1)[1]
            chunk = chunk.split("## ", 1)[0]
            st.markdown(f"#### {t('ds.llm')}")
            st.markdown(chunk[:2500])
        else:
            st.markdown(text[:2000])

    cov_path = TABLES / "target_coverage_matrix.csv"
    st.markdown(f"#### {t('ds.claims')}")
    st.caption(t("ds.claims_caption"))
    if cov_path.exists():
        st.dataframe(pd.read_csv(cov_path), use_container_width=True)
    else:
        st.info("Run pipeline publication pack to refresh target coverage matrix.")


def _page_overview(df: pd.DataFrame, t: TFn) -> None:
    st.subheader(t("ov.subheader"))
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(t("ov.records"), len(df))
    c2.metric(t("ov.districts"), int(df["district"].nunique()) if "district" in df.columns else "—")
    c3.metric(
        t("ov.weight"),
        _metric_fmt(df["weight_kg"].mean() if "weight_kg" in df.columns else None, ".2f"),
    )
    c4.metric(
        t("ov.years"),
        f"{int(df['year'].min())}–{int(df['year'].max())}" if "year" in df.columns else "—",
    )
    male = None
    if "sex" in df.columns:
        known = df["sex"].isin(["male", "female"])
        if known.any():
            male = float((df.loc[known, "sex"] == "male").mean() * 100)
    c5.metric(t("ov.male"), f"{male:.0f}%" if male is not None else "—")

    e1, e2, e3, e4 = st.columns(4)
    e1.metric(
        t("ov.water"),
        _metric_fmt(df["dist_water_m"].median() if "dist_water_m" in df.columns else None, ".0f"),
    )
    e2.metric(
        t("ov.farm"),
        _metric_fmt(df["dist_farm_m"].median() if "dist_farm_m" in df.columns else None, ".0f"),
    )
    e3.metric(
        t("ov.forest"),
        _metric_fmt(df["dist_forest_m"].median() if "dist_forest_m" in df.columns else None, ".0f"),
    )
    e4.metric(
        t("ov.ndvi"),
        _metric_fmt(df["ndvi"].median() if "ndvi" in df.columns else None, ".2f"),
    )

    findings_path = TABLES / "insights_summary.json"
    if findings_path.exists():
        payload = json.loads(findings_path.read_text(encoding="utf-8"))
        st.markdown(f"### {t('ov.findings')}")
        for i, b in enumerate(payload.get("findings", [])[:12], 1):
            st.markdown(f"{i}. {b}")
    else:
        st.info(t("ov.run_insights"))

    if "capture_date" in df.columns:
        monthly = df.set_index("capture_date").resample("MS").size().rename("captures").reset_index()
        fig = px.line(monthly, x="capture_date", y="captures", markers=True, title=t("ov.monthly"))
        st.plotly_chart(fig, use_container_width=True)

    if "year" in df.columns:
        annual = df.groupby("year").size().rename("captures").reset_index()
        fig = px.bar(annual, x="year", y="captures", title=t("ov.annual"))
        st.plotly_chart(fig, use_container_width=True)


def _page_insights(df: pd.DataFrame, t: TFn) -> None:
    st.subheader(t("in.subheader"))
    llm_path = REPORTS / "insights_llm.md"
    tab_llm, tab_quant = st.tabs([t("in.tab_llm"), t("in.tab_quant")])

    with tab_llm:
        if llm_path.exists():
            text = llm_path.read_text(encoding="utf-8")
            st.markdown(text)
            if "not generated" in text.lower() or "**Status:** not generated" in text:
                st.info(
                    "Start Ollama, pull a model (`ollama pull gemma3:12b-it-qat`), then run "
                    "`python -m src.llm_insights` or regenerate insights."
                )
        else:
            st.warning("No LLM narrative yet. Run `python -m src.llm_insights` with Ollama running.")
        summary = TABLES / "insights_summary.json"
        if summary.exists():
            payload = json.loads(summary.read_text(encoding="utf-8"))
            llm = payload.get("llm") or {}
            st.caption(
                f"LLM status: ok={llm.get('ok')} model={llm.get('model')} "
                f"reason={llm.get('reason')}"
            )

    with tab_quant:
        brief = REPORTS / "insights_brief.md"
        if brief.exists():
            st.markdown(brief.read_text(encoding="utf-8"))
        else:
            st.warning("Missing insights_brief.md — run insights module.")

        st.markdown(f"### {t('in.figures')}")
        patterns = [
            "insight_monthly_trend.png",
            "insight_seasonal_profile.png",
            "insight_hour_profile.png",
            "insight_district_rank.png",
            "insight_dist_water.png",
            "insight_dist_forest.png",
            "insight_dist_farm.png",
            "insight_ndvi.png",
            "insight_habitat.png",
            "insight_proximity_medians.png",
            "insight_forecast_outlook.png",
        ]
        cols = st.columns(2)
        shown = 0
        for name in patterns:
            path = FIGURES / name
            if path.exists():
                cols[shown % 2].image(str(path), caption=name, use_container_width=True)
                shown += 1
        if shown == 0:
            st.info("No insight figures found yet.")


def _page_heatmap(t: TFn) -> None:
    st.subheader(t("hm.subheader"))
    st.caption(t("hm.caption"))
    map_path = MAPS / "capture_heatmap.html"
    if not map_path.exists():
        st.error(t("hm.missing"))
        return
    html = map_path.read_text(encoding="utf-8")
    components.html(html, height=780, scrolling=True)
    st.download_button(
        t("hm.download"),
        html.encode("utf-8"),
        file_name="capture_heatmap.html",
        mime="text/html",
    )


def _page_temporal(df: pd.DataFrame, t: TFn) -> None:
    st.subheader(t("tm.subheader"))
    if "month" in df.columns:
        seas = df.groupby("month").size().rename("captures").reset_index()
        fig = px.bar(seas, x="month", y="captures", title=t("tm.seasonal"))
        st.plotly_chart(fig, use_container_width=True)

    if {"year", "month"}.issubset(df.columns):
        heat = (
            df.groupby(["year", "month"])
            .size()
            .rename("captures")
            .reset_index()
            .pivot(index="year", columns="month", values="captures")
            .fillna(0)
        )
        fig = px.imshow(
            heat,
            labels=dict(x="Month", y="Year", color="Captures"),
            title=t("tm.heatmap"),
            aspect="auto",
            color_continuous_scale="YlOrRd",
        )
        st.plotly_chart(fig, use_container_width=True)

    if {"year", "season"}.issubset(df.columns):
        sy = df.groupby(["year", "season"]).size().rename("captures").reset_index()
        fig = px.bar(sy, x="year", y="captures", color="season", barmode="group", title=t("tm.season_year"))
        st.plotly_chart(fig, use_container_width=True)

    if {"district", "year"}.issubset(df.columns):
        top = df["district"].value_counts().head(12).index
        sub = df[df["district"].isin(top)]
        dy = sub.groupby(["year", "district"]).size().rename("captures").reset_index()
        fig = px.line(
            dy,
            x="year",
            y="captures",
            color="district",
            markers=True,
            title=t("tm.districts"),
        )
        st.plotly_chart(fig, use_container_width=True)

    cent_path = TABLES / "insight_yearly_centroids.csv"
    if cent_path.exists():
        cent = pd.read_csv(cent_path)
        st.markdown(f"#### {t('tm.centroid')}")
        st.dataframe(cent, use_container_width=True)
        if {"lat_mean", "lon_mean", "year"}.issubset(cent.columns):
            fig = px.scatter(
                cent,
                x="lon_mean",
                y="lat_mean",
                text="year",
                size="n" if "n" in cent.columns else None,
                title="Yearly centroid of geocoded captures",
            )
            fig.update_traces(textposition="top center")
            st.plotly_chart(fig, use_container_width=True)


def _page_behavior(df: pd.DataFrame, t: TFn) -> None:
    st.subheader(t("bh.subheader"))
    left, right = st.columns(2)

    with left:
        if "sex" in df.columns:
            sex = df["sex"].fillna("(unknown)").value_counts().rename_axis("sex").reset_index(name="n")
            fig = px.pie(sex, names="sex", values="n", title=t("bh.sex"))
            st.plotly_chart(fig, use_container_width=True)
        if "capture_hour" in df.columns:
            hour = (
                pd.to_numeric(df["capture_hour"], errors="coerce")
                .dropna()
                .astype(int)
                .value_counts()
                .sort_index()
                .rename_axis("hour")
                .reset_index(name="captures")
            )
            fig = px.bar(hour, x="hour", y="captures", title=t("bh.hour"))
            st.plotly_chart(fig, use_container_width=True)

    with right:
        if "hours_after_sunset" in df.columns:
            has = pd.to_numeric(df["hours_after_sunset"], errors="coerce").dropna()
            if len(has):
                fig = px.histogram(
                    has,
                    nbins=24,
                    title=t("bh.sunset"),
                    labels={"value": "hours after sunset"},
                )
                st.plotly_chart(fig, use_container_width=True)
        if "weight_kg" in df.columns and "season" in df.columns:
            fig = px.box(df.dropna(subset=["weight_kg", "season"]), x="season", y="weight_kg", title=t("bh.weight_season"))
            st.plotly_chart(fig, use_container_width=True)

    if {"sex", "weight_kg"}.issubset(df.columns):
        known = df[df["sex"].isin(["male", "female"])].dropna(subset=["weight_kg"])
        if len(known):
            fig = px.violin(known, x="sex", y="weight_kg", box=True, title=t("bh.weight_sex"))
            st.plotly_chart(fig, use_container_width=True)

    if {"weight_kg", "body_length_cm", "sex"}.issubset(df.columns):
        sub = df.dropna(subset=["weight_kg", "body_length_cm"])
        if len(sub):
            fig = px.scatter(
                sub,
                x="body_length_cm",
                y="weight_kg",
                color="sex" if "sex" in sub.columns else None,
                title=t("bh.condition"),
                opacity=0.65,
            )
            st.plotly_chart(fig, use_container_width=True)

    if "breeding_season" in df.columns and "weight_kg" in df.columns:
        tmp = df.copy()
        tmp["breeding"] = pd.to_numeric(tmp["breeding_season"], errors="coerce").map(
            {1: "breeding", 0: "non-breeding"}
        )
        fig = px.box(
            tmp.dropna(subset=["weight_kg", "breeding"]),
            x="breeding",
            y="weight_kg",
            title=t("bh.breed"),
        )
        st.plotly_chart(fig, use_container_width=True)

    lbs = TABLES / "insight_landscape_by_sex.csv"
    if lbs.exists():
        st.markdown(f"#### {t('bh.land_sex')}")
        st.dataframe(pd.read_csv(lbs), use_container_width=True)


def _page_spatial(df: pd.DataFrame, t: TFn) -> None:
    st.subheader(t("sp.subheader"))
    st.caption(t("sp.caption"))

    drivers_md = REPORTS / "district_drivers.md"
    if drivers_md.exists():
        st.markdown(f"#### {t('sp.drivers')}")
        st.markdown(drivers_md.read_text(encoding="utf-8")[:3500])

    corr_path = TABLES / "district_driver_correlations.csv"
    if corr_path.exists():
        corr = pd.read_csv(corr_path).head(15)
        fig = px.bar(
            corr.iloc[::-1],
            x="spearman_rho",
            y="feature",
            orientation="h",
            color="spearman_rho",
            color_continuous_scale="RdBu_r",
            title=t("sp.spearman"),
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(corr, use_container_width=True)

    profile_path = TABLES / "district_capture_drivers.csv"
    if profile_path.exists():
        st.markdown(f"#### {t('sp.profile')}")
        st.dataframe(pd.read_csv(profile_path).head(25), use_container_width=True)

    contrast_path = TABLES / "district_top_vs_bottom.csv"
    if contrast_path.exists():
        st.markdown(f"#### {t('sp.topbot')}")
        st.dataframe(pd.read_csv(contrast_path).head(15), use_container_width=True)

    fig_path = FIGURES / "district_drivers.png"
    if fig_path.exists():
        st.image(str(fig_path))

    if "district" in df.columns:
        dist = df["district"].fillna("(unknown)").value_counts().head(20).rename_axis("district").reset_index(name="captures")
        fig = px.bar(dist, x="captures", y="district", orientation="h", title=t("sp.top20"))
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)

    if {"district", "month"}.issubset(df.columns):
        top = df["district"].value_counts().head(10).index
        heat = (
            df[df["district"].isin(top)]
            .groupby(["district", "month"])
            .size()
            .rename("captures")
            .reset_index()
            .pivot(index="district", columns="month", values="captures")
            .fillna(0)
        )
        fig = px.imshow(
            heat,
            title=t("sp.dist_month"),
            aspect="auto",
            color_continuous_scale="Viridis",
        )
        st.plotly_chart(fig, use_container_width=True)

    if {"lat", "lon"}.issubset(df.columns):
        mapped = df.dropna(subset=["lat", "lon"]).copy()
        if len(mapped):
            color_col = "year" if "year" in mapped.columns else None
            fig = px.scatter_mapbox(
                mapped,
                lat="lat",
                lon="lon",
                color=color_col,
                hover_data=[c for c in ["district", "address", "sex", "weight_kg", "dist_water_m"] if c in mapped.columns],
                zoom=11,
                height=520,
                title=t("sp.map"),
            )
            fig.update_layout(mapbox_style="open-street-map", margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(fig, use_container_width=True)

    cluster_path = TABLES / "insight_dbscan_cluster_profile.csv"
    if cluster_path.exists():
        st.markdown(f"#### {t('sp.dbscan')}")
        st.dataframe(pd.read_csv(cluster_path), use_container_width=True)

    mesh_path = TABLES / "insight_mesh_rank.csv"
    if mesh_path.exists():
        st.markdown(f"#### {t('sp.mesh')}")
        mesh = pd.read_csv(mesh_path)
        fig = px.bar(mesh.head(20), x="captures", y="mesh_key", orientation="h", title="Top mesh cells")
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)


def _page_drivers(df: pd.DataFrame, t: TFn) -> None:
    st.subheader(t("dr.subheader"))
    st.caption(t("dr.caption"))

    # --- Weather / foraging activity ---
    st.markdown(f"### {t('dr.weather')}")
    summary = TABLES / "insights_summary.json"
    if summary.exists():
        payload = json.loads(summary.read_text(encoding="utf-8"))
        weather = payload.get("weather") or {}
        notes = weather.get("behavior_interpretations") or []
        if notes:
            for note in notes:
                st.markdown(f"- {note}")
        regime = weather.get("temp_regime") or {}
        if regime:
            c1, c2, c3 = st.columns(3)
            cold = regime.get("cold_le_10C") or {}
            mild = regime.get("mild_10_20C") or {}
            warm = regime.get("warm_gt_20C") or {}
            c1.metric(t("dr.cold"), _metric_fmt(cold.get("avg_captures"), ".2f"))
            c2.metric(t("dr.mild"), _metric_fmt(mild.get("avg_captures"), ".2f"))
            c3.metric(t("dr.warm"), _metric_fmt(warm.get("avg_captures"), ".2f"))
            within = weather.get("temp_capture_corr_within_month")
            if within is not None:
                st.caption(t("dr.within", r=within))

    corr_w = TABLES / "insight_weather_corr_table.csv"
    temp_bins = TABLES / "insight_weather_temp_bins.csv"
    w1, w2 = st.columns(2)
    if corr_w.exists():
        wdf = pd.read_csv(corr_w)
        fig = px.bar(
            wdf.sort_values("pearson_r"),
            x="pearson_r",
            y="variable",
            orientation="h",
            title=t("dr.pearson"),
            color="pearson_r",
            color_continuous_scale="RdBu_r",
        )
        w1.plotly_chart(fig, use_container_width=True)
    if temp_bins.exists():
        tb = pd.read_csv(temp_bins)
        ycol = "avg_daily_captures" if "avg_daily_captures" in tb.columns else tb.columns[1]
        xcol = "temp_bin" if "temp_bin" in tb.columns else tb.columns[0]
        fig = px.bar(
            tb,
            x=xcol,
            y=ycol,
            title=t("dr.tempbin"),
            labels={ycol: "avg captures / day"},
        )
        w2.plotly_chart(fig, use_container_width=True)

    land_temp = TABLES / "insight_landscape_by_temp_regime.csv"
    if land_temp.exists():
        st.markdown("#### Do cold days push captures toward food edges?")
        lt = pd.read_csv(land_temp)
        st.dataframe(lt, use_container_width=True)
        if {"landscape", "median_cold_le_10C", "median_warm_gt_20C"}.issubset(lt.columns):
            melt = lt.melt(
                id_vars=["landscape"],
                value_vars=["median_cold_le_10C", "median_warm_gt_20C"],
                var_name="regime",
                value_name="median_m",
            )
            melt["regime"] = melt["regime"].map(
                {
                    "median_cold_le_10C": "cold ≤10°C",
                    "median_warm_gt_20C": "warm >20°C",
                }
            )
            fig = px.bar(
                melt,
                x="landscape",
                y="median_m",
                color="regime",
                barmode="group",
                title="Median landscape distance: cold vs warm capture days",
            )
            st.plotly_chart(fig, use_container_width=True)

    st.markdown(f"### {t('dr.land_bio')}")
    corr_path = TABLES / "insight_landscape_biometric_corr.csv"
    if corr_path.exists():
        corr = pd.read_csv(corr_path)
        fig = px.bar(
            corr.sort_values("pearson_r"),
            x="pearson_r",
            y=corr["driver"] + " → " + corr["outcome"],
            orientation="h",
            title="Landscape ↔ biometric Pearson correlations",
        )
        st.plotly_chart(fig, use_container_width=True)

    bin_specs = [
        ("insight_captures_by_water_bin.csv", "Captures by distance-to-water bin"),
        ("insight_captures_by_farm_bin.csv", "Captures by distance-to-farm bin"),
        ("insight_captures_by_forest_bin.csv", "Captures by distance-to-forest bin"),
        ("insight_captures_by_ndvi_bin.csv", "Captures by NDVI bin"),
    ]
    cols = st.columns(2)
    for i, (fname, title) in enumerate(bin_specs):
        path = TABLES / fname
        if path.exists():
            tab = pd.read_csv(path)
            fig = px.bar(tab, x="bin", y="captures", title=title)
            fig.update_layout(xaxis_tickangle=-30)
            cols[i % 2].plotly_chart(fig, use_container_width=True)

    # Live scatter: habitat vs weight, water vs farm
    if {"dist_water_m", "dist_farm_m"}.issubset(df.columns):
        sub = df.dropna(subset=["dist_water_m", "dist_farm_m"]).copy()
        sub["dist_water_m"] = sub["dist_water_m"].clip(upper=2000)
        sub["dist_farm_m"] = sub["dist_farm_m"].clip(upper=1000)
        fig = px.density_heatmap(
            sub,
            x="dist_farm_m",
            y="dist_water_m",
            title="Capture density: farm edge × water proximity",
            nbinsx=30,
            nbinsy=30,
            color_continuous_scale="Turbo",
        )
        st.plotly_chart(fig, use_container_width=True)

    if {"habitat_suitability", "season"}.issubset(df.columns):
        fig = px.box(
            df.dropna(subset=["habitat_suitability", "season"]),
            x="season",
            y="habitat_suitability",
            title="Habitat suitability by season",
        )
        st.plotly_chart(fig, use_container_width=True)

    season_path = TABLES / "insight_landscape_by_season.csv"
    if season_path.exists():
        st.markdown("#### Landscape medians by season")
        st.dataframe(pd.read_csv(season_path), use_container_width=True)


def _page_forecast_traps(t: TFn) -> None:
    st.subheader(t("fc.subheader"))
    fc = PREDICTIONS / "monthly_forecast.csv"
    outlook = TABLES / "insight_forecast_outlook.csv"
    if fc.exists():
        fcdf = pd.read_csv(fc, parse_dates=["ds"])
        st.plotly_chart(_forecast_figure(fcdf, t("fc.prophet")), use_container_width=True)
        show_cols = [c for c in ["ds", "y", "yhat", "yhat_prophet", "yhat_naive", "yhat_persist", "preferred_model"] if c in fcdf.columns]
        st.dataframe(fcdf[show_cols].tail(18), use_container_width=True)
    if outlook.exists():
        st.markdown(f"#### {t('fc.outlook')}")
        st.dataframe(pd.read_csv(outlook), use_container_width=True)

    traps = PREDICTIONS / "optimal_traps.csv"
    if traps.exists():
        tdf = pd.read_csv(traps)
        st.markdown(f"#### {t('fc.traps')}")
        st.caption(t("fc.trap_caption"))
        st.dataframe(tdf, use_container_width=True)
        if {"x_m", "y_m", "route_order"}.issubset(tdf.columns):
            fig = px.scatter(
                tdf,
                x="x_m",
                y="y_m",
                text="route_order",
                color="objective_risk" if "objective_risk" in tdf.columns else None,
                title="Trap sites in projected meters (route labels)",
            )
            fig.update_traces(textposition="top center")
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No optimal_traps.csv yet.")

    bt = TABLES / "forecast_backtest.csv"
    bts = TABLES / "forecast_backtest_summary.csv"
    if bts.exists() or bt.exists():
        st.markdown(f"#### {t('fc.backtest')}")
        st.caption(t("fc.backtest_caption"))
        if bts.exists():
            st.dataframe(pd.read_csv(bts), use_container_width=True)
        if bt.exists():
            st.dataframe(pd.read_csv(bt).tail(24), use_container_width=True)
        fig_path = FIGURES / "forecast_backtest.png"
        if fig_path.exists():
            st.image(str(fig_path))
    pr = TABLES / "trap_prospective.csv"
    if pr.exists():
        st.markdown(f"#### {t('fc.prospective')}")
        st.dataframe(pd.read_csv(pr), use_container_width=True)


def _page_statistics(t: TFn) -> None:
    st.subheader(t("st.subheader"))
    for name in [
        "hypothesis_tests.csv",
        "classification_metrics.csv",
        "intensity_risk_metrics.csv",
        "intensity_effort_glm.csv",
        "intensity_effort_by_weekday.csv",
        "habitat_rsf_metrics.csv",
        "habitat_rsf_vif.csv",
        "st_hotspot_metrics.csv",
        "trap_prospective.csv",
        "forecast_backtest_summary.csv",
        "pop_structure_sex_ratio_by_year.csv",
        "behavior_glm_daily.csv",
        "anomaly_report.csv",
        "target_coverage_matrix.csv",
        "spatial_temporal_cv.csv",
        "district_summary.csv",
        "regression_metrics.csv",
        "leakage_audit.json",
    ]:
        path = TABLES / name
        if path.exists():
            st.markdown(f"#### `{name}`")
            if path.suffix == ".json":
                st.json(json.loads(path.read_text(encoding="utf-8")))
            else:
                st.dataframe(pd.read_csv(path), use_container_width=True)


def _page_explorer(df: pd.DataFrame, t: TFn) -> None:
    st.subheader(t("ex.subheader"))
    view = df
    c1, c2, c3 = st.columns(3)
    if "district" in df.columns:
        districts = c1.multiselect(t("ex.district"), sorted(df["district"].dropna().unique().tolist()))
        if districts:
            view = view[view["district"].isin(districts)]
    if "year" in df.columns:
        years = c2.multiselect(t("ex.year"), sorted(df["year"].dropna().unique().tolist()))
        if years:
            view = view[view["year"].isin(years)]
    if "sex" in df.columns:
        sexes = c3.multiselect(t("ex.sex"), sorted(df["sex"].dropna().unique().tolist()))
        if sexes:
            view = view[view["sex"].isin(sexes)]
    st.caption(t("ex.showing", n=len(view), total=len(df)))
    cols = [
        c
        for c in [
            "capture_date",
            "district",
            "address",
            "sex",
            "weight_kg",
            "body_length_cm",
            "lat",
            "lon",
            "dist_water_m",
            "dist_forest_m",
            "dist_farm_m",
            "ndvi",
            "habitat_suitability",
            "mesh_key",
            "season",
            "year",
        ]
        if c in view.columns
    ]
    st.dataframe(view[cols].head(1000), use_container_width=True)
    st.download_button(
        t("ex.filtered"),
        view.to_csv(index=False).encode("utf-8-sig"),
        "captures_filtered.csv",
        "text/csv",
    )
    st.download_button(
        t("ex.full"),
        df.to_csv(index=False).encode("utf-8-sig"),
        "captures_enriched.csv",
        "text/csv",
    )


def _gate() -> None:
    """Optional password. Set DSS_PASSWORD in the host secrets to lock a public URL."""
    pw = os.environ.get("DSS_PASSWORD", "").strip()
    if not pw:
        try:
            pw = str(st.secrets.get("DSS_PASSWORD", "")).strip()
        except Exception:
            pw = ""
    if not pw or st.session_state.get("dss_ok"):
        return
    st.markdown("**太田市アライグマ DSS / Ota raccoon DSS**")
    entered = st.text_input("Password", type="password")
    if entered and entered == pw:
        st.session_state["dss_ok"] = True
        st.rerun()
    if entered:
        st.error("Incorrect password")
    st.stop()


def run_dashboard(enriched_path: str | None = None) -> None:
    st.set_page_config(page_title="Raccoon Capture DSS", layout="wide")
    _gate()
    lang_choice = st.sidebar.radio("Language / 言語", ["English", "日本語"], index=0)
    lang = "ja" if lang_choice == "日本語" else "en"
    t = translator(lang)
    st.title(t("app.title"))
    st.caption(t("app.caption"))

    path = Path(enriched_path) if enriched_path else DEFAULT_ENRICHED
    if not path.exists():
        # Windows path casing fallback
        alt = ROOT / "Data" / "enriched" / "captures_enriched.parquet"
        path = alt if alt.exists() else path
    if not path.exists():
        st.error(t("missing.enriched"))
        st.stop()

    df = _load_df(path)
    page_keys = [
        "page.decision",
        "page.overview",
        "page.insights",
        "page.heatmap",
        "page.temporal",
        "page.behavior",
        "page.spatial",
        "page.drivers",
        "page.forecast",
        "page.stats",
        "page.explorer",
    ]
    labels = [t(k) for k in page_keys]
    page = st.sidebar.radio(t("nav.page"), labels)
    st.sidebar.markdown("---")
    st.sidebar.write(f"{t('sidebar.records')}: **{len(df)}**")
    st.sidebar.write(f"{t('sidebar.data')}: `{path.as_posix()}`")

    dispatch = {
        t("page.decision"): lambda: _page_decision_support(df, t),
        t("page.overview"): lambda: _page_overview(df, t),
        t("page.insights"): lambda: _page_insights(df, t),
        t("page.heatmap"): lambda: _page_heatmap(t),
        t("page.temporal"): lambda: _page_temporal(df, t),
        t("page.behavior"): lambda: _page_behavior(df, t),
        t("page.spatial"): lambda: _page_spatial(df, t),
        t("page.drivers"): lambda: _page_drivers(df, t),
        t("page.forecast"): lambda: _page_forecast_traps(t),
        t("page.stats"): lambda: _page_statistics(t),
        t("page.explorer"): lambda: _page_explorer(df, t),
    }
    dispatch.get(page, lambda: _page_overview(df, t))()


def main() -> None:
    run_dashboard()


if __name__ == "__main__":
    main()
