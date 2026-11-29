"""Spatio-temporal hotspot intensity forecasting on a monthly grid.

The panel is a full lattice over the capture bounding box (including structural
zeros), not only cells that ever recorded a capture. Poisson GLM is primary;
RandomForest is a check. Persistence and seasonal-naive baselines are always
reported beside the model.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

logger = logging.getLogger("raccoon_ds.st_hotspot")


def _assign_cells(df: pd.DataFrame, cell_m: float) -> pd.DataFrame:
    out = df.dropna(subset=["x_m", "y_m", "capture_date"]).copy()
    out["capture_date"] = pd.to_datetime(out["capture_date"], errors="coerce")
    out = out.dropna(subset=["capture_date"])
    out["month"] = out["capture_date"].dt.to_period("M").dt.to_timestamp()
    out["cx"] = (out["x_m"] / cell_m).round().astype(int)
    out["cy"] = (out["y_m"] / cell_m).round().astype(int)
    return out


def _full_lattice(data: pd.DataFrame, cell_m: float) -> tuple[pd.DataFrame, list]:
    counts = data.groupby(["month", "cx", "cy"]).size().rename("n").reset_index()
    months = sorted(counts["month"].unique())
    xmin, xmax = int(data["cx"].min()), int(data["cx"].max())
    ymin, ymax = int(data["cy"].min()), int(data["cy"].max())
    cells = pd.DataFrame(
        [{"cx": cx, "cy": cy} for cx in range(xmin, xmax + 1) for cy in range(ymin, ymax + 1)]
    )
    panel = (
        cells.assign(key=1)
        .merge(pd.DataFrame({"month": months, "key": 1}), on="key")
        .drop(columns="key")
        .merge(counts, on=["month", "cx", "cy"], how="left")
    )
    panel["n"] = panel["n"].fillna(0.0)
    return panel.sort_values(["cx", "cy", "month"]), months


def _metrics(y_true: np.ndarray, y_hat: np.ndarray, name: str, n_train: int, n_test: int, cell_m: float) -> dict[str, Any]:
    return {
        "model": name,
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_hat))),
        "mae": float(mean_absolute_error(y_true, y_hat)),
        "r2": float(r2_score(y_true, y_hat)) if len(y_true) > 2 else float("nan"),
        "n_train": n_train,
        "n_test": n_test,
        "cell_size_m": cell_m,
        "y_true_mean": float(np.mean(y_true)),
        "y_hat_mean": float(np.mean(y_hat)),
    }


def forecast_st_hotspots(df: pd.DataFrame, cfg: dict[str, Any]) -> dict[str, Any]:
    """Predict next-month capture counts per grid cell from lag features."""
    scfg = cfg.get("st_hotspot", {})
    if not scfg.get("enabled", True):
        return {"skipped": True}
    if not {"x_m", "y_m", "capture_date"}.issubset(df.columns):
        return {"skipped": True, "reason": "missing_coords"}

    cell_m = float(scfg.get("cell_size_m", 1000))
    data = _assign_cells(df, cell_m)
    if len(data) < 50:
        return {"skipped": True, "reason": "too_few_points"}

    include_zeros = bool(scfg.get("include_zero_cells", True))
    if include_zeros:
        panel, months = _full_lattice(data, cell_m)
    else:
        counts = data.groupby(["month", "cx", "cy"]).size().rename("n").reset_index()
        months = sorted(counts["month"].unique())
        cells = counts[["cx", "cy"]].drop_duplicates()
        panel = (
            cells.assign(key=1)
            .merge(pd.DataFrame({"month": months, "key": 1}), on="key")
            .drop(columns="key")
            .merge(counts, on=["month", "cx", "cy"], how="left")
        )
        panel["n"] = panel["n"].fillna(0.0)
        panel = panel.sort_values(["cx", "cy", "month"])

    panel["prev_1m"] = panel.groupby(["cx", "cy"])["n"].shift(1)
    panel["prev_3m"] = panel.groupby(["cx", "cy"])["n"].transform(
        lambda s: s.shift(1).rolling(3, min_periods=1).mean()
    )
    panel["month_num"] = pd.to_datetime(panel["month"]).dt.month
    panel["month_sin"] = np.sin(2 * np.pi * panel["month_num"] / 12.0)
    panel["month_cos"] = np.cos(2 * np.pi * panel["month_num"] / 12.0)
    panel["target_next"] = panel.groupby(["cx", "cy"])["n"].shift(-1)
    train = panel.dropna(subset=["prev_1m", "target_next"]).copy()
    if len(train) < 40:
        return {"skipped": True, "reason": "sparse_panel"}

    feat_cols = ["prev_1m", "prev_3m", "month_sin", "month_cos", "n"]
    last_month = train["month"].max()
    tr = train[train["month"] < last_month]
    te = train[train["month"] == last_month]
    if len(tr) < 30 or len(te) < 5:
        cut = max(20, len(train) // 5)
        tr, te = train.iloc[:-cut], train.iloc[-cut:]

    yte = te["target_next"].to_numpy(dtype=float)
    persist = te["n"].to_numpy(dtype=float)
    # seasonal naive: same month last year if present
    te_key = te[["cx", "cy"]].copy()
    te_key["month_ly"] = te["month"] - pd.DateOffset(years=1)
    ly = panel.rename(columns={"month": "month_ly", "n": "n_ly"})
    merged_ly = te_key.merge(ly[["cx", "cy", "month_ly", "n_ly"]], on=["cx", "cy", "month_ly"], how="left")
    seasonal = merged_ly["n_ly"].fillna(te["prev_1m"]).to_numpy(dtype=float)

    rows = [
        _metrics(yte, persist, "persistence", len(tr), len(te), cell_m),
        _metrics(yte, seasonal, "seasonal_naive", len(tr), len(te), cell_m),
    ]

    # Poisson GLM (sklearn)
    try:
        from sklearn.linear_model import PoissonRegressor

        pois = PoissonRegressor(alpha=1e-4, max_iter=400)
        pois.fit(tr[feat_cols].fillna(0), tr["target_next"])
        pred_p = pois.predict(te[feat_cols].fillna(0))
        rows.append(_metrics(yte, pred_p, "poisson_glm", len(tr), len(te), cell_m))
        poisson_model = pois
    except Exception as exc:  # noqa: BLE001
        logger.warning("Poisson ST model failed: %s", exc)
        poisson_model = None
        pred_p = persist

    try:
        from sklearn.ensemble import RandomForestRegressor

        rf = RandomForestRegressor(
            n_estimators=200,
            random_state=cfg["project"]["random_seed"],
            n_jobs=-1,
            min_samples_leaf=4,
        )
        rf.fit(tr[feat_cols].fillna(0), tr["target_next"])
        pred_rf = rf.predict(te[feat_cols].fillna(0))
        rows.append(_metrics(yte, pred_rf, "random_forest", len(tr), len(te), cell_m))
        rf_model = rf
    except Exception as exc:  # noqa: BLE001
        logger.warning("RF ST model failed: %s", exc)
        rf_model = None
        pred_rf = persist

    metrics = pd.DataFrame(rows)
    # Primary = Poisson if present else RF; never claim win without beating persistence
    tables = Path(cfg["paths"]["tables"])
    tables.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(tables / "st_hotspot_metrics.csv", index=False)

    model = poisson_model if poisson_model is not None else rf_model
    if model is None:
        return {"skipped": True, "reason": "no_model"}

    latest = panel[panel["month"] == panel["month"].max()].dropna(subset=["prev_1m"]).copy()
    if latest.empty:
        latest = panel.groupby(["cx", "cy"]).tail(1).dropna(subset=["n"]).copy()
        latest["prev_1m"] = latest["n"]
        latest["prev_3m"] = latest["n"]
        latest["month_num"] = pd.to_datetime(latest["month"]).dt.month
        latest["month_sin"] = np.sin(2 * np.pi * latest["month_num"] / 12.0)
        latest["month_cos"] = np.cos(2 * np.pi * latest["month_num"] / 12.0)
    for c in feat_cols:
        if c not in latest.columns:
            latest[c] = 0.0
    latest["pred_next"] = model.predict(latest[feat_cols].fillna(0))
    latest["x_m"] = latest["cx"] * cell_m
    latest["y_m"] = latest["cy"] * cell_m
    latest["cell_size_m"] = cell_m
    pred = pd.to_numeric(latest["pred_next"], errors="coerce")
    med = float(pred.median()) if pred.notna().any() else 0.0
    q97 = float(pred.quantile(0.97)) if pred.notna().any() else 0.0
    thresh = max(2.0 * med if med > 0 else 0.2, q97)
    n_now = pd.to_numeric(latest.get("n"), errors="coerce").fillna(0.0)
    latest["is_elevated"] = (pred >= thresh) | (n_now >= 2.0)

    try:
        import geopandas as gpd

        gdf = gpd.GeoDataFrame(
            latest,
            geometry=gpd.points_from_xy(latest["x_m"], latest["y_m"]),
            crs=cfg["crs"]["projected"],
        ).to_crs(cfg["crs"]["geographic"])
        latest["lon"] = gdf.geometry.x
        latest["lat"] = gdf.geometry.y
    except Exception as exc:  # noqa: BLE001
        logger.warning("ST hotspot CRS convert failed: %s", exc)

    pred_dir = Path(cfg["paths"]["predictions"])
    pred_dir.mkdir(parents=True, exist_ok=True)
    cols_out = [
        c
        for c in [
            "cx",
            "cy",
            "x_m",
            "y_m",
            "lat",
            "lon",
            "n",
            "pred_next",
            "month",
            "cell_size_m",
            "is_elevated",
        ]
        if c in latest.columns
    ]
    surface = latest[cols_out].sort_values("pred_next", ascending=False)
    surface.to_csv(pred_dir / "hotspot_forecast_grid.csv", index=False)

    best = metrics.sort_values("mae").iloc[0]
    logger.info(
        "ST hotspot: best=%s MAE=%.3f persist MAE=%.3f cells=%d zeros_included=%s",
        best["model"],
        best["mae"],
        float(metrics.loc[metrics["model"] == "persistence", "mae"].iloc[0]),
        len(surface),
        include_zeros,
    )
    return {"metrics": metrics.to_dict(orient="records"), "surface": surface, "model": model}
