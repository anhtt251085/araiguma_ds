"""Inferential statistics with effect sizes and FDR control."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from .utils import fdr_bh

logger = logging.getLogger("raccoon_ds.stats")


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    if len(a) < 2 or len(b) < 2:
        return float("nan")
    pooled = np.sqrt(
        ((len(a) - 1) * a.std(ddof=1) ** 2 + (len(b) - 1) * b.std(ddof=1) ** 2)
        / (len(a) + len(b) - 2)
    )
    return float((a.mean() - b.mean()) / (pooled + 1e-12))


def district_summary(df: pd.DataFrame) -> pd.DataFrame:
    if "district" not in df.columns:
        return pd.DataFrame()

    id_col = "record_id" if "record_id" in df.columns else df.columns[0]
    agg_map: dict[str, tuple[str, str]] = { "n": (id_col, "count") }
    if "body_length_cm" in df.columns:
        agg_map["mean_length"] = ("body_length_cm", "mean")
    if "weight_kg" in df.columns:
        agg_map["mean_weight"] = ("weight_kg", "mean")
        agg_map["median_weight"] = ("weight_kg", "median")
        agg_map["var_weight"] = ("weight_kg", "var")
        agg_map["std_weight"] = ("weight_kg", "std")
    if "capture_hour" in df.columns:
        agg_map["mean_hour"] = ("capture_hour", "mean")
    if "month" in df.columns:
        agg_map["mean_month"] = ("month", "mean")

    summary = df.groupby("district").agg(**agg_map)

    if "sex" in df.columns:
        sex = df.pivot_table(
            index="district",
            columns="sex",
            values=id_col,
            aggfunc="count",
            fill_value=0,
        )
        if "male" in sex.columns and "female" in sex.columns:
            summary["male_ratio"] = sex["male"] / (sex["male"] + sex["female"] + 1e-9)
            summary["female_ratio"] = 1 - summary["male_ratio"]

    if "age_class" in df.columns:
        juv = df[df["age_class"] == "juvenile"].groupby("district").size()
        summary["juvenile_ratio"] = (juv / summary["n"]).fillna(0)

    if "mean_weight" in summary.columns and "mean_length" in summary.columns:
        summary["health_index"] = summary["mean_weight"] / (summary["mean_length"] + 1e-9)

    return summary.reset_index()


def run_hypothesis_tests(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    if {"sex", "weight_kg"}.issubset(df.columns):
        m = df.loc[df["sex"] == "male", "weight_kg"].dropna()
        f = df.loc[df["sex"] == "female", "weight_kg"].dropna()
        if len(m) > 2 and len(f) > 2:
            t, p = stats.ttest_ind(m, f, equal_var=False)
            u, p_u = stats.mannwhitneyu(m, f, alternative="two-sided")
            rows.append(
                {
                    "test": "ttest_weight_sex",
                    "statistic": float(t),
                    "pvalue": float(p),
                    "effect": cohens_d(m.values, f.values),
                }
            )
            rows.append(
                {
                    "test": "mannwhitney_weight_sex",
                    "statistic": float(u),
                    "pvalue": float(p_u),
                    "effect": cohens_d(m.values, f.values),
                }
            )

    if {"season", "weight_kg"}.issubset(df.columns):
        groups = [
            g["weight_kg"].dropna().values
            for _, g in df.groupby("season")
            if len(g.dropna(subset=["weight_kg"])) > 2
        ]
        if len(groups) >= 2:
            fstat, p = stats.f_oneway(*groups)
            rows.append(
                {
                    "test": "anova_weight_season",
                    "statistic": float(fstat),
                    "pvalue": float(p),
                    "effect": np.nan,
                }
            )
            h, p_h = stats.kruskal(*groups)
            rows.append(
                {
                    "test": "kruskal_weight_season",
                    "statistic": float(h),
                    "pvalue": float(p_h),
                    "effect": np.nan,
                }
            )

    if {"sex", "season"}.issubset(df.columns):
        ct = pd.crosstab(df["sex"], df["season"])
        if ct.shape[0] > 1 and ct.shape[1] > 1:
            chi2, p, _, _ = stats.chi2_contingency(ct)
            rows.append(
                {
                    "test": "chi2_sex_season",
                    "statistic": float(chi2),
                    "pvalue": float(p),
                    "effect": float(chi2 / (ct.values.sum() + 1e-9)),
                }
            )

    for method, fn in [("pearson", stats.pearsonr), ("spearman", stats.spearmanr)]:
        if {"body_length_cm", "weight_kg"}.issubset(df.columns):
            sub = df[["body_length_cm", "weight_kg"]].dropna()
            if len(sub) > 5:
                r, p = fn(sub["body_length_cm"], sub["weight_kg"])
                rows.append(
                    {
                        "test": f"{method}_length_weight",
                        "statistic": float(r),
                        "pvalue": float(p),
                        "effect": float(r),
                    }
                )

    res = pd.DataFrame(rows)
    if len(res):
        res["reject_fdr_05"] = fdr_bh(res["pvalue"].fillna(1.0).values, alpha=0.05)
    return res


def normality_and_stationarity(df: pd.DataFrame) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for col in ["weight_kg", "body_length_cm"]:
        if col in df.columns:
            x = df[col].dropna()
            if len(x) >= 8:
                sample = x.sample(min(len(x), 500), random_state=42)
                stat, p = stats.shapiro(sample)
                out[f"shapiro_{col}"] = {"statistic": float(stat), "pvalue": float(p)}

    if "capture_date" in df.columns:
        ts = df.set_index("capture_date").resample("ME").size()
        try:
            from statsmodels.tsa.stattools import adfuller

            adf = adfuller(ts.dropna())
            out["adf_monthly_captures"] = {
                "adf_stat": float(adf[0]),
                "pvalue": float(adf[1]),
                "usedlag": int(adf[2]),
                "nobs": int(adf[3]),
            }
        except Exception as exc:  # noqa: BLE001
            out["adf_error"] = str(exc)
    return out


def population_structure_analysis(df: pd.DataFrame, cfg: dict[str, Any] | None = None) -> dict[str, pd.DataFrame]:
    """Sex-ratio and juvenile-share trends by year + χ² tests."""
    out: dict[str, pd.DataFrame] = {}
    data = df.copy()
    if "capture_date" in data.columns and "year" not in data.columns:
        data["year"] = pd.to_datetime(data["capture_date"], errors="coerce").dt.year

    if {"year", "sex"}.issubset(data.columns):
        known = data[data["sex"].isin(["male", "female"])].copy()
        if len(known):
            tab = (
                known.groupby(["year", "sex"])
                .size()
                .unstack(fill_value=0)
                .reset_index()
            )
            if "male" in tab.columns and "female" in tab.columns:
                tab["n"] = tab["male"] + tab["female"]
                tab["male_share"] = tab["male"] / (tab["n"] + 1e-9)
                out["sex_ratio_by_year"] = tab
                # Contingency χ² across years
                ct = known.pivot_table(index="year", columns="sex", aggfunc="size", fill_value=0)
                if ct.shape[0] > 1 and ct.shape[1] > 1:
                    chi2, p, _, _ = stats.chi2_contingency(ct)
                    out["sex_ratio_trend_test"] = pd.DataFrame(
                        [{"test": "chi2_sex_by_year", "statistic": float(chi2), "pvalue": float(p)}]
                    )

    if {"year", "age_class"}.issubset(data.columns):
        g = data.groupby("year").agg(
            n=("age_class", "size"),
            n_juv=("age_class", lambda s: int((s.astype(str) == "juvenile").sum())),
        ).reset_index()
        g["juvenile_share"] = g["n_juv"] / (g["n"] + 1e-9)
        out["juvenile_share_by_year"] = g

    tables = Path((cfg or {}).get("paths", {}).get("tables", "outputs/tables"))
    tables.mkdir(parents=True, exist_ok=True)
    for name, frame in out.items():
        frame.to_csv(tables / f"pop_structure_{name}.csv", index=False)
    return out


def behavior_glm_daily(df: pd.DataFrame, cfg: dict[str, Any] | None = None) -> pd.DataFrame:
    """Poisson GLM: daily captures ~ temperature + precip + season (associational)."""
    if "capture_date" not in df.columns:
        return pd.DataFrame()
    data = df.dropna(subset=["capture_date"]).copy()
    data["day"] = pd.to_datetime(data["capture_date"]).dt.floor("D")
    daily = data.groupby("day").size().rename("captures").reset_index()
    for c in ["temperature_2m", "precipitation"]:
        if c in data.columns:
            daily[c] = data.groupby("day")[c].mean().reindex(daily["day"]).to_numpy()
    daily["month"] = pd.to_datetime(daily["day"]).dt.month
    # season dummies via month groups
    season_map = {
        12: "winter", 1: "winter", 2: "winter",
        3: "spring", 4: "spring", 5: "spring",
        6: "summer", 7: "summer", 8: "summer",
        9: "autumn", 10: "autumn", 11: "autumn",
    }
    daily["season"] = daily["month"].map(season_map)

    try:
        import statsmodels.api as sm
        import statsmodels.formula.api as smf
    except Exception as exc:  # noqa: BLE001
        logger.warning("statsmodels unavailable for behavior GLM: %s", exc)
        return pd.DataFrame()

    formula_parts = ["captures ~ 1"]
    if "temperature_2m" in daily.columns and daily["temperature_2m"].notna().sum() > 20:
        formula_parts[0] = "captures ~ temperature_2m"
    if "precipitation" in daily.columns and daily["precipitation"].notna().sum() > 20:
        formula_parts[0] += " + precipitation"
    if "season" in daily.columns:
        formula_parts[0] += " + C(season)"

    sub = daily.dropna()
    if len(sub) < 30:
        return pd.DataFrame()
    try:
        model = smf.glm(formula_parts[0], data=sub, family=sm.families.Poisson()).fit()
        coefs = model.params.rename("coef").to_frame()
        coefs["stderr"] = model.bse
        coefs["pvalue"] = model.pvalues
        coefs = coefs.reset_index().rename(columns={"index": "term"})
        coefs["aic"] = float(model.aic)
        coefs["n"] = len(sub)
        tables = Path((cfg or {}).get("paths", {}).get("tables", "outputs/tables"))
        tables.mkdir(parents=True, exist_ok=True)
        coefs.to_csv(tables / "behavior_glm_daily.csv", index=False)
        return coefs
    except Exception as exc:  # noqa: BLE001
        logger.warning("Behavior GLM failed: %s", exc)
        return pd.DataFrame()
