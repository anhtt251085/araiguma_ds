"""Temporal, biological, historical, and ecological feature engineering."""

from __future__ import annotations

import logging
from typing import Any

import holidays
import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.features")


def _season(month: int, seasons: dict[str, list[int]]) -> str:
    for name, months in seasons.items():
        if month in months:
            return name
    return "unknown"


def add_temporal_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    if "capture_date" not in out.columns:
        return out

    dt = pd.to_datetime(out["capture_date"])
    out["year"] = dt.dt.year
    out["month"] = dt.dt.month
    out["quarter"] = dt.dt.quarter
    out["weekofyear"] = dt.dt.isocalendar().week.astype(int)
    out["day"] = dt.dt.day
    out["dayofweek"] = dt.dt.dayofweek
    out["weekend"] = out["dayofweek"].isin([5, 6]).astype(int)
    out["season"] = out["month"].map(lambda m: _season(int(m), cfg["features"]["seasons"]))

    y_min, y_max = int(dt.min().year), int(dt.max().year)
    jp_holidays = holidays.Japan(years=range(y_min, y_max + 1))
    out["is_holiday"] = dt.dt.date.map(lambda d: int(d in jp_holidays))

    if "capture_hour" in out.columns:
        h = out["capture_hour"]
        out["tod_morning"] = ((h >= 5) & (h < 11)).astype(int)
        out["tod_afternoon"] = ((h >= 11) & (h < 17)).astype(int)
        out["tod_evening"] = ((h >= 17) & (h < 21)).astype(int)
        out["tod_night"] = ((h >= 21) | (h < 5)).astype(int)

    out = out.sort_values("capture_date").reset_index(drop=True)
    first = out["capture_date"].min()
    out["days_since_first"] = (out["capture_date"] - first).dt.days
    out["days_since_prev"] = out["capture_date"].diff().dt.days
    out["days_until_next"] = out["capture_date"].diff(-1).dt.days.abs()
    out["capture_order"] = np.arange(1, len(out) + 1)

    daily = out.groupby("capture_date").size().rename("n_capt").reset_index()
    daily = daily.sort_values("capture_date").set_index("capture_date")
    for w in cfg["features"]["rolling_windows"]:
        daily[f"roll_{w}d"] = daily["n_capt"].rolling(f"{w}D", min_periods=1).sum()
    daily = daily.reset_index()
    out = out.merge(daily, on="capture_date", how="left")

    out["month_key"] = out["capture_date"].dt.to_period("M").astype(str)
    out["monthly_cum"] = out.groupby("month_key").cumcount() + 1
    out["week_key"] = out["capture_date"].dt.to_period("W").astype(str)
    out["weekly_cum"] = out.groupby("week_key").cumcount() + 1
    return out


def add_biological_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    if "body_length_cm" not in out.columns or "weight_kg" not in out.columns:
        return out

    L = out["body_length_cm"]
    W = out["weight_kg"]
    out["bci_w_over_l"] = W / L.replace(0, np.nan)
    out["bci_w_over_l2"] = W / (L.replace(0, np.nan) ** 2) * 1000
    out["log_w"] = np.log(W.replace(0, np.nan))
    out["log_l"] = np.log(L.replace(0, np.nan))
    out["bci_residual"] = np.nan

    if "sex" in out.columns:
        for _, idx in out.groupby("sex").groups.items():
            sub = out.loc[idx, ["log_l", "log_w"]].dropna()
            if len(sub) < 5:
                continue
            coef = np.polyfit(sub["log_l"], sub["log_w"], 1)
            pred = coef[0] * out.loc[idx, "log_l"] + coef[1]
            out.loc[idx, "bci_residual"] = out.loc[idx, "log_w"] - pred
    else:
        sub = out[["log_l", "log_w"]].dropna()
        if len(sub) >= 5:
            coef = np.polyfit(sub["log_l"], sub["log_w"], 1)
            out["bci_residual"] = out["log_w"] - (coef[0] * out["log_l"] + coef[1])

    thr = cfg["features"]["age_thresholds_cm"]
    out["age_class"] = pd.cut(
        L,
        bins=[-np.inf, thr["juvenile_max"], thr["subadult_max"], np.inf],
        labels=["juvenile", "subadult", "adult"],
    )
    try:
        out["length_class"] = pd.qcut(
            L.rank(method="first"), q=4, labels=["Q1", "Q2", "Q3", "Q4"]
        )
        out["weight_class"] = pd.qcut(
            W.rank(method="first"), q=4, labels=["Q1", "Q2", "Q3", "Q4"]
        )
    except ValueError:
        out["length_class"] = np.nan
        out["weight_class"] = np.nan

    out["growth_percentile"] = W.rank(pct=True)
    r = out["bci_residual"]
    med = r.median()
    mad = (r - med).abs().median()
    out["bci_outlier"] = ((r - med).abs() > 3.5 * (mad + 1e-9)).astype(int)

    if "sex" in out.columns:
        sex_num = out["sex"].map({"male": 1, "female": 0})
        out["sex_x_length"] = sex_num * L
        out["sex_x_weight"] = sex_num * W
        out["sex_x_bci"] = sex_num * out["bci_residual"]
    return out


