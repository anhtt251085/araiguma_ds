"""Spatial clustering, KDE, and hotspot statistics."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN
from sklearn.neighbors import KernelDensity, NearestNeighbors

logger = logging.getLogger("raccoon_ds.spatial")


def cluster_captures(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    out["dbscan_label"] = -1
    out["hdbscan_label"] = -1

    if not {"x_m", "y_m"}.issubset(out.columns):
        return out

    coords = out[["x_m", "y_m"]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(coords) < cfg["spatial"]["dbscan_min_samples"]:
        return out

    db = DBSCAN(
        eps=cfg["spatial"]["dbscan_eps_m"],
        min_samples=cfg["spatial"]["dbscan_min_samples"],
    ).fit(coords.values)
    out.loc[coords.index, "dbscan_label"] = db.labels_

    try:
        import hdbscan

        clusterer = hdbscan.HDBSCAN(
            min_cluster_size=cfg["spatial"]["hdbscan_min_cluster_size"]
        )
        out.loc[coords.index, "hdbscan_label"] = clusterer.fit_predict(coords.values)
    except Exception as exc:  # noqa: BLE001
        logger.warning("HDBSCAN failed: %s", exc)
    return out


def kde_risk_grid(
    df: pd.DataFrame, cfg: dict[str, Any], grid_n: int = 100
) -> pd.DataFrame:
    if not {"x_m", "y_m"}.issubset(df.columns):
        return pd.DataFrame()

    coords = df[["x_m", "y_m"]].apply(pd.to_numeric, errors="coerce").dropna().values
    if len(coords) < 5:
        return pd.DataFrame()

    xmin, ymin = coords.min(axis=0)
    xmax, ymax = coords.max(axis=0)
    xx, yy = np.meshgrid(
        np.linspace(xmin, xmax, grid_n),
        np.linspace(ymin, ymax, grid_n),
    )
    xy = np.column_stack([xx.ravel(), yy.ravel()])
    bw = cfg["spatial"]["kde_bandwidth_m"]
    kde = KernelDensity(bandwidth=bw, kernel="gaussian").fit(coords)
    log_dens = kde.score_samples(xy)
    return pd.DataFrame(
        {
            "x_m": xy[:, 0],
            "y_m": xy[:, 1],
            "log_density": log_dens,
            "density": np.exp(log_dens),
        }
    )


def morans_i(
    df: pd.DataFrame, value_col: str = "weight_kg", n_perm: int = 999
) -> dict[str, float]:
    """Global Moran’s I with permutation p-value (kNN weights)."""
    needed = ["x_m", "y_m", value_col]
    if not set(needed).issubset(df.columns):
        return {"I": float("nan"), "p_value": float("nan"), "n": 0}

    sub = df.dropna(subset=needed).copy()
    sub["x_m"] = pd.to_numeric(sub["x_m"], errors="coerce")
    sub["y_m"] = pd.to_numeric(sub["y_m"], errors="coerce")
    sub = sub.dropna(subset=["x_m", "y_m", value_col])
    if len(sub) < 10:
        return {"I": float("nan"), "p_value": float("nan"), "n": len(sub)}

    xy = sub[["x_m", "y_m"]].values
    z = sub[value_col].values.astype(float)
    z = (z - z.mean()) / (z.std() + 1e-12)

    nn = NearestNeighbors(n_neighbors=min(9, len(sub))).fit(xy)
    inds = nn.kneighbors(return_distance=False)[:, 1:]
    n = len(z)
    W = np.zeros((n, n))
    for i, nbrs in enumerate(inds):
        W[i, nbrs] = 1.0
    W = W / (W.sum(axis=1, keepdims=True) + 1e-12)

    I = float((n / W.sum()) * (z @ W @ z) / (z @ z))
    null = []
    rng = np.random.default_rng(42)
    for _ in range(n_perm):
        zp = rng.permutation(z)
        null.append((n / W.sum()) * (zp @ W @ zp) / (zp @ zp))
    null = np.asarray(null)
    p = float((np.sum(np.abs(null) >= abs(I)) + 1) / (n_perm + 1))
    return {"I": I, "p_value": p, "n": n}


def getis_ord_gi_star(
    df: pd.DataFrame, value_col: str = "n_capt_local"
) -> pd.DataFrame:
    """Local Getis-Ord Gi* approximation using kNN weights."""
    out = df.copy()
    if not {"x_m", "y_m"}.issubset(out.columns):
        out["gi_star"] = np.nan
        out["hotspot"] = 0
        out["coldspot"] = 0
        return out

    coords = out[["x_m", "y_m"]].apply(pd.to_numeric, errors="coerce")
    valid = coords.dropna().index
    if len(valid) < 5:
        out["gi_star"] = np.nan
        out["hotspot"] = 0
        out["coldspot"] = 0
        return out

    work = out.loc[valid].copy()
    if value_col not in work.columns:
        work[value_col] = 1.0

    xy = work[["x_m", "y_m"]].values.astype(float)
    x = work[value_col].values.astype(float)
    k = min(8, len(work) - 1)
    nn = NearestNeighbors(n_neighbors=k + 1).fit(xy)
    dists, inds = nn.kneighbors()
    gi = []
    xbar, s = x.mean(), x.std(ddof=1) + 1e-12
    n = len(x)
    for i in range(n):
        nbr = inds[i, 1:]
        w = 1.0 / (dists[i, 1:] + 1.0)
        num = (w * x[nbr]).sum() - xbar * w.sum()
        den = s * np.sqrt((n * (w**2).sum() - w.sum() ** 2) / max(n - 1, 1))
        gi.append(num / (den + 1e-12))

    out["gi_star"] = np.nan
    out["hotspot"] = 0
    out["coldspot"] = 0
    out.loc[valid, "gi_star"] = gi
    out.loc[valid, "hotspot"] = (np.asarray(gi) > 1.96).astype(int)
    out.loc[valid, "coldspot"] = (np.asarray(gi) < -1.96).astype(int)
    return out
