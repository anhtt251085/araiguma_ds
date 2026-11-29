"""Supervised learning, clustering, anomaly detection, and forecasting."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    GradientBoostingRegressor,
    IsolationForest,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold, train_test_split
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler

logger = logging.getLogger("raccoon_ds.modeling")

# Near-tautological / leakage-prone columns by regression target (honest baselines).
LEAKAGE_EXCLUDE: dict[str, set[str]] = {
    "weight_kg": {
        "log_w",
        "bci_w_over_l",
        "bci_w_over_l2",
        "bci_residual",
        "sex_x_weight",
        "sex_x_bci",
        "weight_class",
        "growth_percentile",
    },
    "body_length_cm": {
        "log_l",
        "bci_w_over_l",
        "bci_w_over_l2",
        "bci_residual",
        "sex_x_length",
        "sex_x_bci",
        "length_class",
        "age_class",
        "growth_percentile",
    },
    "high_intensity_day": {
        "n_captures",
        "day",
    },
}


def leakage_columns_for_target(target: str) -> set[str]:
    return set(LEAKAGE_EXCLUDE.get(target, set()))


def _feature_matrix(
    df: pd.DataFrame, target: str
) -> tuple[pd.DataFrame, pd.Series, list[str], list[str]]:
    y = df[target]
    drop_cols = {
        target,
        "record_id",
        "address",
        "address_key",
        "capture_time",
        "capture_date",
        "geometry",
        "precision",
        "month_key",
        "week_key",
        "group",
        "query_used",
        "provider",
        "source_file",
        "source_sheet",
        "notes",
        "dispatch_person",
        "mesh_id",
        "mesh_quad",
        "mesh_key",
        "address_town",
    }
    drop_cols |= leakage_columns_for_target(target)
    X = df.drop(columns=[c for c in drop_cols if c in df.columns], errors="ignore")
    leak = [c for c in X.columns if c.startswith("days_until_next")]
    X = X.drop(columns=leak, errors="ignore")

    # Drop high-cardinality / datetime leftovers
    for c in list(X.columns):
        if pd.api.types.is_datetime64_any_dtype(X[c]):
            X = X.drop(columns=[c])
    X = X.dropna(axis=1, how="all")

    num = [
        c
        for c in X.columns
        if pd.api.types.is_numeric_dtype(X[c]) and not pd.api.types.is_bool_dtype(X[c])
    ]
    cat = [c for c in X.columns if c not in num]

    # sklearn imputers choke on pandas <NA>; use numpy-friendly dtypes.
    if num:
        X[num] = X[num].apply(lambda s: pd.to_numeric(s, errors="coerce")).astype(float)
    if cat:
        for c in cat:
            X[c] = [
                np.nan if pd.isna(v) else str(v)
                for v in X[c].tolist()
            ]
    return X, y, num, cat


def write_leakage_audit(cfg: dict[str, Any], reg_metrics: pd.DataFrame | None = None) -> Path:
    """Document excluded features and honest regression baselines."""
    import json

    tables = Path(cfg["paths"]["tables"])
    tables.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "excluded_by_target": {k: sorted(v) for k, v in LEAKAGE_EXCLUDE.items()},
        "note": (
            "Biometric models exclude tautological transforms of the target "
            "(log_w, BCI ratios built from weight/length, etc.) for honest R²."
        ),
    }
    if reg_metrics is not None and len(reg_metrics):
        honest = {}
        for tgt, g in reg_metrics.groupby("target"):
            best = g.sort_values("rmse").iloc[0]
            honest[str(tgt)] = {
                "model": str(best["model"]),
                "rmse": float(best["rmse"]),
                "mae": float(best["mae"]),
                "r2": float(best["r2"]),
            }
        payload["honest_baselines"] = honest
    path = tables / "leakage_audit.json"
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return path


def make_preprocessor(num: list[str], cat: list[str]) -> ColumnTransformer:
    transformers = []
    if num:
        transformers.append(
            (
                "num",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="median")),
                        ("sc", StandardScaler()),
                    ]
                ),
                num,
            )
        )
    if cat:
        transformers.append(
            (
                "cat",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="most_frequent")),
                        (
                            "oh",
                            OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                        ),
                    ]
                ),
                cat,
            )
        )
    return ColumnTransformer(transformers, remainder="drop")


def temporal_train_test_split(
    df: pd.DataFrame, cfg: dict[str, Any]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.sort_values("capture_date") if "capture_date" in df.columns else df
    if cfg["modeling"]["temporal_split"] and "capture_date" in df.columns:
        cutoff = df["capture_date"].max() - pd.DateOffset(
            months=cfg["modeling"]["holdout_months"]
        )
        train = df[df["capture_date"] < cutoff].copy()
        test = df[df["capture_date"] >= cutoff].copy()
        if len(train) == 0 or len(test) == 0:
            return train_test_split(
                df,
                test_size=cfg["modeling"]["test_size"],
                random_state=cfg["project"]["random_seed"],
            )
        return train, test
    return train_test_split(
        df,
        test_size=cfg["modeling"]["test_size"],
        random_state=cfg["project"]["random_seed"],
    )


def _reg_models(seed: int) -> dict[str, Any]:
    models: dict[str, Any] = {
        "ridge": Ridge(alpha=1.0),
        "random_forest": RandomForestRegressor(
            n_estimators=300, random_state=seed, n_jobs=-1
        ),
        "gbr": GradientBoostingRegressor(random_state=seed),
        "mlp": MLPRegressor(
            hidden_layer_sizes=(64, 32), max_iter=400, random_state=seed
        ),
    }
    try:
        from xgboost import XGBRegressor

        models["xgboost"] = XGBRegressor(
            n_estimators=400,
            learning_rate=0.05,
            max_depth=5,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=seed,
            n_jobs=-1,
        )
    except ImportError:
        pass
    try:
        from lightgbm import LGBMRegressor

        models["lightgbm"] = LGBMRegressor(
            n_estimators=400, learning_rate=0.05, random_state=seed, verbose=-1
        )
    except ImportError:
        pass
    try:
        from catboost import CatBoostRegressor

        models["catboost"] = CatBoostRegressor(
            iterations=400,
            learning_rate=0.05,
            depth=6,
            verbose=0,
            random_seed=seed,
        )
    except ImportError:
        pass
    return models


def _clf_models(seed: int) -> dict[str, Any]:
    models: dict[str, Any] = {
        "logistic": LogisticRegression(max_iter=1000, random_state=seed),
        "random_forest": RandomForestClassifier(
            n_estimators=300, random_state=seed, n_jobs=-1
        ),
        "mlp": MLPClassifier(
            hidden_layer_sizes=(64, 32), max_iter=400, random_state=seed
        ),
    }
    try:
        from xgboost import XGBClassifier

        models["xgboost"] = XGBClassifier(
            n_estimators=400,
            learning_rate=0.05,
            max_depth=5,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=seed,
            n_jobs=-1,
            eval_metric="logloss",
        )
    except ImportError:
        pass
    try:
        from lightgbm import LGBMClassifier

        models["lightgbm"] = LGBMClassifier(
            n_estimators=400, learning_rate=0.05, random_state=seed, verbose=-1
        )
    except ImportError:
        pass
    try:
        from catboost import CatBoostClassifier

        models["catboost"] = CatBoostClassifier(
            iterations=400,
            learning_rate=0.05,
            depth=6,
            verbose=0,
            random_seed=seed,
        )
    except ImportError:
        pass
    return models


def evaluate_regression(
    df: pd.DataFrame, target: str, cfg: dict[str, Any]
) -> pd.DataFrame:
    data = df.dropna(subset=[target]).copy()
    if len(data) < 20:
        logger.warning("Too few rows for regression target %s", target)
        return pd.DataFrame()

    train, test = temporal_train_test_split(data, cfg)
    if len(train) < 10 or len(test) < 5:
        logger.warning("Insufficient train/test for %s", target)
        return pd.DataFrame()

    Xtr, ytr, num, cat = _feature_matrix(train, target)
    Xte, yte, _, _ = _feature_matrix(test, target)
    # Align columns
    Xte = Xte.reindex(columns=Xtr.columns)
    pre = make_preprocessor(num, cat)
    rows = []
    seed = cfg["project"]["random_seed"]
    wanted = set(cfg["modeling"]["models"]["regression"])

    Path(cfg["paths"]["models"]).mkdir(parents=True, exist_ok=True)
    for name, model in _reg_models(seed).items():
        if name not in wanted:
            continue
        try:
            pipe = Pipeline([("pre", pre), ("model", model)])
            pipe.fit(Xtr, ytr)
            pred = pipe.predict(Xte)
            rows.append(
                {
                    "target": target,
                    "model": name,
                    "rmse": float(np.sqrt(mean_squared_error(yte, pred))),
                    "mae": float(mean_absolute_error(yte, pred)),
                    "mape": float(
                        np.mean(np.abs((yte - pred) / (np.abs(yte) + 1e-6))) * 100
                    ),
                    "r2": float(r2_score(yte, pred)),
                    "n_train": len(train),
                    "n_test": len(test),
                }
            )
            joblib.dump(pipe, Path(cfg["paths"]["models"]) / f"reg_{target}_{name}.joblib")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Regression %s/%s failed: %s", target, name, exc)
    return pd.DataFrame(rows)


def evaluate_classification(
    df: pd.DataFrame, target: str, cfg: dict[str, Any]
) -> pd.DataFrame:
    from sklearn.base import clone

    data = df.dropna(subset=[target]).copy()
    # XGBoost requires integer class labels; pandas StringDtype is not `object`.
    if not pd.api.types.is_numeric_dtype(data[target]):
        le = LabelEncoder()
        data[target] = le.fit_transform(data[target].astype(str))
    data[target] = pd.to_numeric(data[target], errors="coerce").astype(int)
    if data[target].nunique() < 2 or len(data) < 20:
        logger.warning("Insufficient data for classification target %s", target)
        return pd.DataFrame()

    train, test = temporal_train_test_split(data, cfg)
    if len(train) < 10 or len(test) < 5:
        return pd.DataFrame()

    Xtr, ytr, num, cat = _feature_matrix(train, target)
    Xte, yte, _, _ = _feature_matrix(test, target)
    Xte = Xte.reindex(columns=Xtr.columns)
    ytr = pd.Series(np.asarray(ytr, dtype=int), index=ytr.index)
    yte = pd.Series(np.asarray(yte, dtype=int), index=yte.index)
    base_pre = make_preprocessor(num, cat)
    rows = []
    seed = cfg["project"]["random_seed"]
    wanted = set(cfg["modeling"]["models"]["classification"])
    Path(cfg["paths"]["models"]).mkdir(parents=True, exist_ok=True)

    for name, model in _clf_models(seed).items():
        if name not in wanted:
            continue
        try:
            est: Any = clone(model)
            if cfg["modeling"].get("calibrate_classifiers") and hasattr(
                est, "predict_proba"
            ):
                n_cv = min(3, int(ytr.value_counts().min()))
                if n_cv >= 2:
                    est = CalibratedClassifierCV(est, method="isotonic", cv=n_cv)
            pipe = Pipeline([("pre", clone(base_pre)), ("model", est)])
            pipe.fit(Xtr, ytr)
            pred = pipe.predict(Xte)
            row: dict[str, Any] = {
                "target": target,
                "model": name,
                "accuracy": float(accuracy_score(yte, pred)),
                "f1_macro": float(f1_score(yte, pred, average="macro", zero_division=0)),
                "n_train": len(train),
                "n_test": len(test),
            }
            model_step = pipe.named_steps["model"]
            if hasattr(model_step, "predict_proba") and yte.nunique() == 2:
                proba = model_step.predict_proba(pipe.named_steps["pre"].transform(Xte))[
                    :, 1
                ]
                row["roc_auc"] = float(roc_auc_score(yte, proba))
            rows.append(row)
            joblib.dump(
                pipe, Path(cfg["paths"]["models"]) / f"clf_{target}_{name}.joblib"
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Classification %s/%s failed: %s", target, name, exc)
    return pd.DataFrame(rows)


def spatial_temporal_cv_scores(
    df: pd.DataFrame, target: str, cfg: dict[str, Any]
) -> pd.DataFrame:
    """Grouped CV by district-year to reduce spatial/temporal leakage."""
    from sklearn.base import clone

    needed = [target, "district", "year"]
    if not set(needed).issubset(df.columns):
        return pd.DataFrame()

    data = df.dropna(subset=needed).copy()
    data["group"] = data["district"].astype(str) + "_" + data["year"].astype(str)
    n_groups = data["group"].nunique()
    if n_groups < 2 or len(data) < 20:
        return pd.DataFrame()

    X, y, num, cat = _feature_matrix(data, target)
    # Align groups to X after any column filtering; same row order as data.
    groups = data.loc[X.index, "group"]
    n_splits = min(cfg["modeling"]["cv"]["n_splits"], int(groups.nunique()))
    if n_splits < 2:
        return pd.DataFrame()
    gkf = GroupKFold(n_splits=n_splits)
    base_pre = make_preprocessor(num, cat)
    base_model = RandomForestRegressor(
        n_estimators=200, random_state=cfg["project"]["random_seed"], n_jobs=-1
    )
    rows = []
    for fold, (tr, te) in enumerate(gkf.split(X, y, groups=groups)):
        pipe = Pipeline([("pre", clone(base_pre)), ("model", clone(base_model))])
        pipe.fit(X.iloc[tr], y.iloc[tr])
        pred = pipe.predict(X.iloc[te])
        rows.append(
            {
                "fold": fold,
                "rmse": float(np.sqrt(mean_squared_error(y.iloc[te], pred))),
                "r2": float(r2_score(y.iloc[te], pred)),
            }
        )
    return pd.DataFrame(rows)


def anomaly_detection(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    cols = [
        c
        for c in ["body_length_cm", "weight_kg", "bci_residual", "capture_hour"]
        if c in df.columns
    ]
    out = df.copy()
    out["anomaly_iforest"] = 0
    if len(cols) >= 2:
        sub = out[cols].apply(pd.to_numeric, errors="coerce").dropna()
        if len(sub) >= 10:
            iso = IsolationForest(
                random_state=cfg["project"]["random_seed"], contamination=0.05
            )
            scores = iso.fit_predict(sub)
            out.loc[sub.index, "anomaly_iforest"] = (scores == -1).astype(int)

    # Spatial duplicate / geocode-cluster flags (same lat/lon rounded)
    out["anomaly_geocode_cluster"] = 0
    if {"lat", "lon"}.issubset(out.columns):
        geo = out.dropna(subset=["lat", "lon"]).copy()
        geo["_gk"] = (
            pd.to_numeric(geo["lat"], errors="coerce").round(4).astype(str)
            + "_"
            + pd.to_numeric(geo["lon"], errors="coerce").round(4).astype(str)
        )
        counts = geo["_gk"].value_counts()
        big = set(counts[counts >= 8].index)
        out.loc[geo.index, "anomaly_geocode_cluster"] = geo["_gk"].isin(big).astype(int)

    # Temporal residual spikes vs monthly mean daily rate
    out["anomaly_temporal_spike"] = 0
    if "capture_date" in out.columns:
        tmp = out.dropna(subset=["capture_date"]).copy()
        tmp["day"] = pd.to_datetime(tmp["capture_date"]).dt.floor("D")
        daily = tmp.groupby("day").size().rename("n").to_frame()
        daily["month"] = daily.index.to_period("M")
        daily["month_mean"] = daily.groupby("month")["n"].transform("mean")
        daily["spike"] = daily["n"] > (daily["month_mean"] * 2.5 + 2)
        spike_days = set(daily.index[daily["spike"]])
        day_key = pd.to_datetime(tmp["capture_date"]).dt.floor("D")
        out.loc[tmp.index, "anomaly_temporal_spike"] = day_key.isin(spike_days).astype(int)

    return out


def build_anomaly_report(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Summarize anomaly flags for QA / ops."""
    flags = [
        c
        for c in [
            "anomaly_iforest",
            "anomaly_geocode_cluster",
            "anomaly_temporal_spike",
            "bci_outlier",
        ]
        if c in df.columns
    ]
    rows = []
    for f in flags:
        s = pd.to_numeric(df[f], errors="coerce").fillna(0)
        rows.append({"flag": f, "n_flagged": int(s.sum()), "share": float(s.mean())})
    report = pd.DataFrame(rows)
    path = Path(cfg["paths"]["tables"]) / "anomaly_report.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    if len(report):
        report.to_csv(path, index=False)
    return report