def add_historical_district_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Leakage-safe historical features using only past information."""
    if "district" not in df.columns or "capture_date" not in df.columns:
        return df

    out = df.copy().sort_values(["district", "capture_date"]).reset_index(drop=True)
    parts: list[pd.DataFrame] = []

    for district, g in out.groupby("district", sort=False):
        g = g.sort_values("capture_date").copy()
        daily = g.groupby("capture_date").size().rename("d_capt")
        try:
            daily = daily.asfreq("D", fill_value=0)
        except ValueError:
            daily = daily.reindex(
                pd.date_range(daily.index.min(), daily.index.max(), freq="D"),
                fill_value=0,
            )
        hist = pd.DataFrame({"capture_date": daily.index, "d_capt": daily.values})
        hist["prev_1d"] = hist["d_capt"].shift(1)
        hist["prev_7d"] = hist["d_capt"].shift(1).rolling(7, min_periods=1).sum()
        hist["prev_30d"] = hist["d_capt"].shift(1).rolling(30, min_periods=1).sum()
        hist["prev_365d"] = hist["d_capt"].shift(1).rolling(365, min_periods=1).sum()
        hist["same_month_prev_year"] = (
            hist["d_capt"].shift(365).rolling(30, min_periods=1).sum()
        )
        for w in cfg["features"]["rolling_windows"]:
            hist[f"dist_roll_mean_{w}"] = (
                hist["d_capt"].shift(1).rolling(w, min_periods=1).mean()
            )
            hist[f"dist_roll_std_{w}"] = (
                hist["d_capt"].shift(1).rolling(w, min_periods=1).std()
            )
        hist["growth_rate_30"] = hist["prev_30d"] / (hist["prev_30d"].shift(30) + 1e-6) - 1
        active = (hist["d_capt"] > 0).astype(int)
        hist["capture_streak"] = (
            active.groupby((active != active.shift()).cumsum()).cumsum() * active
        )
        hist["district"] = district
        parts.append(hist)

    if not parts:
        return out

    hist_all = pd.concat(parts, ignore_index=True)
    out = out.merge(hist_all, on=["district", "capture_date"], how="left")
    out["district_cum"] = out.groupby("district").cumcount() + 1
    if "year" in out.columns:
        out["district_year_capt"] = out.groupby(["district", "year"]).cumcount() + 1
    if {"year", "month"}.issubset(out.columns):
        out["district_month_capt"] = (
            out.groupby(["district", "year", "month"]).cumcount() + 1
        )
    return out


def add_ecological_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    if "month" not in out.columns:
        return out

    breed = set(cfg["features"]["breeding_months"])
    harvest = set(cfg["features"]["harvest_months"])
    out["breeding_season"] = out["month"].isin(breed).astype(int)
    out["harvest_season"] = out["month"].isin(harvest).astype(int)
    out["food_season"] = ((out["month"] >= 6) & (out["month"] <= 11)).astype(int)

    if "temperature_2m" in out.columns:
        clim = out.groupby("month")["temperature_2m"].transform("mean")
        out["temp_anomaly"] = out["temperature_2m"] - clim
    if "precipitation" in out.columns:
        clim = out.groupby("month")["precipitation"].transform("mean")
        out["rain_anomaly"] = out["precipitation"] - clim
        out["dry_period"] = (
            out["precipitation"].rolling(7, min_periods=1).sum() < 1.0
        ).astype(int)
        out["wet_period"] = (
            out["precipitation"].rolling(7, min_periods=1).sum() > 30.0
        ).astype(int)

    score = pd.Series(0.5, index=out.index, dtype=float)
    # Prefer buffer-mean NDVI when available (centroid-robust); else point ndvi
    ndvi_col = "ndvi_buf_500m_mean" if "ndvi_buf_500m_mean" in out.columns else "ndvi"
    if ndvi_col in out.columns:
        score = score + 0.2 * pd.to_numeric(out[ndvi_col], errors="coerce").fillna(0).clip(0, 1)
    elif "ndvi" in out.columns:
        score = score + 0.2 * pd.to_numeric(out["ndvi"], errors="coerce").fillna(0).clip(0, 1)
    if "dist_forest_m" in out.columns:
        score = score + 0.15 * (
            1 / (1 + pd.to_numeric(out["dist_forest_m"], errors="coerce").fillna(1e5) / 500)
        )
    if "dist_water_m" in out.columns:
        score = score + 0.1 * (
            1 / (1 + pd.to_numeric(out["dist_water_m"], errors="coerce").fillna(1e5) / 500)
        )
    if "dist_farm_m" in out.columns:
        score = score + 0.05 * (
            1 / (1 + pd.to_numeric(out["dist_farm_m"], errors="coerce").fillna(1e5) / 500)
        )
    if "breeding_season" in out.columns:
        score = score + 0.05 * out["breeding_season"]
    out["habitat_suitability"] = score.clip(0, 1)
    return out


def build_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    logger.info("Engineering temporal features")
    out = add_temporal_features(df, cfg)
    logger.info("Engineering biological features")
    out = add_biological_features(out, cfg)
    logger.info("Engineering historical district features")
    out = add_historical_district_features(out, cfg)
    logger.info("Engineering ecological features")
    out = add_ecological_features(out, cfg)
    return out
