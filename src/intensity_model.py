"""Effort-aware encounter intensity: λ(t) = phenology(t) × effort(t) × weather(t).

Municipal captures are not a wildlife survey. The calendar includes structural
weekend zeros (staff do not check cages). Weekday is therefore an effort term,
not raccoon biology.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.intensity")


def _calendar_daily(df: pd.DataFrame) -> pd.DataFrame:
    data = df.dropna(subset=["capture_date"]).copy()
    data["capture_date"] = pd.to_datetime(data["capture_date"], errors="coerce")
    data = data.dropna(subset=["capture_date"])
    data["day"] = data["capture_date"].dt.floor("D")
    if data.empty:
        return pd.DataFrame()
    days = pd.date_range(data["day"].min(), data["day"].max(), freq="D")
    daily = pd.DataFrame({"day": days})
    counts = data.groupby("day").size().rename("n_captures")
    daily = daily.merge(counts, on="day", how="left")
    daily["n_captures"] = daily["n_captures"].fillna(0.0)
    daily["dow"] = daily["day"].dt.dayofweek
    daily["month"] = daily["day"].dt.month
    daily["is_weekend"] = daily["dow"].isin([5, 6]).astype(int)
    daily["year"] = daily["day"].dt.year
    for c in ["temperature_2m", "precipitation"]:
        if c in data.columns:
            w = data.groupby("day")[c].mean()
            daily[c] = daily["day"].map(w)
    return daily


def fit_effort_intensity(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Poisson GLM on the full calendar (including zero days).

    Model A: n ~ C(weekday) + C(month)   — effort + phenology
    Model B: + temperature on days with weather — residual weather after effort
    """
    daily = _calendar_daily(df)
    if len(daily) < 30:
        return pd.DataFrame()

    try:
        import statsmodels.api as sm
        import statsmodels.formula.api as smf
    except Exception as exc:  # noqa: BLE001
        logger.warning("statsmodels unavailable for intensity GLM: %s", exc)
        return pd.DataFrame()

    tables = Path(cfg["paths"]["tables"])
    tables.mkdir(parents=True, exist_ok=True)
    daily.to_csv(tables / "intensity_calendar_daily.csv", index=False)

    rows = []
    formulas = [
        ("effort_phenology", "n_captures ~ C(dow) + C(month)"),
    ]
    sub_w = daily.dropna(subset=["temperature_2m"]) if "temperature_2m" in daily.columns else daily.iloc[0:0]
    if len(sub_w) >= 60:
        formulas.append(
            ("effort_phenology_weather", "n_captures ~ C(dow) + C(month) + temperature_2m")
        )

    for name, formula in formulas:
        try:
            use = daily if "temperature" not in formula else sub_w
            model = smf.glm(formula, data=use, family=sm.families.Poisson()).fit()
            coefs = model.params.rename("coef").to_frame()
            coefs["stderr"] = model.bse
            coefs["pvalue"] = model.pvalues
            coefs = coefs.reset_index().rename(columns={"index": "term"})
            coefs["model"] = name
            coefs["aic"] = float(model.aic)
            coefs["n_days"] = len(use)
            coefs["n_zero_days"] = int((use["n_captures"] == 0).sum())
            coefs["weekend_zero_share"] = float(
                ((use["is_weekend"] == 1) & (use["n_captures"] == 0)).mean()
            )
            rows.append(coefs)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Intensity GLM %s failed: %s", name, exc)

    out = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if len(out):
        out.to_csv(tables / "intensity_effort_glm.csv", index=False)

    # Descriptive effort table
    effort = (
        daily.groupby("dow")
        .agg(mean_captures=("n_captures", "mean"), n_days=("n_captures", "size"), share_zero=("n_captures", lambda s: float((s == 0).mean())))
        .reset_index()
    )
    effort["day"] = effort["dow"].map(
        {0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat", 6: "Sun"}
    )
    effort.to_csv(tables / "intensity_effort_by_weekday.csv", index=False)
    logger.info(
        "Effort intensity: %d calendar days, weekend mean=%.3f weekday mean=%.3f",
        len(daily),
        float(daily.loc[daily["is_weekend"] == 1, "n_captures"].mean()),
        float(daily.loc[daily["is_weekend"] == 0, "n_captures"].mean()),
    )
    return out
