"""Professional research insights: trends, behavior, location, time, weather, outlook.

Produces tables, figures, and a narrative Markdown brief from the enriched capture set.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.insights")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ensure_datetime(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "capture_date" in out.columns:
        out["capture_date"] = pd.to_datetime(out["capture_date"], errors="coerce")
    if "year" not in out.columns and "capture_date" in out.columns:
        out["year"] = out["capture_date"].dt.year
    if "month" not in out.columns and "capture_date" in out.columns:
        out["month"] = out["capture_date"].dt.month
    if "dayofweek" not in out.columns and "capture_date" in out.columns:
        out["dayofweek"] = out["capture_date"].dt.dayofweek
    return out


def _safe_corr(a: pd.Series, b: pd.Series) -> float | None:
    x = pd.to_numeric(a, errors="coerce")
    y = pd.to_numeric(b, errors="coerce")
    mask = x.notna() & y.notna()
    if mask.sum() < 10:
        return None
    return float(x[mask].corr(y[mask]))


def _lin_slope(y: pd.Series) -> dict[str, float]:
    """OLS slope of y against 0..n-1 index (captures/month trend)."""
    from scipy import stats

    vals = pd.to_numeric(y, errors="coerce").dropna()
    if len(vals) < 4:
        return {"slope": float("nan"), "pvalue": float("nan"), "rvalue": float("nan")}
    x = np.arange(len(vals), dtype=float)
    res = stats.linregress(x, vals.to_numpy(dtype=float))
    return {
        "slope": float(res.slope),
        "pvalue": float(res.pvalue),
        "rvalue": float(res.rvalue),
    }


def _md_table(df: pd.DataFrame, max_rows: int = 20) -> str:
    if df is None or len(df) == 0:
        return "_none_"
    try:
        return df.head(max_rows).to_markdown(index=False)
    except Exception:  # noqa: BLE001
        return "```\n" + df.head(max_rows).to_string(index=False) + "\n```"


# ---------------------------------------------------------------------------
# Core analyses
# ---------------------------------------------------------------------------


def analyze_temporal_trends(df: pd.DataFrame) -> dict[str, Any]:
    """Monthly / seasonal / YoY capture intensity trends."""
    data = _ensure_datetime(df).dropna(subset=["capture_date"])
    monthly = (
        data.set_index("capture_date")
        .resample("MS")
        .size()
        .rename("captures")
        .to_frame()
    )
    monthly["year"] = monthly.index.year
    monthly["month"] = monthly.index.month
    monthly["mom_pct"] = monthly["captures"].pct_change() * 100
    monthly["yoy_pct"] = monthly["captures"].pct_change(12) * 100

    seasonal = (
        monthly.groupby("month")["captures"]
        .agg(["mean", "std", "count"])
        .reset_index()
        .rename(columns={"mean": "avg_captures", "std": "std_captures", "count": "n_years"})
    )
    peak_month = int(seasonal.loc[seasonal["avg_captures"].idxmax(), "month"]) if len(seasonal) else None
    trough_month = int(seasonal.loc[seasonal["avg_captures"].idxmin(), "month"]) if len(seasonal) else None

    annual = (
        data.groupby("year")
        .size()
        .rename("captures")
        .reset_index()
    )
    trend = _lin_slope(monthly["captures"])

    # Recent 90d vs prior 90d
    last = data["capture_date"].max()
    recent = data[data["capture_date"] >= last - pd.Timedelta(days=90)]
    prior = data[
        (data["capture_date"] >= last - pd.Timedelta(days=180))
        & (data["capture_date"] < last - pd.Timedelta(days=90))
    ]
    recent_rate = len(recent) / 90.0
    prior_rate = len(prior) / 90.0 if len(prior) else float("nan")

    return {
        "monthly": monthly.reset_index(),
        "seasonal": seasonal,
        "annual": annual,
        "trend_slope_per_month": trend["slope"],
        "trend_pvalue": trend["pvalue"],
        "trend_r": trend["rvalue"],
        "peak_month": peak_month,
        "trough_month": trough_month,
        "recent_90d_captures": int(len(recent)),
        "recent_90d_daily_rate": float(recent_rate),
        "prior_90d_daily_rate": float(prior_rate),
        "recent_vs_prior_pct": float(
            (recent_rate - prior_rate) / (prior_rate + 1e-9) * 100
        )
        if np.isfinite(prior_rate) and prior_rate > 0
        else float("nan"),
        "date_min": str(data["capture_date"].min().date()),
        "date_max": str(data["capture_date"].max().date()),
        "n_records": int(len(data)),
    }


def analyze_time_of_day(df: pd.DataFrame) -> dict[str, Any]:
    """When captures occur — hour, TOD bins, weekday, relation to sunset."""
    data = _ensure_datetime(df)
    out: dict[str, Any] = {}

    if "capture_hour" in data.columns:
        hours = pd.to_numeric(data["capture_hour"], errors="coerce").dropna()
        hour_counts = (
            hours.round()
            .astype(int)
            .clip(0, 23)
            .value_counts()
            .sort_index()
            .rename_axis("hour")
            .reset_index(name="captures")
        )
        out["hour_counts"] = hour_counts
        out["peak_hour"] = int(hour_counts.loc[hour_counts["captures"].idxmax(), "hour"]) if len(hour_counts) else None
        out["median_hour"] = float(hours.median()) if len(hours) else None

    tod_cols = [c for c in ["tod_morning", "tod_afternoon", "tod_evening", "tod_night"] if c in data.columns]
    if tod_cols:
        shares = {c.replace("tod_", ""): float(data[c].mean()) for c in tod_cols}
        out["tod_shares"] = shares
        out["dominant_tod"] = max(shares, key=shares.get) if shares else None

    if "dayofweek" in data.columns:
        dow = data["dayofweek"].value_counts().sort_index()
        labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        out["weekday_counts"] = pd.DataFrame(
            {
                "dayofweek": dow.index.astype(int),
                "day": [labels[i] if 0 <= i < 7 else str(i) for i in dow.index.astype(int)],
                "captures": dow.values,
            }
        )
        out["weekend_share"] = float(data["weekend"].mean()) if "weekend" in data.columns else None

    peak = out.get("peak_hour")
    weekend = out.get("weekend_share")
    # Morning weekday peak → cage-check clock, not animal activity.
    if peak is not None and 5 <= int(peak) <= 16:
        out["timestamp_role"] = "cage_check"
    else:
        out["timestamp_role"] = "unknown"

    if "hours_after_sunset" in data.columns:
        has = pd.to_numeric(data["hours_after_sunset"], errors="coerce")
        nightish = (has >= 0) & (has <= 6)
        out["share_within_6h_after_sunset"] = float(nightish.mean()) if has.notna().any() else None
        out["median_hours_after_sunset"] = float(has.median()) if has.notna().any() else None
        # Only treat as nocturnal if evening/night captures, not morning ops.
        out["nocturnal_claim_valid"] = bool(
            out.get("timestamp_role") != "cage_check"
            and out.get("share_within_6h_after_sunset") is not None
            and out["share_within_6h_after_sunset"] >= 0.4
            and peak is not None
            and int(peak) >= 17
        )
    if weekend is not None:
        out["effort_weekday_only"] = bool(weekend < 0.02)

    return out


def analyze_weather_links(df: pd.DataFrame) -> dict[str, Any]:
    """Weather vs capture intensity and biometric condition.

    Interprets associations as *activity / detectability proxies* (e.g. foraging
    outdoors), not causal proof that temperature forces animals out.
    """
    data = _ensure_datetime(df)
    weather_cols = [
        c
        for c in [
            "temperature_2m",
            "precipitation",
            "relative_humidity_2m",
            "wind_speed_10m",
            "cloud_cover",
            "snowfall",
            "moon_illumination",
        ]
        if c in data.columns
    ]
    out: dict[str, Any] = {"available_weather": weather_cols}

    # Daily capture counts joined to mean weather that day
    if "capture_date" in data.columns and weather_cols:
        tmp = data.dropna(subset=["capture_date"]).copy()
        tmp["day"] = tmp["capture_date"].dt.floor("D")
        aggs: dict[str, tuple[str, str]] = {c: (c, "mean") for c in weather_cols}
        daily = tmp.groupby("day").agg(**aggs)
        daily["captures"] = tmp.groupby("day").size()
        daily = daily.reset_index()

        corrs = {
            c: _safe_corr(daily["captures"], daily[c])
            for c in weather_cols
            if c in daily.columns
        }
        out["daily_weather_capture_corr"] = corrs
        out["daily"] = daily

        # Ranked correlation table for reporting / dashboard
        corr_rows = [
            {"variable": k, "pearson_r": v, "abs_r": abs(v) if v is not None else None}
            for k, v in corrs.items()
            if v is not None
        ]
        out["weather_corr_table"] = (
            pd.DataFrame(corr_rows).sort_values("abs_r", ascending=False)
            if corr_rows
            else pd.DataFrame()
        )

        if "temperature_2m" in daily.columns:
            bins = pd.cut(
                daily["temperature_2m"],
                bins=[-50, 5, 10, 15, 20, 25, 50],
                labels=["<=5C", "5-10", "10-15", "15-20", "20-25", ">25C"],
            )
            temp_tbl = (
                daily.groupby(bins, observed=False)["captures"]
                .agg(avg_daily_captures="mean", total="sum", n_days="count")
                .reset_index()
            )
            # First column is the cut bin
            temp_tbl = temp_tbl.rename(columns={temp_tbl.columns[0]: "temp_bin"})
            out["captures_by_temp_bin"] = temp_tbl

            # Cold / mild / warm regime comparison (foraging-activity narrative)
            t = pd.to_numeric(daily["temperature_2m"], errors="coerce")
            cold = daily.loc[t <= 10, "captures"]
            mild = daily.loc[(t > 10) & (t <= 20), "captures"]
            warm = daily.loc[t > 20, "captures"]
            out["temp_regime"] = {
                "cold_le_10C": {
                    "n_days": int(cold.notna().sum()),
                    "avg_captures": float(cold.mean()) if len(cold) else None,
                },
                "mild_10_20C": {
                    "n_days": int(mild.notna().sum()),
                    "avg_captures": float(mild.mean()) if len(mild) else None,
                },
                "warm_gt_20C": {
                    "n_days": int(warm.notna().sum()),
                    "avg_captures": float(warm.mean()) if len(warm) else None,
                },
            }
            # Peak activity bin
            if len(temp_tbl) and temp_tbl["avg_daily_captures"].notna().any():
                peak = temp_tbl.loc[temp_tbl["avg_daily_captures"].idxmax()]
                trough = temp_tbl.loc[temp_tbl["avg_daily_captures"].idxmin()]
                out["temp_peak_bin"] = str(peak["temp_bin"])
                out["temp_peak_avg"] = float(peak["avg_daily_captures"])
                out["temp_trough_bin"] = str(trough["temp_bin"])
                out["temp_trough_avg"] = float(trough["avg_daily_captures"])

            # Within-month residual correlation (reduces pure seasonality confounding)
            if "day" in daily.columns:
                d2 = daily.copy()
                d2["month"] = pd.to_datetime(d2["day"]).dt.month
                resid_capt = d2.groupby("month")["captures"].transform(lambda s: s - s.mean())
                resid_temp = d2.groupby("month")["temperature_2m"].transform(lambda s: s - s.mean())
                out["temp_capture_corr_within_month"] = _safe_corr(resid_capt, resid_temp)

        if "precipitation" in daily.columns:
            wet = daily["precipitation"] >= 1.0
            out["avg_captures_wet_days"] = (
                float(daily.loc[wet, "captures"].mean()) if wet.any() else None
            )
            out["avg_captures_dry_days"] = (
                float(daily.loc[~wet, "captures"].mean()) if (~wet).any() else None
            )
            # Heavy rain day threshold
            heavy = daily["precipitation"] >= 5.0
            out["avg_captures_heavy_rain_days"] = (
                float(daily.loc[heavy, "captures"].mean()) if heavy.any() else None
            )

        if "snowfall" in daily.columns:
            snow = daily["snowfall"] > 0
            out["avg_captures_snow_days"] = (
                float(daily.loc[snow, "captures"].mean()) if snow.any() else None
            )
            out["avg_captures_no_snow_days"] = (
                float(daily.loc[~snow, "captures"].mean()) if (~snow).any() else None
            )

    # Event-level: biometric vs weather
    bio_weather = {}
    for bio in ["weight_kg", "body_length_cm", "bci_residual"]:
        if bio not in data.columns:
            continue
        bio_weather[bio] = {
            c: _safe_corr(data[bio], data[c]) for c in weather_cols if c in data.columns
        }
    out["biometric_weather_corr"] = bio_weather

    # Event-level: on colder captures, are animals closer to farm/water (food edges)?
    landscape_weather_rows = []
    if "temperature_2m" in data.columns:
        temp = pd.to_numeric(data["temperature_2m"], errors="coerce")
        for land in ["dist_farm_m", "dist_water_m", "dist_forest_m", "dist_city_center_m", "habitat_suitability"]:
            if land not in data.columns:
                continue
            r = _safe_corr(temp, data[land])
            if r is not None:
                landscape_weather_rows.append(
                    {"weather": "temperature_2m", "landscape": land, "pearson_r": r}
                )
        # Cold vs warm capture locations
        cold_mask = temp <= 10
        warm_mask = temp > 20
        regime_rows = []
        for land in ["dist_farm_m", "dist_water_m", "dist_forest_m"]:
            if land not in data.columns:
                continue
            s = pd.to_numeric(data[land], errors="coerce")
            regime_rows.append(
                {
                    "landscape": land,
                    "median_cold_le_10C": float(s[cold_mask].median()) if cold_mask.any() else None,
                    "median_warm_gt_20C": float(s[warm_mask].median()) if warm_mask.any() else None,
                    "n_cold": int((cold_mask & s.notna()).sum()),
                    "n_warm": int((warm_mask & s.notna()).sum()),
                }
            )
        out["landscape_by_temp_regime"] = pd.DataFrame(regime_rows)
    out["landscape_weather_corr"] = pd.DataFrame(landscape_weather_rows)

    # Human-readable foraging / outdoor-activity interpretations
    out["behavior_interpretations"] = _interpret_weather_foraging(out)

    if "wet_period" in data.columns:
        out["share_wet_period"] = float(pd.to_numeric(data["wet_period"], errors="coerce").mean())
    if "dry_period" in data.columns:
        out["share_dry_period"] = float(pd.to_numeric(data["dry_period"], errors="coerce").mean())

    return out


def _interpret_weather_foraging(weather: dict[str, Any]) -> list[str]:
    """Turn weather correlations into plain-language activity / foraging insights."""
    notes: list[str] = []
    corrs = weather.get("daily_weather_capture_corr") or {}
    temp_r = corrs.get("temperature_2m")
    precip_r = corrs.get("precipitation")
    snow_r = corrs.get("snowfall")
    wind_r = corrs.get("wind_speed_10m")
    moon_r = corrs.get("moon_illumination")

    regime = weather.get("temp_regime") or {}
    cold = (regime.get("cold_le_10C") or {}).get("avg_captures")
    mild = (regime.get("mild_10_20C") or {}).get("avg_captures")
    warm = (regime.get("warm_gt_20C") or {}).get("avg_captures")

    if temp_r is not None and np.isfinite(temp_r):
        if temp_r >= 0.15:
            notes.append(
                f"Warmer days coincide with more captures (r={temp_r:+.2f}): "
                "consistent with higher outdoor foraging / movement when temperatures rise "
                "(or with higher human trap-check effort in mild weather)."
            )
        elif temp_r <= -0.15:
            notes.append(
                f"Colder days coincide with more captures (r={temp_r:+.2f}): "
                "possible cold-driven food seeking (e.g. anthropogenic / farm edges) "
                "or easier trapping when animals increase ranging."
            )
        else:
            notes.append(
                f"Temperature–capture link is weak overall (r={temp_r:+.2f}); "
                "check temperature bins — activity may peak in a mid-range rather than linearly."
            )

    if (
        cold is not None
        and warm is not None
        and np.isfinite(cold)
        and np.isfinite(warm)
        and warm > 0
    ):
        ratio = warm / cold if cold > 0 else float("nan")
        if np.isfinite(ratio) and ratio >= 1.15:
            notes.append(
                f"Warm days (>20°C) average {warm:.2f} captures vs cold days (≤10°C) {cold:.2f} "
                f"({ratio:.2f}×): raccoons (or trapping success) appear more active in warmer conditions."
            )
        elif np.isfinite(ratio) and ratio <= 0.85:
            notes.append(
                f"Cold days (≤10°C) average {cold:.2f} captures vs warm days (>20°C) {warm:.2f}: "
                "elevated cold-season capture intensity may reflect food-stress ranging."
            )
        if mild is not None and np.isfinite(mild):
            notes.append(
                f"Mild days (10–20°C) average {mild:.2f} captures/day "
                f"(cold {cold:.2f}, warm {warm:.2f})."
            )

    peak_bin = weather.get("temp_peak_bin")
    trough_bin = weather.get("temp_trough_bin")
    if peak_bin and trough_bin:
        notes.append(
            f"Highest average daily captures in temperature bin **{peak_bin}** "
            f"({weather.get('temp_peak_avg'):.2f}/day); lowest in **{trough_bin}** "
            f"({weather.get('temp_trough_avg'):.2f}/day)."
        )

    within = weather.get("temp_capture_corr_within_month")
    if within is not None and np.isfinite(within):
        if abs(within) >= 0.1:
            notes.append(
                f"After removing month means, temperature still correlates with daily captures "
                f"(within-month r={within:+.2f}) — not only a summer-vs-winter artifact."
            )
        else:
            notes.append(
                f"Within-month temperature residual correlation is weak (r={within:+.2f}): "
                "much of the raw temp effect may be seasonal phenology rather than day-to-day weather."
            )

    if precip_r is not None and np.isfinite(precip_r):
        wet = weather.get("avg_captures_wet_days")
        dry = weather.get("avg_captures_dry_days")
        if wet is not None and dry is not None:
            direction = "more" if wet >= dry else "fewer"
            notes.append(
                f"Wet days (≥1 mm) have {direction} captures than dry days "
                f"({wet:.2f} vs {dry:.2f}; precip↔captures r={precip_r:+.2f}). "
                "Rain can suppress movement or reduce trap checks."
            )

    if snow_r is not None and np.isfinite(snow_r) and abs(snow_r) >= 0.05:
        notes.append(
            f"Snowfall↔captures r={snow_r:+.2f}: snow cover often reduces foraging efficiency "
            "and can concentrate animals near reliable food sources."
        )

    if wind_r is not None and np.isfinite(wind_r) and abs(wind_r) >= 0.1:
        notes.append(
            f"Wind speed↔captures r={wind_r:+.2f}: strong wind may reduce outdoor activity or scent-based foraging."
        )

    if moon_r is not None and np.isfinite(moon_r) and abs(moon_r) >= 0.1:
        notes.append(
            f"Moon illumination↔captures r={moon_r:+.2f}: brighter nights can change nocturnal movement/risk."
        )

    # Landscape under cold vs warm — food-edge hypothesis
    land_reg = weather.get("landscape_by_temp_regime")
    if isinstance(land_reg, pd.DataFrame) and len(land_reg):
        for _, row in land_reg.iterrows():
            land = row.get("landscape")
            mc = row.get("median_cold_le_10C")
            mw = row.get("median_warm_gt_20C")
            if mc is None or mw is None or not np.isfinite(mc) or not np.isfinite(mw) or mw == 0:
                continue
            if land == "dist_farm_m" and mc < mw * 0.85:
                notes.append(
                    f"On cold days (≤10°C), captures are closer to farmland "
                    f"(median {mc:.0f} m vs {mw:.0f} m on warm days) — "
                    "suggests cold-weather reliance on agricultural / anthropogenic food edges."
                )
            if land == "dist_water_m" and mc < mw * 0.85:
                notes.append(
                    f"On cold days, captures sit nearer waterways "
                    f"(median {mc:.0f} m vs {mw:.0f} m warm) — riparian corridors as winter forage routes."
                )

    bio = weather.get("biometric_weather_corr") or {}
    w_temp = (bio.get("weight_kg") or {}).get("temperature_2m")
    if w_temp is not None and np.isfinite(w_temp) and abs(w_temp) >= 0.15:
        if w_temp < 0:
            notes.append(
                f"Heavier animals associate with colder capture days (weight↔temp r={w_temp:+.2f}): "
                "may reflect winter condition, adult bias, or seasonal demography — not just activity."
            )
        else:
            notes.append(
                f"Heavier animals associate with warmer capture days (weight↔temp r={w_temp:+.2f})."
            )

    if not notes:
        notes.append("Insufficient weather coverage to form foraging-activity interpretations.")
    notes.append(
        "Caveat: capture counts mix animal activity with trap placement and check effort; "
        "treat weather links as hypotheses for field validation."
    )
    return notes


def analyze_location(df: pd.DataFrame) -> dict[str, Any]:
    """Spatial concentration, water proximity, hotspot structure."""
    data = _ensure_datetime(df)
    out: dict[str, Any] = {}

    if "district" in data.columns:
        dist = (
            data["district"]
            .fillna("(unknown)")
            .astype(str)
            .value_counts()
            .rename_axis("district")
            .reset_index(name="captures")
        )
        dist["share"] = dist["captures"] / dist["captures"].sum()
        dist["cum_share"] = dist["share"].cumsum()
        out["district_rank"] = dist
        out["district_hhi"] = float((dist["share"] ** 2).sum())
        top3 = dist.head(3)
        out["top3_districts"] = top3["district"].tolist()
        out["top3_share"] = float(top3["share"].sum())

    if "dist_water_m" in data.columns:
        w = pd.to_numeric(data["dist_water_m"], errors="coerce")
        out["dist_water_summary"] = {
            "n": int(w.notna().sum()),
            "median_m": float(w.median()) if w.notna().any() else None,
            "mean_m": float(w.mean()) if w.notna().any() else None,
            "p25_m": float(w.quantile(0.25)) if w.notna().any() else None,
            "p75_m": float(w.quantile(0.75)) if w.notna().any() else None,
            "share_within_100m": float((w <= 100).mean()) if w.notna().any() else None,
            "share_within_200m": float((w <= 200).mean()) if w.notna().any() else None,
            "share_within_500m": float((w <= 500).mean()) if w.notna().any() else None,
        }
        if "nearest_waterway_type" in data.columns:
            out["waterway_type_counts"] = (
                data["nearest_waterway_type"]
                .fillna("(none)")
                .value_counts()
                .rename_axis("waterway_type")
                .reset_index(name="captures")
            )

    # Forest / farmland / NDVI / habitat (new ecological schema)
    for col, key, thresholds in [
        ("dist_forest_m", "dist_forest_summary", [200, 500, 1000]),
        ("dist_farm_m", "dist_farm_summary", [50, 100, 200]),
    ]:
        if col not in data.columns:
            continue
        s = pd.to_numeric(data[col], errors="coerce")
        summary: dict[str, Any] = {
            "n": int(s.notna().sum()),
            "median_m": float(s.median()) if s.notna().any() else None,
            "mean_m": float(s.mean()) if s.notna().any() else None,
        }
        for thr in thresholds:
            summary[f"share_within_{thr}m"] = (
                float((s <= thr).mean()) if s.notna().any() else None
            )
        out[key] = summary

    if "ndvi" in data.columns:
        n = pd.to_numeric(data["ndvi"], errors="coerce")
        out["ndvi_summary"] = {
            "n": int(n.notna().sum()),
            "coverage": float(n.notna().mean()),
            "median": float(n.median()) if n.notna().any() else None,
            "mean": float(n.mean()) if n.notna().any() else None,
            "p25": float(n.quantile(0.25)) if n.notna().any() else None,
            "p75": float(n.quantile(0.75)) if n.notna().any() else None,
            "share_high_gt_0_4": float((n > 0.4).mean()) if n.notna().any() else None,
            "share_low_lt_0_2": float((n < 0.2).mean()) if n.notna().any() else None,
        }
        # NDVI vs biometrics / water distance
        out["ndvi_corr"] = {
            c: _safe_corr(n, data[c])
            for c in ["weight_kg", "body_length_cm", "dist_water_m", "dist_forest_m", "dist_farm_m", "habitat_suitability"]
            if c in data.columns
        }

    if "habitat_suitability" in data.columns:
        hs = pd.to_numeric(data["habitat_suitability"], errors="coerce")
        out["habitat_suitability_median"] = float(hs.median()) if hs.notna().any() else None
        out["habitat_suitability_mean"] = float(hs.mean()) if hs.notna().any() else None
        out["habitat_suitability_p90"] = float(hs.quantile(0.9)) if hs.notna().any() else None
        # Top habitat captures for ops targeting
        if {"lat", "lon"}.issubset(data.columns) and hs.notna().any():
            top = data.assign(_hs=hs).dropna(subset=["_hs", "lat", "lon"]).nlargest(10, "_hs")
            out["top_habitat_sites"] = top[
                [c for c in ["district", "address", "capture_date", "lat", "lon", "dist_water_m", "dist_forest_m", "dist_farm_m", "ndvi", "habitat_suitability"] if c in top.columns]
            ].reset_index(drop=True)

    if "nearest_forest_type" in data.columns:
        out["forest_type_counts"] = (
            data["nearest_forest_type"].fillna("(none)").value_counts()
            .rename_axis("forest_type").reset_index(name="captures")
        )
    if "nearest_farm_type" in data.columns:
        out["farm_type_counts"] = (
            data["nearest_farm_type"].fillna("(none)").value_counts()
            .rename_axis("farm_type").reset_index(name="captures")
        )

    if "hotspot" in data.columns:
        out["hotspot_share"] = float(pd.to_numeric(data["hotspot"], errors="coerce").mean())
    if "coldspot" in data.columns:
        out["coldspot_share"] = float(pd.to_numeric(data["coldspot"], errors="coerce").mean())

    if {"lat", "lon"}.issubset(data.columns):
        geo = data.dropna(subset=["lat", "lon"])
        out["geocode_coverage"] = float(len(geo) / max(len(data), 1))
        if len(geo):
            out["lat_lon_bbox"] = {
                "lat_min": float(geo["lat"].min()),
                "lat_max": float(geo["lat"].max()),
                "lon_min": float(geo["lon"].min()),
                "lon_max": float(geo["lon"].max()),
            }

    return out


def analyze_district_drivers(df: pd.DataFrame) -> dict[str, Any]:
    """Why some districts have more captures — landscape / buffer characteristics.

    Associational only. Uses district_* aggregates and mean point/buffer features
    per district vs capture counts (Spearman).
    """
    from scipy import stats

    data = _ensure_datetime(df)
    out: dict[str, Any] = {}
    if "district" not in data.columns:
        return out

    district_feat = [
        c
        for c in [
            "district_area_km2",
            "district_n_rivers",
            "district_river_length_m",
            "district_forest_pct",
            "district_farm_pct",
            "district_urban_pct",
            "district_water_pct",
            "district_forest_n_patches",
            "district_forest_edge_density",
            "district_forest_lpi",
            "district_elevation_mean_m",
            "district_building_density_proxy",
            "district_n_capture_sites",
        ]
        if c in data.columns
    ]
    point_feat = [
        c
        for c in [
            "dist_water_m",
            "dist_forest_m",
            "dist_farm_m",
            "ndvi",
            "ndvi_buf_500m_mean",
            "ndvi_buf_1000m_mean",
            "elevation_m",
            "habitat_suitability",
            "buf_500m_forest_pct",
            "buf_500m_farm_pct",
            "buf_500m_urban_pct",
            "buf_500m_water_pct",
            "buf_500m_shannon",
            "buf_500m_forest_edge_density",
            "buf_1000m_farm_pct",
            "buf_1000m_urban_pct",
            "buf_1000m_forest_pct",
        ]
        if c in data.columns
    ]

    base = (
        data.groupby("district", dropna=False)
        .size()
        .rename("n_captures")
        .reset_index()
    )
    if district_feat:
        base = base.merge(
            data.groupby("district", dropna=False)[district_feat].mean().reset_index(),
            on="district",
            how="left",
        )
    if point_feat:
        pmeans = data.groupby("district", dropna=False)[point_feat].mean().reset_index()
        pmeans = pmeans.rename(columns={c: f"mean_{c}" for c in point_feat})
        base = base.merge(pmeans, on="district", how="left")
    base["capture_share"] = base["n_captures"] / base["n_captures"].sum()
    base = base.sort_values("n_captures", ascending=False).reset_index(drop=True)
    base["rank"] = np.arange(1, len(base) + 1)
    out["district_profile"] = base

    y = base["n_captures"]
    corr_rows = []
    skip = {"district", "n_captures", "capture_share", "rank"}
    for col in base.columns:
        if col in skip:
            continue
        x = pd.to_numeric(base[col], errors="coerce")
        mask = x.notna() & y.notna()
        if int(mask.sum()) < 8:
            continue
        r, p = stats.pearsonr(x[mask], y[mask])
        rho, p_s = stats.spearmanr(x[mask], y[mask])
        corr_rows.append(
            {
                "feature": col,
                "pearson_r": float(r),
                "pearson_p": float(p),
                "spearman_rho": float(rho),
                "spearman_p": float(p_s),
                "n_districts": int(mask.sum()),
            }
        )
    corr = pd.DataFrame(corr_rows)
    if len(corr):
        corr = corr.assign(abs_rho=corr["spearman_rho"].abs()).sort_values(
            "abs_rho", ascending=False
        ).drop(columns=["abs_rho"])
    out["correlations"] = corr

    top_n = min(10, max(3, len(base) // 4))
    top = base.head(top_n)
    bottom = base.tail(top_n)
    contrast_rows = []
    for col in base.columns:
        if col in skip or not pd.api.types.is_numeric_dtype(base[col]):
            continue
        t = pd.to_numeric(top[col], errors="coerce")
        b = pd.to_numeric(bottom[col], errors="coerce")
        if t.notna().sum() < 3 or b.notna().sum() < 3:
            continue
        contrast_rows.append(
            {
                "feature": col,
                "top_mean": float(t.mean()),
                "bottom_mean": float(b.mean()),
                "top_minus_bottom": float(t.mean() - b.mean()),
            }
        )
    contrast = pd.DataFrame(contrast_rows)
    if len(contrast):
        contrast = contrast.assign(abs_d=contrast["top_minus_bottom"].abs()).sort_values(
            "abs_d", ascending=False
        ).drop(columns=["abs_d"])
    out["top_vs_bottom"] = contrast
    out["top_n"] = top_n

    # Short takeaways for briefing / dashboard
    # Exclude mechanical correlates of capture count (hull size / unique sites)
    mechanical = {
        "district_area_km2",
        "district_n_capture_sites",
    }
    takeaways: list[str] = []
    if len(base):
        t5 = base.head(5)
        takeaways.append(
            "Highest-capture districts: "
            + ", ".join(f"{r.district} ({int(r.n_captures)})" for r in t5.itertuples())
        )
    if len(corr):
        land = corr[~corr["feature"].isin(mechanical)]
        pos = land[land["spearman_rho"] > 0].head(5)
        neg = land[land["spearman_rho"] < 0].head(4)
        if len(pos):
            takeaways.append(
                "Landscape traits linked to more captures: "
                + ", ".join(
                    f"{r.feature} (ρ={r.spearman_rho:.2f})" for r in pos.itertuples()
                )
            )
        if len(neg):
            takeaways.append(
                "Traits linked to fewer captures (or hotter when lower): "
                + ", ".join(
                    f"{r.feature} (ρ={r.spearman_rho:.2f})" for r in neg.itertuples()
                )
            )
        takeaways.append(
            "Note: district_area_km2 / district_n_capture_sites also correlate strongly "
            "but partly reflect larger capture footprints (mechanical), not ecology alone."
        )
    takeaways.append(
        "Caveat: associations only — trap effort, reporting, and geocode centroid collapse "
        "can inflate shared landscape values within a district."
    )
    out["takeaways"] = takeaways

    # Markdown report fragment
    lines = [
        "# Why do some districts have more captures?",
        "",
        "Associational analysis of district landscape / buffer characteristics vs capture counts.",
        "",
    ]
    for t in takeaways:
        lines.append(f"- {t}")
    lines += ["", "## Strongest Spearman links", ""]
    if len(corr):
        for _, r in corr.head(15).iterrows():
            direction = "↑ feature → ↑ captures" if r["spearman_rho"] > 0 else "↑ feature → ↓ captures"
            lines.append(
                f"- `{r['feature']}`: ρ={r['spearman_rho']:.2f} (p={r['spearman_p']:.3g}) — {direction}"
            )
    lines += ["", "## Top vs bottom district means", ""]
    if len(contrast):
        for _, r in contrast.head(12).iterrows():
            lines.append(
                f"- `{r['feature']}`: top={r['top_mean']:.2f}, bottom={r['bottom_mean']:.2f}, "
                f"Δ={r['top_minus_bottom']:+.2f}"
            )
    out["report_md"] = "\n".join(lines)
    return out


def analyze_behavior_biometrics(df: pd.DataFrame) -> dict[str, Any]:
    """Sex structure, body condition, age-class signals over time."""
    data = _ensure_datetime(df)
    out: dict[str, Any] = {}

    if "sex" in data.columns:
        sex_counts = data["sex"].value_counts(dropna=False)
        out["sex_counts"] = sex_counts.to_dict()
        known = data["sex"].isin(["male", "female"])
        if known.any():
            out["male_share"] = float((data.loc[known, "sex"] == "male").mean())
            # Monthly sex ratio
            if "capture_date" in data.columns:
                m = data.loc[known].copy()
                m["month_key"] = m["capture_date"].dt.to_period("M").astype(str)
                ratio = (
                    m.groupby("month_key")["sex"]
                    .apply(lambda s: (s == "male").mean())
                    .rename("male_share")
                    .reset_index()
                )
                out["monthly_male_share"] = ratio

    for col in ["weight_kg", "body_length_cm", "bci_residual"]:
        if col in data.columns:
            s = pd.to_numeric(data[col], errors="coerce")
            out[f"{col}_summary"] = {
                "median": float(s.median()) if s.notna().any() else None,
                "mean": float(s.mean()) if s.notna().any() else None,
                "std": float(s.std()) if s.notna().any() else None,
            }

    if "season" in data.columns and "weight_kg" in data.columns:
        out["weight_by_season"] = (
            data.groupby("season")["weight_kg"]
            .agg(["median", "mean", "count"])
            .reset_index()
        )

    if "age_class" in data.columns:
        out["age_class_counts"] = data["age_class"].value_counts(dropna=False).to_dict()

    if "anomaly_iforest" in data.columns:
        out["anomaly_share"] = float(pd.to_numeric(data["anomaly_iforest"], errors="coerce").mean())

    # Breeding-season intensity
    if "breeding_season" in data.columns:
        out["breeding_season_share"] = float(
            pd.to_numeric(data["breeding_season"], errors="coerce").mean()
        )
        breed = data[pd.to_numeric(data["breeding_season"], errors="coerce") == 1]
        non = data[pd.to_numeric(data["breeding_season"], errors="coerce") == 0]
        if "weight_kg" in data.columns:
            out["mean_weight_breeding"] = float(pd.to_numeric(breed["weight_kg"], errors="coerce").mean())
            out["mean_weight_nonbreeding"] = float(pd.to_numeric(non["weight_kg"], errors="coerce").mean())

    return out


def analyze_spatial_temporal(df: pd.DataFrame) -> dict[str, Any]:
    """How the capture footprint shifts over years/seasons (distribution trends)."""
    data = _ensure_datetime(df)
    out: dict[str, Any] = {}

    if {"district", "year"}.issubset(data.columns):
        pivot = (
            data.groupby(["year", "district"], dropna=False)
            .size()
            .rename("captures")
            .reset_index()
        )
        out["district_year"] = pivot
        # Rank shift: top districts per year
        top_by_year = (
            pivot.sort_values(["year", "captures"], ascending=[True, False])
            .groupby("year")
            .head(5)
            .reset_index(drop=True)
        )
        out["top_districts_by_year"] = top_by_year

    if {"district", "month"}.issubset(data.columns):
        out["district_month"] = (
            data.groupby(["district", "month"], dropna=False)
            .size()
            .rename("captures")
            .reset_index()
        )

    if {"season", "year"}.issubset(data.columns):
        out["season_year"] = (
            data.groupby(["year", "season"], dropna=False)
            .size()
            .rename("captures")
            .reset_index()
        )

    # Geographic centroid drift (distribution center of mass)
    if {"lat", "lon", "year"}.issubset(data.columns):
        geo = data.dropna(subset=["lat", "lon"]).copy()
        if len(geo):
            centroids = (
                geo.groupby("year")
                .agg(
                    n=("lat", "size"),
                    lat_mean=("lat", "mean"),
                    lon_mean=("lon", "mean"),
                    lat_std=("lat", "std"),
                    lon_std=("lon", "std"),
                )
                .reset_index()
            )
            out["yearly_centroids"] = centroids

    if {"season", "lat", "lon"}.issubset(data.columns):
        geo = data.dropna(subset=["lat", "lon"])
        if len(geo):
            out["seasonal_centroids"] = (
                geo.groupby("season")
                .agg(n=("lat", "size"), lat_mean=("lat", "mean"), lon_mean=("lon", "mean"))
                .reset_index()
            )

    # Cluster profiles: do spatial clusters differ in landscape?
    if "dbscan_label" in data.columns:
        lab = pd.to_numeric(data["dbscan_label"], errors="coerce")
        clustered = data.loc[lab.notna() & (lab >= 0)].copy()
        clustered["_cluster"] = lab.loc[clustered.index].astype(int)
        if len(clustered):
            named: dict[str, tuple[str, str]] = {}
            if "record_id" in clustered.columns:
                named["n"] = ("record_id", "count")
            else:
                named["n"] = ("_cluster", "size")
            for c in ["dist_water_m", "dist_forest_m", "dist_farm_m", "ndvi", "habitat_suitability", "weight_kg"]:
                if c in clustered.columns:
                    named[f"{c}_median"] = (c, "median")
            prof = (
                clustered.groupby("_cluster")
                .agg(**named)
                .reset_index()
                .rename(columns={"_cluster": "cluster"})
            )
            out["dbscan_cluster_profile"] = prof.sort_values("n", ascending=False)
            out["n_dbscan_clusters"] = int(prof["cluster"].nunique())

    # 2025 mesh spatial unit
    if "mesh_key" in data.columns:
        mesh = data[data["mesh_key"].notna() & (data["mesh_key"].astype(str).str.len() > 0)]
        if len(mesh):
            out["mesh_rank"] = (
                mesh["mesh_key"]
                .astype(str)
                .value_counts()
                .rename_axis("mesh_key")
                .reset_index(name="captures")
                .head(30)
            )

    return out


def analyze_landscape_drivers(df: pd.DataFrame) -> dict[str, Any]:
    """What landscape / weather factors co-vary with captures and condition."""
    data = _ensure_datetime(df)
    out: dict[str, Any] = {}

    landscape = [c for c in ["dist_water_m", "dist_forest_m", "dist_farm_m", "ndvi", "habitat_suitability", "dist_city_center_m"] if c in data.columns]
    bios = [c for c in ["weight_kg", "body_length_cm", "bci_residual"] if c in data.columns]

    corr_rows = []
    for a in landscape:
        for b in bios:
            r = _safe_corr(data[a], data[b])
            if r is not None:
                corr_rows.append({"driver": a, "outcome": b, "pearson_r": r})
    out["landscape_biometric_corr"] = pd.DataFrame(corr_rows)

    # Binned capture counts (edge effects)
    bins_spec = {
        "dist_water_m": [0, 100, 200, 500, 1000, 5000],
        "dist_forest_m": [0, 200, 500, 1000, 2000, 10000],
        "dist_farm_m": [0, 50, 100, 200, 500, 5000],
        "ndvi": [-0.2, 0.0, 0.2, 0.4, 0.6, 1.0],
    }
    for col, edges in bins_spec.items():
        if col not in data.columns:
            continue
        s = pd.to_numeric(data[col], errors="coerce")
        cats = pd.cut(s, bins=edges, include_lowest=True)
        tab = (
            cats.value_counts(dropna=True)
            .sort_index()
            .rename_axis("bin")
            .reset_index(name="captures")
        )
        tab["bin"] = tab["bin"].astype(str)
        tab["share"] = tab["captures"] / tab["captures"].sum()
        out[f"captures_by_{col}_bin"] = tab

    # Season × landscape medians (temporal modulation of space use)
    if "season" in data.columns:
        rows = []
        for season, g in data.groupby("season"):
            row: dict[str, Any] = {"season": season, "n": len(g)}
            for c in landscape:
                row[f"{c}_median"] = float(pd.to_numeric(g[c], errors="coerce").median())
            rows.append(row)
        out["landscape_by_season"] = pd.DataFrame(rows)

    if "breeding_season" in data.columns:
        rows = []
        for flag, g in data.groupby(pd.to_numeric(data["breeding_season"], errors="coerce")):
            if pd.isna(flag):
                continue
            row = {"breeding_season": int(flag), "n": len(g)}
            for c in landscape + bios:
                if c in g.columns:
                    row[f"{c}_median"] = float(pd.to_numeric(g[c], errors="coerce").median())
            rows.append(row)
        out["landscape_by_breeding"] = pd.DataFrame(rows)

    # Sex × landscape (behavior / ranging hypothesis)
    if "sex" in data.columns:
        known = data[data["sex"].isin(["male", "female"])]
        if len(known):
            rows = []
            for sex, g in known.groupby("sex"):
                row = {"sex": sex, "n": len(g)}
                for c in landscape + ["weight_kg", "body_length_cm"]:
                    if c in g.columns:
                        row[f"{c}_median"] = float(pd.to_numeric(g[c], errors="coerce").median())
                rows.append(row)
            out["landscape_by_sex"] = pd.DataFrame(rows)

    return out


def build_forecast_outlook(df: pd.DataFrame, horizon_months: int = 6) -> dict[str, Any]:
    """Seasonal-naive + trend outlook for monthly captures (operational briefing)."""
    data = _ensure_datetime(df).dropna(subset=["capture_date"])
    monthly = data.set_index("capture_date").resample("MS").size().astype(float)
    if len(monthly) < 6:
        return {"forecast": pd.DataFrame(), "method": "insufficient_history"}

    # Seasonal naive (same month last year) blended with linear trend
    slope_info = _lin_slope(monthly)
    last_date = monthly.index.max()
    future_idx = pd.date_range(
        last_date + pd.offsets.MonthBegin(1), periods=horizon_months, freq="MS"
    )
    rows = []
    for i, dt in enumerate(future_idx):
        seasonal = monthly.get(dt - pd.DateOffset(years=1), np.nan)
        if pd.isna(seasonal):
            seasonal = float(monthly.tail(12).mean())
        trend_adj = float(slope_info["slope"]) * (len(monthly) + i)
        # Blend: 70% seasonal level, 30% recent mean + trend residual toward recent
        recent_mean = float(monthly.tail(6).mean())
        yhat = 0.7 * float(seasonal) + 0.3 * recent_mean
        # mild trend nudge
        if np.isfinite(slope_info["slope"]):
            yhat = max(0.0, yhat + 0.15 * float(slope_info["slope"]) * (i + 1))
        rows.append(
            {
                "ds": dt,
                "yhat": yhat,
                "seasonal_naive": float(seasonal),
                "recent_mean_6m": recent_mean,
            }
        )
    forecast = pd.DataFrame(rows)

    # High-risk windows: months historically above seasonal median
    by_month = monthly.groupby(monthly.index.month).mean()
    med = float(by_month.median()) if len(by_month) else float("nan")
    high_months = sorted(int(m) for m, v in by_month.items() if v >= med) if len(by_month) else []

    return {
        "forecast": forecast,
        "method": "seasonal_naive_blend_trend",
        "trend_slope_per_month": slope_info["slope"],
        "trend_pvalue": slope_info["pvalue"],
        "high_risk_months": high_months,
        "history_months": int(len(monthly)),
        "last_observed_month": str(last_date.date()),
    }


def synthesize_findings(
    temporal: dict[str, Any],
    time_of_day: dict[str, Any],
    weather: dict[str, Any],
    location: dict[str, Any],
    behavior: dict[str, Any],
    outlook: dict[str, Any],
    spatial_temporal: dict[str, Any] | None = None,
    drivers: dict[str, Any] | None = None,
    district_drivers: dict[str, Any] | None = None,
) -> list[str]:
    """Human-readable executive findings for ops / research briefing."""
    bullets: list[str] = []
    spatial_temporal = spatial_temporal or {}
    drivers = drivers or {}
    district_drivers = district_drivers or {}

    if temporal.get("peak_month"):
        bullets.append(
            f"Seasonality peaks in month {temporal['peak_month']} and troughs in month "
            f"{temporal.get('trough_month')}; plan trap effort ahead of the peak window."
        )
    slope = temporal.get("trend_slope_per_month")
    p = temporal.get("trend_pvalue")
    if slope is not None and np.isfinite(slope):
        direction = "increasing" if slope > 0 else "decreasing"
        sig = "statistically detectable" if (p is not None and p < 0.05) else "not strongly significant"
        bullets.append(
            f"Monthly capture trend is {direction} (~{slope:.2f} captures/month; {sig}, p={p:.3f})."
        )
    if np.isfinite(temporal.get("recent_vs_prior_pct", float("nan"))):
        bullets.append(
            f"Last 90 days vs prior 90 days: {temporal['recent_vs_prior_pct']:+.1f}% change in daily capture rate "
            f"({temporal['recent_90d_daily_rate']:.2f}/day)."
        )

    if time_of_day.get("peak_hour") is not None:
        role = time_of_day.get("timestamp_role") or "unknown"
        if role == "cage_check":
            bullets.append(
                f"Captures concentrate around hour {time_of_day['peak_hour']:02d}:00 "
                f"(median {time_of_day.get('median_hour', float('nan')):.1f}). "
                "This is consistent with morning cage-check / dispatch time, not raccoon activity."
            )
        else:
            bullets.append(
                f"Captures concentrate around hour {time_of_day['peak_hour']:02d}:00 "
                f"(median hour {time_of_day.get('median_hour', float('nan')):.1f})."
            )
    if time_of_day.get("dominant_tod"):
        bullets.append(f"Dominant time-of-day bin: {time_of_day['dominant_tod']}.")
    if time_of_day.get("effort_weekday_only"):
        bullets.append(
            "Weekend share is 0% (or ≈0): the series is a weekday municipal operation. "
            "Model effort explicitly; do not treat Saturday/Sunday zeros as ecology."
        )
    if time_of_day.get("nocturnal_claim_valid"):
        bullets.append(
            f"{100 * time_of_day['share_within_6h_after_sunset']:.0f}% of records fall within 6h after sunset "
            "(nocturnal / crepuscular activity signal)."
        )
    elif time_of_day.get("share_within_6h_after_sunset") is not None:
        bullets.append(
            "Hours-after-sunset is not interpreted as nocturnal activity: capture hour is a cage-check "
            "timestamp (timezone-local). Astral times use Asia/Tokyo."
        )

    corrs = weather.get("daily_weather_capture_corr") or {}
    ranked = sorted(
        [(k, v) for k, v in corrs.items() if v is not None and np.isfinite(v)],
        key=lambda kv: abs(kv[1]),
        reverse=True,
    )
    if ranked:
        k, v = ranked[0]
        bullets.append(
            f"Strongest daily weather–capture association: {k} (r={v:+.2f}). "
            "Use as a conditional risk factor, not causal proof."
        )
    if weather.get("avg_captures_wet_days") is not None and weather.get("avg_captures_dry_days") is not None:
        bullets.append(
            f"Average daily captures on wet days ({weather['avg_captures_wet_days']:.2f}) vs dry days "
            f"({weather['avg_captures_dry_days']:.2f})."
        )
    for note in (weather.get("behavior_interpretations") or [])[:5]:
        # Skip the generic caveat in executive findings (kept in report section)
        if note.lower().startswith("caveat:"):
            continue
        bullets.append(note)

    if location.get("top3_districts"):
        bullets.append(
            f"Spatial concentration: top-3 districts {location['top3_districts']} account for "
            f"{100 * location.get('top3_share', 0):.0f}% of captures (HHI={location.get('district_hhi', float('nan')):.3f})."
        )
    for note in (district_drivers.get("takeaways") or [])[:3]:
        if note.lower().startswith("caveat"):
            continue
        bullets.append(note)
    ws = location.get("dist_water_summary") or {}
    if ws.get("median_m") is not None:
        bullets.append(
            f"Median distance to nearest OSM waterway is {ws['median_m']:.0f} m "
            f"({100 * (ws.get('share_within_200m') or 0):.0f}% within 200 m) — "
            "riverside / irrigation corridors are priority search bands."
        )
    fs = location.get("dist_forest_summary") or {}
    if fs.get("median_m") is not None:
        bullets.append(
            f"Median distance to OSM forest/woodland is {fs['median_m']:.0f} m "
            f"({100 * (fs.get('share_within_500m') or 0):.0f}% within 500 m)."
        )
    farm = location.get("dist_farm_summary") or {}
    if farm.get("median_m") is not None:
        bullets.append(
            f"Median distance to farmland/orchard/meadow is {farm['median_m']:.0f} m "
            f"({100 * (farm.get('share_within_100m') or 0):.0f}% within 100 m) — "
            "agricultural edges are a dominant landscape context."
        )
    ns = location.get("ndvi_summary") or {}
    if ns.get("median") is not None:
        bullets.append(
            f"Sentinel-2 NDVI coverage {100 * (ns.get('coverage') or 0):.0f}% "
            f"(median={ns['median']:.2f}; high NDVI>0.4 share="
            f"{100 * (ns.get('share_high_gt_0_4') or 0):.0f}%)."
        )
    if location.get("habitat_suitability_median") is not None:
        bullets.append(
            f"Habitat suitability median={location['habitat_suitability_median']:.2f} "
            f"(p90={location.get('habitat_suitability_p90')}). "
            "Score blends NDVI + forest/water/farm proximity + breeding season."
        )
    if location.get("hotspot_share") is not None:
        bullets.append(
            f"Gi*-style hotspot share: {100 * location['hotspot_share']:.1f}% of captures."
        )

    if behavior.get("male_share") is not None:
        bullets.append(f"Sex structure among known-sex captures: {100 * behavior['male_share']:.0f}% male.")
    if behavior.get("mean_weight_breeding") is not None and behavior.get("mean_weight_nonbreeding") is not None:
        bullets.append(
            f"Mean weight breeding vs non-breeding season: "
            f"{behavior['mean_weight_breeding']:.2f} kg vs {behavior['mean_weight_nonbreeding']:.2f} kg."
        )

    centroids = spatial_temporal.get("yearly_centroids")
    if isinstance(centroids, pd.DataFrame) and len(centroids) >= 2:
        first, last = centroids.iloc[0], centroids.iloc[-1]
        bullets.append(
            f"Capture footprint centroid drifted from "
            f"({first['lat_mean']:.4f}, {first['lon_mean']:.4f}) in {int(first['year'])} to "
            f"({last['lat_mean']:.4f}, {last['lon_mean']:.4f}) in {int(last['year'])}."
        )
    if spatial_temporal.get("n_dbscan_clusters"):
        bullets.append(
            f"DBSCAN found {spatial_temporal['n_dbscan_clusters']} spatial capture clusters "
            "(compare landscape medians across clusters for habitat niches)."
        )
    lbc = drivers.get("landscape_biometric_corr")
    if isinstance(lbc, pd.DataFrame) and len(lbc):
        top = lbc.reindex(lbc["pearson_r"].abs().sort_values(ascending=False).index).iloc[0]
        bullets.append(
            f"Strongest landscape↔biometric link: {top['driver']} vs {top['outcome']} "
            f"(r={top['pearson_r']:+.2f})."
        )

    high = outlook.get("high_risk_months") or []
    if high:
        bullets.append(
            f"Forecast outlook flags historically high-intensity months: {high}. "
            f"Method: {outlook.get('method')}."
        )
    fc = outlook.get("forecast")
    if isinstance(fc, pd.DataFrame) and len(fc):
        nxt = fc.iloc[0]
        bullets.append(
            f"Next-month expected captures ≈ {nxt['yhat']:.1f} "
            f"(seasonal baseline {nxt['seasonal_naive']:.1f})."
        )

    if not bullets:
        bullets.append("Insufficient structured fields to form quantitative findings.")
    return bullets


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------


def _setup_plot_style() -> None:
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "font.size": 11,
            "axes.unicode_minus": False,
            "font.sans-serif": [
                "Yu Gothic",
                "Meiryo",
                "MS Gothic",
                "Noto Sans CJK JP",
                "DejaVu Sans",
            ],
        }
    )


def plot_insight_figures(
    temporal: dict[str, Any],
    time_of_day: dict[str, Any],
    weather: dict[str, Any],
    location: dict[str, Any],
    outlook: dict[str, Any],
    cfg: dict[str, Any],
) -> list[Path]:
    import matplotlib.pyplot as plt

    _setup_plot_style()
    fig_dir = Path(cfg["paths"]["figures"])
    fig_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # 1) Monthly trend
    monthly = temporal.get("monthly")
    if isinstance(monthly, pd.DataFrame) and len(monthly):
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(monthly["capture_date"], monthly["captures"], marker="o", lw=1.5)
        ax.set_title("Monthly raccoon captures — trend")
        ax.set_xlabel("Month")
        ax.set_ylabel("Captures")
        ax.grid(True, alpha=0.3)
        path = fig_dir / "insight_monthly_trend.png"
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        saved.append(path)

    # 2) Seasonal profile
    seasonal = temporal.get("seasonal")
    if isinstance(seasonal, pd.DataFrame) and len(seasonal):
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar(seasonal["month"], seasonal["avg_captures"], color="#2a6f97")
        ax.set_xticks(range(1, 13))
        ax.set_title("Average captures by calendar month")
        ax.set_xlabel("Month")
        ax.set_ylabel("Avg captures")
        path = fig_dir / "insight_seasonal_profile.png"
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        saved.append(path)

    # 3) Hour profile
    hc = time_of_day.get("hour_counts")
    if isinstance(hc, pd.DataFrame) and len(hc):
        fig, ax = plt.subplots(figsize=(9, 4))
        ax.bar(hc["hour"], hc["captures"], color="#1b4332")
        ax.set_title("Capture time-of-day profile")
        ax.set_xlabel("Hour of day")
        ax.set_ylabel("Captures")
        path = fig_dir / "insight_hour_profile.png"
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        saved.append(path)

    # 4) Weather: temp bin
    tb = weather.get("captures_by_temp_bin")
    if isinstance(tb, pd.DataFrame) and len(tb):
        fig, ax = plt.subplots(figsize=(8, 4))
        xcol = "temp_bin" if "temp_bin" in tb.columns else tb.columns[0]
        ycol = "avg_daily_captures" if "avg_daily_captures" in tb.columns else "mean"
        ax.bar(tb[xcol].astype(str), tb[ycol], color="#bc4749")
        ax.set_title("Average daily captures by temperature bin")
        ax.set_xlabel("Temperature")
        ax.set_ylabel("Avg daily captures")
        path = fig_dir / "insight_weather_temp.png"
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        saved.append(path)

    # 5) Water distance
    # Use location summary only for annotation; plot from raw if present in weather daily no —
    # Skip raw df here; plot district rank instead.
    dist = location.get("district_rank")
    if isinstance(dist, pd.DataFrame) and len(dist):
        top = dist.head(15)
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh(top["district"].astype(str)[::-1], top["captures"][::-1], color="#6a4c93")
        ax.set_title("Top capture districts")
        ax.set_xlabel("Captures")
        path = fig_dir / "insight_district_rank.png"
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        saved.append(path)

    # 6) Forecast
    fc = outlook.get("forecast")
    if isinstance(fc, pd.DataFrame) and len(fc):
        fig, ax = plt.subplots(figsize=(9, 4))
        hist = temporal.get("monthly")
        if isinstance(hist, pd.DataFrame) and len(hist):
            ax.plot(hist["capture_date"], hist["captures"], label="Observed", color="#1d3557")
        ax.plot(fc["ds"], fc["yhat"], label="Outlook", color="#e63946", marker="o")
        ax.plot(fc["ds"], fc["seasonal_naive"], label="Seasonal naive", color="#a8dadc", ls="--")
        ax.legend()
        ax.set_title("Capture outlook (next months)")
        ax.set_ylabel("Captures")
        path = fig_dir / "insight_forecast_outlook.png"
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        saved.append(path)

    return saved


def plot_water_distance(df: pd.DataFrame, cfg: dict[str, Any]) -> Path | None:
    import matplotlib.pyplot as plt

    if "dist_water_m" not in df.columns or df["dist_water_m"].notna().sum() < 5:
        return None
    _setup_plot_style()
    fig_dir = Path(cfg["paths"]["figures"])
    fig_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(pd.to_numeric(df["dist_water_m"], errors="coerce").dropna(), bins=30, color="#219ebc", edgecolor="white")
    ax.set_title("Distance to nearest waterway (m)")
    ax.set_xlabel("Meters")
    ax.set_ylabel("Captures")
    path = fig_dir / "insight_dist_water.png"
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def plot_ecology_panels(df: pd.DataFrame, cfg: dict[str, Any]) -> list[Path]:
    """Histograms for forest/farm distance, NDVI, and habitat suitability."""
    import matplotlib.pyplot as plt

    _setup_plot_style()
    fig_dir = Path(cfg["paths"]["figures"])
    fig_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    specs = [
        ("dist_forest_m", "insight_dist_forest.png", "Distance to nearest forest (m)", "#2d6a4f"),
        ("dist_farm_m", "insight_dist_farm.png", "Distance to nearest farmland (m)", "#bc6c25"),
        ("ndvi", "insight_ndvi.png", "Sentinel-2 NDVI at captures", "#40916c"),
        ("habitat_suitability", "insight_habitat.png", "Habitat suitability score", "#1b4332"),
    ]
    for col, fname, title, color in specs:
        if col not in df.columns or pd.to_numeric(df[col], errors="coerce").notna().sum() < 5:
            continue
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.hist(
            pd.to_numeric(df[col], errors="coerce").dropna(),
            bins=30,
            color=color,
            edgecolor="white",
        )
        ax.set_title(title)
        ax.set_ylabel("Captures")
        path = fig_dir / fname
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        saved.append(path)

    # Combined proximity box-ish bar of medians
    med_rows = []
    for col, label in [
        ("dist_water_m", "Water"),
        ("dist_forest_m", "Forest"),
        ("dist_farm_m", "Farm"),
    ]:
        if col in df.columns:
            s = pd.to_numeric(df[col], errors="coerce")
            if s.notna().any():
                med_rows.append({"layer": label, "median_m": float(s.median())})
    if med_rows:
        med = pd.DataFrame(med_rows)
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.bar(med["layer"], med["median_m"], color=["#219ebc", "#2d6a4f", "#bc6c25"])
        ax.set_title("Median proximity by landscape layer (m)")
        ax.set_ylabel("Median distance (m)")
        path = fig_dir / "insight_proximity_medians.png"
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        saved.append(path)
    return saved


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def write_insights_report(
    cfg: dict[str, Any],
    findings: list[str],
    temporal: dict[str, Any],
    time_of_day: dict[str, Any],
    weather: dict[str, Any],
    location: dict[str, Any],
    behavior: dict[str, Any],
    outlook: dict[str, Any],
    figure_paths: list[Path],
    spatial_temporal: dict[str, Any] | None = None,
    drivers: dict[str, Any] | None = None,
    district_drivers: dict[str, Any] | None = None,
) -> Path:
    spatial_temporal = spatial_temporal or {}
    drivers = drivers or {}
    district_drivers = district_drivers or {}
    month_names = {
        1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
        7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
    }
    peak = temporal.get("peak_month")
    trough = temporal.get("trough_month")

    lines = [
        "# Raccoon Capture Insights Brief",
        "",
        f"**Generated:** {datetime.now().isoformat(timespec='seconds')}",
        f"**Study window:** {temporal.get('date_min')} → {temporal.get('date_max')}",
        f"**Records:** {temporal.get('n_records')}",
        "",
        "## Executive findings",
        "",
    ]
    for i, b in enumerate(findings, 1):
        lines.append(f"{i}. {b}")

    lines += [
        "",
        "## 1. Trends & seasonality",
        "",
        f"- Peak month: **{month_names.get(peak, peak)}**; trough: **{month_names.get(trough, trough)}**",
        f"- Linear monthly slope: **{temporal.get('trend_slope_per_month'):.3f}** captures/month "
        f"(p={temporal.get('trend_pvalue'):.4f})",
        f"- Recent 90d daily rate: **{temporal.get('recent_90d_daily_rate'):.3f}** "
        f"(Δ vs prior 90d: {temporal.get('recent_vs_prior_pct'):+.1f}%)",
        "",
        "### Annual captures",
        _md_table(temporal.get("annual", pd.DataFrame())),
        "",
        "### Seasonal profile",
        _md_table(temporal.get("seasonal", pd.DataFrame())),
        "",
        "## 2. Capture timing & behavior windows",
        "",
        f"- Peak hour: **{time_of_day.get('peak_hour')}**; median hour: **{time_of_day.get('median_hour')}**",
        f"- TOD shares: `{time_of_day.get('tod_shares')}`",
        f"- Weekend share: **{time_of_day.get('weekend_share')}**",
        f"- Within 6h after sunset: **{time_of_day.get('share_within_6h_after_sunset')}**",
        "",
        _md_table(time_of_day.get("weekday_counts", pd.DataFrame())),
        "",
        "## 3. Weather associations",
        "",
        f"- Daily capture↔weather correlations: `{weather.get('daily_weather_capture_corr')}`",
        f"- Within-month temperature residual correlation: **{weather.get('temp_capture_corr_within_month')}**",
        f"- Avg captures wet vs dry days: "
        f"**{weather.get('avg_captures_wet_days')}** / **{weather.get('avg_captures_dry_days')}**",
        f"- Temp regimes (avg captures/day): `{weather.get('temp_regime')}`",
        "",
        "### Ranked weather ↔ daily-capture correlations",
        _md_table(weather.get("weather_corr_table", pd.DataFrame())),
        "",
        "### Captures by temperature bin",
        _md_table(weather.get("captures_by_temp_bin", pd.DataFrame())),
        "",
        "### Foraging / outdoor-activity interpretations",
        "",
    ]
    for note in weather.get("behavior_interpretations") or []:
        lines.append(f"- {note}")
    lines += [
        "",
        "### Temperature × landscape (cold vs warm capture sites)",
        _md_table(weather.get("landscape_by_temp_regime", pd.DataFrame())),
        "",
        "### Temperature ↔ landscape correlations (event-level)",
        _md_table(weather.get("landscape_weather_corr", pd.DataFrame())),
        "",
        "### Biometric ↔ weather correlations",
        "```json",
        json.dumps(weather.get("biometric_weather_corr", {}), indent=2, ensure_ascii=False, default=str),
        "```",
        "",
        "## 4. Capture locations & ecological schema",
        "",
        f"- Geocode coverage: **{location.get('geocode_coverage')}**",
        f"- Top-3 districts: **{location.get('top3_districts')}** "
        f"(share={location.get('top3_share')})",
        f"- District HHI: **{location.get('district_hhi')}**",
        f"- Hotspot share: **{location.get('hotspot_share')}**",
        "",
        "### Proximity & vegetation",
        "",
        f"- Water (`dist_water_m`): `{location.get('dist_water_summary')}`",
        f"- Forest (`dist_forest_m`): `{location.get('dist_forest_summary')}`",
        f"- Farmland (`dist_farm_m`): `{location.get('dist_farm_summary')}`",
        f"- NDVI: `{location.get('ndvi_summary')}`",
        f"- NDVI correlations: `{location.get('ndvi_corr')}`",
        f"- Habitat suitability median/mean/p90: "
        f"**{location.get('habitat_suitability_median')}** / "
        f"**{location.get('habitat_suitability_mean')}** / "
        f"**{location.get('habitat_suitability_p90')}**",
        "",
        "### Waterway types",
        _md_table(location.get("waterway_type_counts", pd.DataFrame())),
        "",
        "### Forest / farm types",
        _md_table(location.get("forest_type_counts", pd.DataFrame())),
        "",
        _md_table(location.get("farm_type_counts", pd.DataFrame())),
        "",
        "### District rank",
        _md_table(location.get("district_rank", pd.DataFrame()), 20),
        "",
        "### Why some districts have more captures (landscape drivers)",
        "",
    ]
    for note in (district_drivers.get("takeaways") or []):
        lines.append(f"- {note}")
    lines += [
        "",
        "#### Correlations (district feature ↔ capture count)",
        _md_table(district_drivers.get("correlations", pd.DataFrame()), 20),
        "",
        "#### Top vs bottom district means",
        _md_table(district_drivers.get("top_vs_bottom", pd.DataFrame()), 15),
        "",
        "#### District profile (top 15)",
        _md_table(district_drivers.get("district_profile", pd.DataFrame()), 15),
        "",
        "### Highest habitat-suitability capture sites",
        _md_table(location.get("top_habitat_sites", pd.DataFrame()), 10),
        "",
        "## 5. Distribution trends (spatial × temporal)",
        "",
        f"- DBSCAN clusters: **{spatial_temporal.get('n_dbscan_clusters')}**",
        "",
        "### Yearly capture centroids",
        _md_table(spatial_temporal.get("yearly_centroids", pd.DataFrame())),
        "",
        "### Top districts by year",
        _md_table(spatial_temporal.get("top_districts_by_year", pd.DataFrame()), 25),
        "",
        "### Season × year captures",
        _md_table(spatial_temporal.get("season_year", pd.DataFrame()), 30),
        "",
        "### Cluster landscape profiles",
        _md_table(spatial_temporal.get("dbscan_cluster_profile", pd.DataFrame()), 15),
        "",
        "### 2025 mesh rank",
        _md_table(spatial_temporal.get("mesh_rank", pd.DataFrame()), 15),
        "",
        "## 6. Landscape drivers of behavior / condition",
        "",
        "### Landscape ↔ biometric correlations",
        _md_table(drivers.get("landscape_biometric_corr", pd.DataFrame())),
        "",
        "### Landscape medians by season",
        _md_table(drivers.get("landscape_by_season", pd.DataFrame())),
        "",
        "### Landscape medians by sex",
        _md_table(drivers.get("landscape_by_sex", pd.DataFrame())),
        "",
        "### Landscape medians by breeding season",
        _md_table(drivers.get("landscape_by_breeding", pd.DataFrame())),
        "",
        "### Captures by distance-to-water bins",
        _md_table(drivers.get("captures_by_dist_water_m_bin", pd.DataFrame())),
        "",
        "### Captures by distance-to-farm bins",
        _md_table(drivers.get("captures_by_dist_farm_m_bin", pd.DataFrame())),
        "",
        "## 7. Biological / behavioral structure",
        "",
        f"- Sex counts: `{behavior.get('sex_counts')}`",
        f"- Male share: **{behavior.get('male_share')}**",
        f"- Age-class: `{behavior.get('age_class_counts')}`",
        f"- Weight summary: `{behavior.get('weight_kg_summary')}`",
        f"- Breeding-season share: **{behavior.get('breeding_season_share')}**",
        "",
        _md_table(behavior.get("weight_by_season", pd.DataFrame())),
        "",
        "## 8. Forecast & operational outlook",
        "",
        f"- Method: `{outlook.get('method')}`",
        f"- High-risk months (historical): **{outlook.get('high_risk_months')}**",
        f"- Trend slope used: **{outlook.get('trend_slope_per_month')}**",
        "",
        _md_table(outlook.get("forecast", pd.DataFrame())),
        "",
        "## 9. Figures",
        "",
    ]
    for p in figure_paths:
        rel = p.as_posix()
        lines.append(f"- `{rel}`")
        lines.append(f"  ![]({Path('..') / 'figures' / p.name})")

    lines += [
        "",
        "## 10. Caveats",
        "",
        "1. Weather links are associational (capture effort & detectability can confound).",
        "2. Water/forest/farm distances use OSM geometries; geocode error propagates into spatial metrics.",
        "3. NDVI is Sentinel-2 via Planetary Computer (cloud gaps / max_new_samples limit coverage).",
        "4. Habitat suitability is a transparent heuristic (not a fitted occupancy model).",
        "5. Outlook is a seasonal-naive blend — cross-check `outputs/predictions/monthly_forecast.csv`.",
        "6. District labels are imputed for some fiscal-year sheets; interpret ranks with coverage bias.",
        "7. Many Japanese addresses geocode to town centroids (Nominatim); spatial precision varies.",
        "",
        "---",
        f"*raccoon_ds insights · v{cfg.get('project', {}).get('version', '1.0.0')}*",
        "",
    ]

    out = Path(cfg["paths"]["reports"]) / "insights_brief.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    html = (
        "<html><meta charset='utf-8'><body><pre style='font-family:ui-monospace,monospace;"
        "white-space:pre-wrap'>"
        + "\n".join(lines).replace("<", "&lt;").replace(">", "&gt;")
        + "</pre></body></html>"
    )
    out.with_suffix(".html").write_text(html, encoding="utf-8")
    return out


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient="records")
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not np.isfinite(v) else v
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, pd.Timestamp):
        return str(obj)
    return obj


def generate_insights(df: pd.DataFrame, cfg: dict[str, Any]) -> dict[str, Any]:
    """Run full insight suite; write tables, figures, and insights_brief.md."""
    logger.info("Generating research insights brief")
    tables = Path(cfg["paths"]["tables"])
    tables.mkdir(parents=True, exist_ok=True)

    temporal = analyze_temporal_trends(df)
    time_of_day = analyze_time_of_day(df)
    weather = analyze_weather_links(df)
    location = analyze_location(df)
    district_drivers = analyze_district_drivers(df)
    behavior = analyze_behavior_biometrics(df)
    spatial_temporal = analyze_spatial_temporal(df)
    drivers = analyze_landscape_drivers(df)
    outlook = build_forecast_outlook(df, horizon_months=6)
    findings = synthesize_findings(
        temporal,
        time_of_day,
        weather,
        location,
        behavior,
        outlook,
        spatial_temporal=spatial_temporal,
        drivers=drivers,
        district_drivers=district_drivers,
    )

    # Persist key tables
    for name, frame in [
        ("insight_monthly_trend", temporal.get("monthly")),
        ("insight_seasonal_profile", temporal.get("seasonal")),
        ("insight_annual_captures", temporal.get("annual")),
        ("insight_hour_profile", time_of_day.get("hour_counts")),
        ("insight_weekday", time_of_day.get("weekday_counts")),
        ("insight_weather_temp_bins", weather.get("captures_by_temp_bin")),
        ("insight_weather_corr_table", weather.get("weather_corr_table")),
        ("insight_landscape_by_temp_regime", weather.get("landscape_by_temp_regime")),
        ("insight_landscape_weather_corr", weather.get("landscape_weather_corr")),
        ("insight_district_rank", location.get("district_rank")),
        ("district_capture_drivers", district_drivers.get("district_profile")),
        ("district_driver_correlations", district_drivers.get("correlations")),
        ("district_top_vs_bottom", district_drivers.get("top_vs_bottom")),
        ("insight_waterway_types", location.get("waterway_type_counts")),
        ("insight_forest_types", location.get("forest_type_counts")),
        ("insight_farm_types", location.get("farm_type_counts")),
        ("insight_top_habitat_sites", location.get("top_habitat_sites")),
        ("insight_forecast_outlook", outlook.get("forecast")),
        ("insight_weight_by_season", behavior.get("weight_by_season")),
        ("insight_monthly_male_share", behavior.get("monthly_male_share")),
        ("insight_district_year", spatial_temporal.get("district_year")),
        ("insight_top_districts_by_year", spatial_temporal.get("top_districts_by_year")),
        ("insight_season_year", spatial_temporal.get("season_year")),
        ("insight_yearly_centroids", spatial_temporal.get("yearly_centroids")),
        ("insight_dbscan_cluster_profile", spatial_temporal.get("dbscan_cluster_profile")),
        ("insight_mesh_rank", spatial_temporal.get("mesh_rank")),
        ("insight_landscape_biometric_corr", drivers.get("landscape_biometric_corr")),
        ("insight_landscape_by_season", drivers.get("landscape_by_season")),
        ("insight_landscape_by_sex", drivers.get("landscape_by_sex")),
        ("insight_landscape_by_breeding", drivers.get("landscape_by_breeding")),
        ("insight_captures_by_water_bin", drivers.get("captures_by_dist_water_m_bin")),
        ("insight_captures_by_farm_bin", drivers.get("captures_by_dist_farm_m_bin")),
        ("insight_captures_by_forest_bin", drivers.get("captures_by_dist_forest_m_bin")),
        ("insight_captures_by_ndvi_bin", drivers.get("captures_by_ndvi_bin")),
    ]:
        if isinstance(frame, pd.DataFrame) and len(frame):
            frame.to_csv(tables / f"{name}.csv", index=False)

    if district_drivers.get("report_md"):
        reports = Path(cfg["paths"]["reports"])
        reports.mkdir(parents=True, exist_ok=True)
        (reports / "district_drivers.md").write_text(
            district_drivers["report_md"], encoding="utf-8"
        )
        # Driver figure
        try:
            import matplotlib

            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            corr = district_drivers.get("correlations")
            profile = district_drivers.get("district_profile")
            fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
            if isinstance(corr, pd.DataFrame) and len(corr):
                topc = corr.head(10).iloc[::-1]
                colors = ["#2a9d8f" if v > 0 else "#e76f51" for v in topc["spearman_rho"]]
                axes[0].barh(topc["feature"].astype(str), topc["spearman_rho"], color=colors)
                axes[0].axvline(0, color="gray", lw=0.8)
                axes[0].set_title("Spearman ρ vs district captures")
            if isinstance(profile, pd.DataFrame) and len(profile):
                top5 = profile.head(8).iloc[::-1]
                axes[1].barh(top5["district"].astype(str), top5["n_captures"], color="#264653")
                axes[1].set_title("Top districts by captures")
            fig.tight_layout()
            fig_dir = Path(cfg["paths"]["figures"])
            fig_dir.mkdir(parents=True, exist_ok=True)
            fig.savefig(fig_dir / "district_drivers.png", dpi=150)
            plt.close(fig)
        except Exception as exc:  # noqa: BLE001
            logger.warning("District driver figure failed: %s", exc)

    # Ecology summary JSON snippet
    eco = {
        "water": location.get("dist_water_summary"),
        "forest": location.get("dist_forest_summary"),
        "farm": location.get("dist_farm_summary"),
        "ndvi": location.get("ndvi_summary"),
        "ndvi_corr": location.get("ndvi_corr"),
        "habitat_median": location.get("habitat_suitability_median"),
        "habitat_mean": location.get("habitat_suitability_mean"),
        "habitat_p90": location.get("habitat_suitability_p90"),
        "n_dbscan_clusters": spatial_temporal.get("n_dbscan_clusters"),
    }
    (tables / "insight_ecology_summary.json").write_text(
        json.dumps(eco, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )

    figs = plot_insight_figures(temporal, time_of_day, weather, location, outlook, cfg)
    water_fig = plot_water_distance(df, cfg)
    if water_fig is not None:
        figs.append(water_fig)
    figs.extend(plot_ecology_panels(df, cfg))

    report_path = write_insights_report(
        cfg,
        findings,
        temporal,
        time_of_day,
        weather,
        location,
        behavior,
        outlook,
        figs,
        spatial_temporal=spatial_temporal,
        drivers=drivers,
        district_drivers=district_drivers,
    )

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "findings": findings,
        "temporal": _jsonable(temporal),
        "time_of_day": _jsonable(time_of_day),
        "weather": _jsonable(weather),
        "location": _jsonable(location),
        "district_drivers": _jsonable(district_drivers),
        "behavior": _jsonable(behavior),
        "spatial_temporal": _jsonable(spatial_temporal),
        "drivers": _jsonable(drivers),
        "outlook": _jsonable(outlook),
        "report_path": str(report_path),
        "figures": [str(p) for p in figs],
    }
    (tables / "insights_summary.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    logger.info("Insights brief written to %s", report_path)

    # Optional Ollama narration → human-friendly decisions
    try:
        from .llm_insights import attach_llm_narrative

        payload = attach_llm_narrative(payload, cfg)
        llm = payload.get("llm") or {}
        if llm.get("ok"):
            logger.info("LLM insights written to %s", llm.get("report_path"))
        else:
            logger.info("LLM insights skipped/failed: %s", llm.get("reason"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM narration step failed: %s", exc)

    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate raccoon capture insights brief")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument(
        "--data",
        default="data/enriched/captures_enriched.parquet",
        help="Enriched parquet path",
    )
    args = parser.parse_args()

    # Allow `python -m src.insights`
    if __package__ is None or __package__ == "":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    from src.utils import load_config, setup_logging

    setup_logging()
    cfg = load_config(args.config)
    path = Path(args.data)
    if not path.exists():
        raise FileNotFoundError(f"Missing enriched data: {path}. Run the pipeline first.")
    df = pd.read_parquet(path)
    result = generate_insights(df, cfg)
    print("Findings:")
    for i, line in enumerate(result["findings"], 1):
        print(f"  {i}. {line}")
    print(f"Report: {result['report_path']}")


if __name__ == "__main__":
    main()
