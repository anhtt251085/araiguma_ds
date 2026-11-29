"""SHAP, permutation importance, and partial dependence."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.explainability")


def explain_model(
    model_path: str | Path,
    X: pd.DataFrame,
    y: pd.Series,
    cfg: dict[str, Any],
    max_samples: int = 500,
) -> dict[str, Any]:
    pipe = joblib.load(model_path)
    n = min(len(X), max_samples)
    if n == 0:
        return {"model_path": str(model_path), "error": "empty X"}

    Xs = X.sample(n, random_state=cfg["project"]["random_seed"])
    ys = y.loc[Xs.index]
    result: dict[str, Any] = {"model_path": str(model_path)}

    try:
        from sklearn.inspection import permutation_importance

        r = permutation_importance(
            pipe,
            Xs,
            ys,
            n_repeats=10,
            random_state=cfg["project"]["random_seed"],
            n_jobs=-1,
        )
        result["permutation_importance"] = {
            "feature_columns": list(Xs.columns),
            "importances_mean":  r.importances_mean.tolist(),
            "importances_std": r.importances_std.tolist(),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Permutation importance failed: %s", exc)

    try:
        import shap

        Xt = np.asarray(pipe.named_steps["pre"].transform(Xs), dtype=float)
        model = pipe.named_steps["model"]
        if hasattr(model, "calibrated_classifiers_"):
            model = model.calibrated_classifiers_[0].estimator

        # Prefer path-dependent TreeExplainer: avoids categorical-split /
        # interventional masker failures with LightGBM/CatBoost/XGBoost.
        try:
            explainer = shap.TreeExplainer(
                model, feature_perturbation="tree_path_dependent"
            )
            values = explainer.shap_values(Xt)
            if isinstance(values, list):
                values = np.mean([np.abs(v) for v in values], axis=0)
            mean_abs = np.abs(values).mean(axis=0)
        except Exception:
            bg = Xt if len(Xt) <= 100 else Xt[:100]
            explainer = shap.Explainer(model, bg)
            sv = explainer(Xt)
            values = sv.values
            mean_abs = np.abs(values).mean(axis=0)
            if np.ndim(mean_abs) > 1:
                mean_abs = np.abs(values).mean(axis=(0, 1))

        result["shap_mean_abs"] = np.asarray(mean_abs).tolist()
        tables = Path(cfg["paths"]["tables"])
        tables.mkdir(parents=True, exist_ok=True)
        np.save(tables / "shap_values.npy", np.asarray(values))
    except Exception as exc:  # noqa: BLE001
        logger.warning("SHAP failed: %s", exc)

    return result


def explain_best_regression(
    cfg: dict[str, Any],
    df: pd.DataFrame,
    target: str,
    metrics: pd.DataFrame,
) -> dict[str, Any]:
    """Explain the best model for a regression target by RMSE."""
    if metrics is None or len(metrics) == 0:
        return {}
    sub = metrics[metrics["target"] == target]
    if len(sub) == 0:
        return {}
    best = sub.sort_values("rmse").iloc[0]["model"]
    path = Path(cfg["paths"]["models"]) / f"reg_{target}_{best}.joblib"
    if not path.exists():
        return {}

    from .modeling import _feature_matrix

    data = df.dropna(subset=[target])
    X, y, _, _ = _feature_matrix(data, target)
    result = explain_model(path, X, y, cfg)

    # Partial dependence for top-3 numeric features by permutation importance
    try:
        from sklearn.inspection import PartialDependenceDisplay
        import matplotlib.pyplot as plt

        pipe = joblib.load(path)
        pi = result.get("permutation_importance") or {}
        cols = pi.get("feature_columns") or list(X.columns)
        imps = pi.get("importances_mean") or []
        if cols and imps:
            ranked = sorted(zip(cols, imps), key=lambda t: t[1], reverse=True)
            top = [c for c, _ in ranked if c in X.columns and pd.api.types.is_numeric_dtype(X[c])][:3]
            if top:
                Xs = X.sample(min(400, len(X)), random_state=0)
                # One panel per feature (ax must match feature count)
                fig, axes = plt.subplots(1, len(top), figsize=(4 * len(top), 3.5))
                if len(top) == 1:
                    axes = [axes]
                PartialDependenceDisplay.from_estimator(pipe, Xs, top, ax=axes)
                fig.tight_layout()
                fig_path = Path(cfg["paths"]["figures"]) / f"pdp_{target}.png"
                fig.savefig(fig_path, dpi=150)
                plt.close(fig)
                result["pdp_features"] = top
                result["pdp_figure"] = str(fig_path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("PDP failed: %s", exc)
    return result


def explain_best_classification(
    cfg: dict[str, Any],
    df: pd.DataFrame,
    target: str,
    metrics: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Explain best classifier (by ROC-AUC) for a classification target."""
    tables = Path(cfg["paths"]["tables"])
    if metrics is None or len(metrics) == 0:
        path = tables / f"{target}_metrics.csv"
        alt = tables / "intensity_risk_metrics.csv" if target == "high_intensity_day" else None
        if path.exists():
            metrics = pd.read_csv(path)
        elif alt is not None and alt.exists():
            metrics = pd.read_csv(alt)
        else:
            return {}
    sub = metrics[metrics["target"] == target] if "target" in metrics.columns else metrics
    if len(sub) == 0:
        return {}
    score_col = "roc_auc" if "roc_auc" in sub.columns else ("f1" if "f1" in sub.columns else None)
    if score_col is None:
        return {}
    best = sub.sort_values(score_col, ascending=False).iloc[0]["model"]
    model_path = Path(cfg["paths"]["models"]) / f"clf_{target}_{best}.joblib"
    if not model_path.exists():
        return {}

    from .modeling import _feature_matrix

    data = df.dropna(subset=[target]) if target in df.columns else df
    if target not in data.columns:
        return {}
    X, y, _, _ = _feature_matrix(data, target)
    result = explain_model(model_path, X, y, cfg)
    out = tables / f"explainability_{target}.json"
    import json

    out.write_text(json.dumps(result, default=str, indent=2), encoding="utf-8")
    return result


