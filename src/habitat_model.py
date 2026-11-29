"""Presence–background habitat preference (RSF-style) modeling.

Background landscape is extracted independently at sampled coordinates
(not nearest-neighbor transferred from presence). Circular heuristic
``habitat_suitability`` and district hull features are excluded from X.
Primary reported metric is spatially blocked GLM AUC.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger("raccoon_ds.habitat")

# Independent landscape only — no heuristic HI, no NDVI (STAC at bg is costly),
# no district hulls (undefined for background).
COVARIATES = [
    "dist_water_m",
    "dist_forest_m",
    "dist_farm_m",
    "elevation_m",
    "dist_city_center_m",
    "buf_500m_forest_pct",
    "buf_500m_farm_pct",
    "buf_500m_urban_pct",
    "buf_500m_water_pct",
    "buf_500m_shannon",
    "buf_500m_forest_edge_density",
    "buf_500m_forest_connectivity",
]

CIRCULAR_EXCLUDE = {
    "habitat_suitability",
    "ndvi",
    "ndvi_buf_500m_mean",
    "district_forest_pct",
    "district_farm_pct",
    "district_urban_pct",
    "district_river_length_m",
    "district_elevation_mean_m",
}


def _spatial_block_id(x: pd.Series, y: pd.Series, block_m: float) -> pd.Series:
    bx = (pd.to_numeric(x, errors="coerce") / block_m).round().astype("Int64")
    by = (pd.to_numeric(y, errors="coerce") / block_m).round().astype("Int64")
    return bx.astype(str) + "_" + by.astype(str)


def _sample_background(df: pd.DataFrame, n: int, seed: int, cfg: dict[str, Any]) -> pd.DataFrame:
    """Uniform background in projected bbox with independently extracted landscape."""
    pres = df.dropna(subset=["x_m", "y_m"])
    if len(pres) < 10:
        return pd.DataFrame()
    rng = np.random.default_rng(seed)
    xmin, xmax = float(pres["x_m"].min()), float(pres["x_m"].max())
    ymin, ymax = float(pres["y_m"].min()), float(pres["y_m"].max())
    dx, dy = (xmax - xmin) * 0.05, (ymax - ymin) * 0.05
    bg = pd.DataFrame(
        {
            "x_m": rng.uniform(xmin - dx, xmax + dx, n),
            "y_m": rng.uniform(ymin - dy, ymax + dy, n),
            "presence": 0,
        }
    )
    try:
        from .landscape_features import extract_point_landscape

        bg = extract_point_landscape(bg, cfg, radii=[500])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Independent background landscape failed (%s); aborting RSF", exc)
        return pd.DataFrame()
    return bg


def _blocked_auc(
    model: Any,
    X: pd.DataFrame,
    y: pd.Series,
    groups: pd.Series,
    n_splits: int = 5,
) -> float:
    gkf = GroupKFold(n_splits=min(n_splits, int(groups.nunique())))
    scores = []
    for tr, te in gkf.split(X, y, groups=groups):
        if y.iloc[te].nunique() < 2:
            continue
        m = model
        # clone-like refit of unfitted pipelines
        from sklearn.base import clone

        est = clone(m)
        est.fit(X.iloc[tr], y.iloc[tr])
        proba = est.predict_proba(X.iloc[te])[:, 1]
        scores.append(float(roc_auc_score(y.iloc[te], proba)))
    return float(np.mean(scores)) if scores else float("nan")


def fit_habitat_rsf(df: pd.DataFrame, cfg: dict[str, Any]) -> dict[str, Any]:
    """Fit logistic GLM + RF presence–background RSF; write metrics and attach probs."""
    hcfg = cfg.get("habitat_model", {})
    if not hcfg.get("enabled", True):
        return {"skipped": True}

    cov = [c for c in COVARIATES if c in df.columns]
    if len(cov) < 2 or not {"x_m", "y_m"}.issubset(df.columns):
        logger.warning("Habitat RSF: insufficient covariates or coordinates")
        return {"skipped": True, "reason": "insufficient_features"}

    presence = df.dropna(subset=["x_m", "y_m"]).copy()
    presence["presence"] = 1
    n_bg = int(hcfg.get("n_background", max(500, len(presence))))
    bg = _sample_background(presence, n_bg, cfg["project"]["random_seed"], cfg)
    if bg.empty:
        return {"skipped": True, "reason": "background_failed"}

    cov = [c for c in COVARIATES if c in presence.columns and c in bg.columns]
    cov = [c for c in cov if c not in CIRCULAR_EXCLUDE]
    if len(cov) < 2:
        logger.warning("Habitat RSF: background missing landscape covariates")
        return {"skipped": True, "reason": "background_no_covariates"}

    use_cols = ["presence", "x_m", "y_m"] + cov
    data = pd.concat([presence[use_cols], bg[use_cols]], ignore_index=True)
    X = data[cov].apply(pd.to_numeric, errors="coerce")
    y = data["presence"].astype(int)
    mask = X.notna().all(axis=1)
    X, y = X.loc[mask], y.loc[mask]
    xy = data.loc[mask, ["x_m", "y_m"]]
    if len(X) < 40 or y.nunique() < 2:
        return {"skipped": True, "reason": "too_few_complete_rows"}

    block_m = float(hcfg.get("spatial_block_m", 2000))
    groups = _spatial_block_id(xy["x_m"], xy["y_m"], block_m)

    glm = Pipeline(
        [
            ("sc", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=cfg["project"]["random_seed"])),
        ]
    )
    rf = RandomForestClassifier(
        n_estimators=300,
        random_state=cfg["project"]["random_seed"],
        n_jobs=-1,
        class_weight="balanced_subsample",
        min_samples_leaf=5,
    )

    metrics_rows = []
    coef_rows = []
    tables = Path(cfg["paths"]["tables"])
    tables.mkdir(parents=True, exist_ok=True)
    models = Path(cfg["paths"]["models"])
    models.mkdir(parents=True, exist_ok=True)

    Xtr, Xte, ytr, yte = train_test_split(
        X, y, test_size=0.25, random_state=cfg["project"]["random_seed"], stratify=y
    )

    for name, model in [("logistic_glm", glm), ("random_forest", rf)]:
        try:
            blocked = _blocked_auc(model, X, y, groups)
            model.fit(Xtr, ytr)
            proba = model.predict_proba(Xte)[:, 1]
            leaky = float(roc_auc_score(yte, proba))
            metrics_rows.append(
                {
                    "model": name,
                    "roc_auc_blocked": blocked,
                    "roc_auc_random_split": leaky,
                    "roc_auc": blocked if np.isfinite(blocked) else leaky,
                    "n_train": len(Xtr),
                    "n_test": len(Xte),
                    "n_background": int((y == 0).sum()),
                    "n_presence": int((y == 1).sum()),
                    "spatial_block_m": block_m,
                    "primary": name == "logistic_glm",
                    "note": "blocked_cv_is_primary; random_split_is_optimistic",
                }
            )
            joblib.dump(model, models / f"habitat_rsf_{name}.joblib")
            if name == "logistic_glm":
                clf = model.named_steps["clf"]
                for feat, coef in zip(cov, clf.coef_.ravel()):
                    coef_rows.append({"model": name, "feature": feat, "coef": float(coef)})
            else:
                for feat, imp in zip(cov, model.feature_importances_):
                    coef_rows.append({"model": name, "feature": feat, "importance": float(imp)})
        except Exception as exc:  # noqa: BLE001
            logger.warning("Habitat model %s failed: %s", name, exc)

    metrics = pd.DataFrame(metrics_rows)
    coefs = pd.DataFrame(coef_rows)
    if len(metrics):
        metrics.to_csv(tables / "habitat_rsf_metrics.csv", index=False)
    if len(coefs):
        coefs.to_csv(tables / "habitat_rsf_coefs.csv", index=False)

    # VIF on standardized GLM features
    try:
        from statsmodels.stats.outliers_influence import variance_inflation_factor

        Xs = StandardScaler().fit_transform(X)
        vif_rows = [
            {"feature": c, "vif": float(variance_inflation_factor(Xs, i))}
            for i, c in enumerate(cov)
        ]
        pd.DataFrame(vif_rows).to_csv(tables / "habitat_rsf_vif.csv", index=False)
    except Exception as exc:  # noqa: BLE001
        logger.warning("RSF VIF failed: %s", exc)

    out_df = df.copy()
    out_df["habitat_rsf_prob"] = np.nan
    if len(metrics):
        # Prefer GLM even if RF random-split AUC is higher
        glm_rows = metrics[metrics["model"] == "logistic_glm"]
        best_name = (
            str(glm_rows.iloc[0]["model"]) if len(glm_rows) else str(metrics.iloc[0]["model"])
        )
        best = joblib.load(models / f"habitat_rsf_{best_name}.joblib")
        sub = out_df.copy()
        Xp = sub[cov].apply(pd.to_numeric, errors="coerce") if set(cov).issubset(sub.columns) else pd.DataFrame()
        ok = Xp.notna().all(axis=1) if len(Xp) else pd.Series(False, index=out_df.index)
        if ok.any():
            out_df.loc[Xp.index[ok], "habitat_rsf_prob"] = best.predict_proba(Xp.loc[ok])[:, 1]

        try:
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(6, 4))
            g = coefs[coefs["model"] == "logistic_glm"].dropna(subset=["coef"]).sort_values("coef")
            if len(g):
                ax.barh(g["feature"], g["coef"], color="#1d3557")
                ax.set_title("Habitat RSF — GLM coefficients (blocked design)")
                ax.axvline(0, color="gray", lw=0.8)
            fig.tight_layout()
            fig.savefig(Path(cfg["paths"]["figures"]) / "habitat_rsf_importance.png", dpi=150)
            plt.close(fig)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Habitat figure failed: %s", exc)

    logger.info("Habitat RSF complete: %s", metrics.to_dict(orient="records") if len(metrics) else "none")
    return {
        "metrics": metrics,
        "coefs": coefs,
        "df": out_df,
        "best_auc": float(metrics.loc[metrics["primary"] == True, "roc_auc"].max())  # noqa: E712
        if len(metrics) and "primary" in metrics.columns
        else (float(metrics["roc_auc"].max()) if len(metrics) else None),
    }