def _monthly_capture_counts(df: pd.DataFrame) -> pd.DataFrame:
    data = df.dropna(subset=["capture_date"]).copy()
    data["capture_date"] = pd.to_datetime(data["capture_date"], errors="coerce")
    data = data.dropna(subset=["capture_date"])
    ts = data.set_index("capture_date").resample("MS").size().rename("y").reset_index()
    ts.columns = ["ds", "y"]
    ts["y"] = ts["y"].astype(float).clip(lower=0)
    return ts


def _mape(y_true: np.ndarray, y_hat: np.ndarray) -> float:
    return float(np.mean(np.abs((y_true - y_hat) / (np.abs(y_true) + 1e-6))) * 100)


def _rmse(y_true: np.ndarray, y_hat: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_hat) ** 2)))


def _seasonal_naive_value(ts: pd.DataFrame, ds) -> float:
    """Same calendar month one year earlier; else last observation."""
    target = pd.Timestamp(ds)
    prior = ts.loc[ts["ds"] == (target - pd.DateOffset(years=1)), "y"]
    if len(prior):
        return float(prior.iloc[0])
    past = ts.loc[ts["ds"] < target, "y"]
    return float(past.iloc[-1]) if len(past) else 0.0


def _persistence_value(ts: pd.DataFrame, ds) -> float:
    past = ts.loc[ts["ds"] < pd.Timestamp(ds), "y"]
    return float(past.iloc[-1]) if len(past) else 0.0