def explain_habitat_rsf(cfg: dict[str, Any], df: pd.DataFrame) -> dict[str, Any]:
    """Permutation + SHAP for habitat RSF random forest when available."""
    from .habitat_model import COVARIATES

    models = Path(cfg["paths"]["models"])
    path = models / "habitat_rsf_random_forest.joblib"
    if not path.exists():
        return {}
    cov = [c for c in COVARIATES if c in df.columns]
    if len(cov) < 2:
        return {}
    sub = df.dropna(subset=cov).copy()
    if "habitat_rsf_prob" not in sub.columns:
        return {}
    # Pseudo-label from fitted scores for permutation baseline
    X = sub[cov].apply(pd.to_numeric, errors="coerce").dropna()
    if len(X) < 30:
        return {}
    model = joblib.load(path)
    y_hat = (model.predict_proba(X)[:, 1] >= 0.5).astype(int)
    result: dict[str, Any] = {"model_path": str(path)}
    try:
        from sklearn.inspection import permutation_importance

        r = permutation_importance(
            model, X, y_hat, n_repeats=8, random_state=cfg["project"]["random_seed"], n_jobs=-1
        )
        result["permutation_importance"] = {
            "feature_columns": list(X.columns),
            "importances_mean": r.importances_mean.tolist(),
            "importances_std": r.importances_std.tolist(),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Habitat RSF permutation failed: %s", exc)
    try:
        import shap

        explainer = shap.TreeExplainer(model, feature_perturbation="tree_path_dependent")
        Xs = X.sample(min(400, len(X)), random_state=0)
        values = explainer.shap_values(Xs)
        if isinstance(values, list):
            values = values[1] if len(values) > 1 else values[0]
        result["shap_mean_abs"] = np.abs(values).mean(axis=0).tolist()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Habitat RSF SHAP failed: %s", exc)

    import json

    out = Path(cfg["paths"]["tables"]) / "explainability_habitat_rsf.json"
    out.write_text(json.dumps(result, default=str, indent=2), encoding="utf-8")
    return result


def annotate_traps_why(traps: pd.DataFrame) -> pd.DataFrame:
    """Manager-facing one-liner from score components."""
    if traps is None or len(traps) == 0:
        return traps if traps is not None else pd.DataFrame()
    out = traps.copy()
    reasons = []
    for _, row in out.iterrows():
        parts = []
        for key, label in [
            ("score_kde", "historical hotspot density"),
            ("score_st", "next-month forecast intensity"),
            ("score_rsf", "fitted habitat preference"),
        ]:
            if key in out.columns and pd.notna(row.get(key)):
                parts.append(f"{label}={float(row[key]):.2f}")
        blend = float(row["blend_score"]) if "blend_score" in out.columns and pd.notna(row.get("blend_score")) else None
        head = f"Blend={blend:.2f}" if blend is not None else "Selected site"
        reasons.append(f"{head} (" + "; ".join(parts) + ")" if parts else head)
    out["why_this_site"] = reasons
    if {"score_kde", "score_st", "score_rsf"}.issubset(out.columns):
        out["score_components"] = out.apply(
            lambda r: f"kde={r['score_kde']:.3f};st={r['score_st']:.3f};rsf={r['score_rsf']:.3f}",
            axis=1,
        )
    return out