def _fit_prophet_log(train: pd.DataFrame):
    """Prophet on log1p(counts) with a hard count cap (3× training max).

    Additive Prophet on raw y produced negatives. Uncapped expm1(log-Prophet)
    exploded (1e16). Yearly seasonality is on only when ≥24 months exist.
    """
    from prophet import Prophet

    work = train.copy()
    y_max = float(np.nanmax(work["y"].to_numpy(dtype=float)))
    y_max = max(y_max, 1.0)
    work["y"] = np.log1p(work["y"].clip(lower=0))
    n = len(work)
    n_cp = int(min(5, max(1, n // 10)))
    m = Prophet(
        yearly_seasonality=n >= 24,
        weekly_seasonality=False,
        daily_seasonality=False,
        changepoint_prior_scale=0.05,
        seasonality_prior_scale=0.1,
        n_changepoints=n_cp,
        interval_width=0.8,
    )
    m.fit(work)
    return m, y_max


def _predict_prophet_log(model, future: pd.DataFrame, y_max: float) -> pd.DataFrame:
    pred = model.predict(future)
    hard_cap = max(3.0 * float(y_max), 1.0)
    for col in ("yhat", "yhat_lower", "yhat_upper"):
        pred[col] = np.expm1(pred[col]).clip(lower=0.0, upper=hard_cap)
    return pred


def forecast_monthly(
    df: pd.DataFrame, cfg: dict[str, Any], periods: int = 6
) -> pd.DataFrame:
    """Citywide monthly counts: Prophet (log1p) plus seasonal-naive and persistence."""
    if "capture_date" not in df.columns:
        return pd.DataFrame()
    ts = _monthly_capture_counts(df)
    if len(ts) < 14:
        return pd.DataFrame()
    Path(cfg["paths"]["models"]).mkdir(parents=True, exist_ok=True)

    future_idx = pd.date_range(ts["ds"].min(), ts["ds"].max() + pd.DateOffset(months=periods), freq="MS")
    out = pd.DataFrame({"ds": future_idx})
    out = out.merge(ts, on="ds", how="left")

    naive = []
    persist = []
    hist = ts.copy()
    for ds in out["ds"]:
        naive.append(_seasonal_naive_value(hist, ds))
        persist.append(_persistence_value(hist, ds))
        if ds not in set(hist["ds"]):
            hist = pd.concat([hist, pd.DataFrame({"ds": [ds], "y": [naive[-1]]})], ignore_index=True)
    out["yhat_naive"] = naive
    out["yhat_persist"] = persist

    try:
        model, y_max = _fit_prophet_log(ts)
        future = pd.DataFrame({"ds": out["ds"]})
        pred = _predict_prophet_log(model, future, y_max)
        out = out.merge(pred[["ds", "yhat", "yhat_lower", "yhat_upper"]], on="ds", how="left")
        out = out.rename(columns={"yhat": "yhat_prophet"})
        joblib.dump(model, Path(cfg["paths"]["models"]) / "prophet_monthly.joblib")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Prophet failed (%s); using seasonal naive", exc)
        out["yhat_prophet"] = out["yhat_naive"]
        out["yhat_lower"] = (out["yhat_naive"] * 0.7).clip(lower=0)
        out["yhat_upper"] = out["yhat_naive"] * 1.3

    out["preferred_model"] = "seasonal_naive"
    out["yhat"] = out["yhat_naive"]
    return out


def forecast_backtest(
    df: pd.DataFrame, cfg: dict[str, Any], min_train: int = 24, horizon: int = 1
) -> pd.DataFrame:
    """Rolling-origin 1-month-ahead: Prophet (log1p) vs seasonal naive vs persistence."""
    if "capture_date" not in df.columns:
        return pd.DataFrame()
    ts = _monthly_capture_counts(df)
    if len(ts) < min_train + horizon:
        logger.warning("Too few months for forecast backtest")
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    prophet_ok = True
    try:
        from prophet import Prophet  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        logger.warning("Prophet unavailable for backtest: %s", exc)
        prophet_ok = False

    for i in range(min_train, len(ts) - horizon + 1):
        train = ts.iloc[:i].copy()
        test = ts.iloc[i : i + horizon].copy()
        y_true = test["y"].to_numpy(dtype=float)
        ds_test = test["ds"].iloc[0]
        y_naive = np.array([_seasonal_naive_value(train, ds_test)], dtype=float)
        y_persist = np.array([_persistence_value(train, ds_test)], dtype=float)
        y_prophet = y_naive.copy()
        cover = float("nan")
        if prophet_ok:
            try:
                model, y_max = _fit_prophet_log(train)
                future = model.make_future_dataframe(periods=horizon, freq="MS")
                pred = _predict_prophet_log(model, future, y_max).tail(horizon)
                y_prophet = pred["yhat"].to_numpy(dtype=float)
                lo = pred["yhat_lower"].to_numpy(dtype=float)
                hi = pred["yhat_upper"].to_numpy(dtype=float)
                cover = float(np.mean((y_true >= lo) & (y_true <= hi)))
            except Exception as exc:  # noqa: BLE001
                logger.debug("Prophet origin %s failed: %s", ds_test, exc)
        rows.append(
            {
                "origin": str(train["ds"].iloc[-1].date()),
                "n_train": len(train),
                "y_true": float(y_true[0]),
                "yhat_prophet": float(y_prophet[0]),
                "yhat_naive": float(y_naive[0]),
                "yhat_persist": float(y_persist[0]),
                "mape_prophet": _mape(y_true, y_prophet),
                "mape_naive": _mape(y_true, y_naive),
                "mape_persist": _mape(y_true, y_persist),
                "rmse_prophet": _rmse(y_true, y_prophet),
                "rmse_naive": _rmse(y_true, y_naive),
                "rmse_persist": _rmse(y_true, y_persist),
                "coverage_prophet": cover,
            }
        )

    out = pd.DataFrame(rows)
    if not len(out):
        return out

    tables = Path(cfg["paths"]["tables"])
    tables.mkdir(parents=True, exist_ok=True)
    out.to_csv(tables / "forecast_backtest.csv", index=False)

    mae = {
        "prophet": float(np.mean(np.abs(out["y_true"] - out["yhat_prophet"]))),
        "seasonal_naive": float(np.mean(np.abs(out["y_true"] - out["yhat_naive"]))),
        "persistence": float(np.mean(np.abs(out["y_true"] - out["yhat_persist"]))),
    }
    finite = {k: v for k, v in mae.items() if np.isfinite(v)}
    winner = min(finite, key=finite.get) if finite else "seasonal_naive"
    summary = pd.DataFrame(
        [
            {
                "model": "prophet",
                "mape": float(out["mape_prophet"].mean()),
                "rmse": float(out["rmse_prophet"].mean()),
                "mae": mae["prophet"],
                "interval_coverage": float(pd.to_numeric(out["coverage_prophet"], errors="coerce").mean()),
                "n_origins": len(out),
                "winner": winner == "prophet",
            },
            {
                "model": "seasonal_naive",
                "mape": float(out["mape_naive"].mean()),
                "rmse": float(out["rmse_naive"].mean()),
                "mae": mae["seasonal_naive"],
                "interval_coverage": float("nan"),
                "n_origins": len(out),
                "winner": winner == "seasonal_naive",
            },
            {
                "model": "persistence",
                "mape": float(out["mape_persist"].mean()),
                "rmse": float(out["rmse_persist"].mean()),
                "mae": mae["persistence"],
                "interval_coverage": float("nan"),
                "n_origins": len(out),
                "winner": winner == "persistence",
            },
        ]
    )
    summary.to_csv(tables / "forecast_backtest_summary.csv", index=False)
    logger.info("Citywide forecast backtest winner=%s MAE=%s", winner, mae)

    try:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8.5, 4))
        origin = pd.to_datetime(out["origin"])
        ax.plot(origin, out["y_true"], "o-", color="#1F4E79", label="actual")
        ax.plot(origin, out["yhat_prophet"], "s--", color="#B85C38", label="Prophet (log1p)")
        ax.plot(origin, out["yhat_naive"], "^-.", color="#2E7D74", label="seasonal naive")
        ax.set_title("1-month-ahead citywide counts (non-negative)")
        ax.set_ylabel("captures")
        ax.legend()
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(Path(cfg["paths"]["figures"]) / "forecast_backtest.png", dpi=150)
        plt.close(fig)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Backtest plot failed: %s", exc)
    return out


def apply_preferred_forecast(fcst: pd.DataFrame, summary: pd.DataFrame | None) -> pd.DataFrame:
    """Set yhat to the backtest winner so DSS does not advertise a losing Prophet."""
    out = fcst.copy()
    winner = "seasonal_naive"
    if summary is not None and len(summary) and "winner" in summary.columns:
        w = summary.loc[summary["winner"].astype(str).str.lower().isin(["true", "1"]), "model"]
        if len(w):
            winner = str(w.iloc[0])
    col = {"prophet": "yhat_prophet", "seasonal_naive": "yhat_naive", "persistence": "yhat_persist"}.get(
        winner, "yhat_naive"
    )
    if col in out.columns:
        out["yhat"] = pd.to_numeric(out[col], errors="coerce").clip(lower=0)
    out["preferred_model"] = winner
    return out


def evaluate_intensity_risk(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Predict high-intensity capture days (top-quartile daily counts) — NOT trap success.

    Proxy for capture-success when trap-nights are unavailable.
    """
    if "capture_date" not in df.columns:
        return pd.DataFrame()
    data = df.dropna(subset=["capture_date"]).copy()
    data["day"] = pd.to_datetime(data["capture_date"]).dt.floor("D")
    daily = data.groupby("day").size().rename("n_captures").reset_index()
    q75 = float(daily["n_captures"].quantile(0.75))
    daily["high_intensity_day"] = (daily["n_captures"] >= q75).astype(int)

    # Attach mean weather / season from events that day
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
        wmean = data.groupby("day")[weather_cols].mean().reset_index()
        daily = daily.merge(wmean, on="day", how="left")
    daily["month"] = pd.to_datetime(daily["day"]).dt.month
    daily["dow"] = pd.to_datetime(daily["day"]).dt.dayofweek
    daily["capture_date"] = daily["day"]

    # Build a lean frame for classification
    feat = daily.rename(columns={"high_intensity_day": "high_intensity_day"}).copy()
    # evaluate_classification needs temporal split via capture_date
    rows = evaluate_classification(feat, "high_intensity_day", cfg)
    if len(rows):
        rows = rows.copy()
        rows["note"] = "proxy_high_intensity_day_NOT_trap_success"
        rows["threshold_q75"] = q75
        path = Path(cfg["paths"]["tables"]) / "intensity_risk_metrics.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        rows.to_csv(path, index=False)
    return rows
