"""Multi-objective trap placement optimization."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.optimization")


def candidate_sites_from_hotspots(
    df: pd.DataFrame, kde_grid: pd.DataFrame, top_k: int = 200
) -> pd.DataFrame:
    if kde_grid is not None and len(kde_grid) > 0 and "density" in kde_grid.columns:
        sites = kde_grid.nlargest(top_k, "density")[["x_m", "y_m", "density"]].reset_index(
            drop=True
        )
        return sites

    cols = [c for c in ["x_m", "y_m", "lat", "lon"] if c in df.columns]
    if "x_m" not in cols or "y_m" not in cols:
        return pd.DataFrame()
    sites = df.dropna(subset=["x_m", "y_m"])[cols].drop_duplicates().head(top_k)
    sites = sites.reset_index(drop=True)
    sites["density"] = 1.0
    return sites


def blend_site_scores(
    sites: pd.DataFrame,
    cfg: dict[str, Any],
    hotspot_surface: pd.DataFrame | None = None,
    rsf_points: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Blend KDE density + ST forecast + nearby RSF probability; return sites with score cols."""
    out = sites.copy()
    weights = cfg.get("optimization", {}).get(
        "score_weights", {"kde": 0.5, "st_forecast": 0.3, "rsf": 0.2}
    )
    wk = float(weights.get("kde", 0.5))
    ws = float(weights.get("st_forecast", 0.3))
    wr = float(weights.get("rsf", 0.2))
    dens = out["density"].to_numpy(dtype=float) if "density" in out.columns else np.ones(len(out))
    dens_n = dens / (np.nanmax(dens) + 1e-12)

    st_n = np.zeros(len(out))
    if (
        hotspot_surface is not None
        and len(hotspot_surface)
        and {"x_m", "y_m", "pred_next"}.issubset(hotspot_surface.columns)
    ):
        sxy = out[["x_m", "y_m"]].to_numpy(dtype=float)
        hxy = hotspot_surface[["x_m", "y_m"]].to_numpy(dtype=float)
        hp = hotspot_surface["pred_next"].to_numpy(dtype=float)
        for i, (x, y) in enumerate(sxy):
            j = int(np.argmin((hxy[:, 0] - x) ** 2 + (hxy[:, 1] - y) ** 2))
            st_n[i] = hp[j]
        st_n = st_n / (np.nanmax(st_n) + 1e-12)

    rsf_n = np.zeros(len(out))
    if (
        rsf_points is not None
        and len(rsf_points)
        and {"x_m", "y_m", "habitat_rsf_prob"}.issubset(rsf_points.columns)
    ):
        sub = rsf_points.dropna(subset=["x_m", "y_m", "habitat_rsf_prob"])
        if len(sub):
            sxy = out[["x_m", "y_m"]].to_numpy(dtype=float)
            rxy = sub[["x_m", "y_m"]].to_numpy(dtype=float)
            rp = sub["habitat_rsf_prob"].to_numpy(dtype=float)
            for i, (x, y) in enumerate(sxy):
                j = int(np.argmin((rxy[:, 0] - x) ** 2 + (rxy[:, 1] - y) ** 2))
                rsf_n[i] = rp[j]
            rsf_n = rsf_n / (np.nanmax(rsf_n) + 1e-12)

    out["score_kde"] = dens_n
    out["score_st"] = st_n
    out["score_rsf"] = rsf_n
    out["blend_score"] = wk * dens_n + ws * st_n + wr * rsf_n
    return out


def optimize_trap_placement(
    sites: pd.DataFrame,
    cfg: dict[str, Any],
    risk: np.ndarray | None = None,
) -> pd.DataFrame:
    """Greedy trap selection maximizing risk/density under spacing constraints."""
    if sites is None or len(sites) == 0:
        return pd.DataFrame()

    n_traps = int(cfg["optimization"]["n_traps"])
    max_d = float(cfg["optimization"]["max_distance_between_traps_m"])
    xy = sites[["x_m", "y_m"]].values.astype(float)

    if risk is None:
        if "blend_score" in sites.columns:
            risk = sites["blend_score"].values.astype(float)
        elif "density" in sites.columns:
            risk = sites["density"].values.astype(float)
        else:
            risk = np.ones(len(sites))

    selected: list[int] = []

    def min_dist(i: int, chosen: list[int]) -> float:
        if not chosen:
            return float("inf")
        d = np.sqrt(((xy[i] - xy[chosen]) ** 2).sum(axis=1)).min()
        return float(d)

    order = np.argsort(-risk)
    for i in order:
        if len(selected) >= n_traps:
            break
        if min_dist(int(i), selected) >= max_d * 0.25:
            selected.append(int(i))

    for i in order:
        if len(selected) >= n_traps:
            break
        if int(i) not in selected:
            selected.append(int(i))

    out = sites.iloc[selected].copy()
    out["trap_id"] = np.arange(1, len(out) + 1)
    out["objective_risk"] = risk[selected]
    # Optional NSGA-II when pymoo installed (documented fallback: greedy spacing)
    try:
        import pymoo  # noqa: F401

        out["optimizer"] = "greedy_spacing(+pymoo_available)"
    except ImportError:
        out["optimizer"] = "greedy_spacing"
    logger.info("Selected %d trap sites (requested %d)", len(out), n_traps)
    return out.reset_index(drop=True)


def optimize_inspection_route(traps: pd.DataFrame) -> pd.DataFrame:
    """Nearest-neighbor TSP heuristic on trap coordinates."""
    if traps is None or len(traps) == 0 or not {"x_m", "y_m"}.issubset(traps.columns):
        return traps if traps is not None else pd.DataFrame()

    xy = traps[["x_m", "y_m"]].values.astype(float)
    n = len(xy)
    unvisited = set(range(n))
    route = [0]
    unvisited.remove(0)
    while unvisited:
        last = route[-1]
        nxt = min(
            unvisited,
            key=lambda j: float(np.linalg.norm(xy[last] - xy[j])),
        )
        route.append(nxt)
        unvisited.remove(nxt)

    ordered = traps.iloc[route].copy().reset_index(drop=True)
    ordered["route_order"] = np.arange(1, len(ordered) + 1)
    return ordered


def trap_counterfactual(
    traps: pd.DataFrame,
    captures: pd.DataFrame,
    cfg: dict[str, Any],
    radius_m: float = 500.0,
) -> pd.DataFrame:
    """Share of historical captures within radius of optimized traps."""
    if traps is None or captures is None or not len(traps) or not len(captures):
        return pd.DataFrame()
    if not {"x_m", "y_m"}.issubset(traps.columns) or not {"x_m", "y_m"}.issubset(captures.columns):
        return pd.DataFrame()
    txy = traps[["x_m", "y_m"]].to_numpy(dtype=float)
    cxy = captures.dropna(subset=["x_m", "y_m"])[["x_m", "y_m"]].to_numpy(dtype=float)
    if len(cxy) == 0:
        return pd.DataFrame()
    covered = 0
    for x, y in cxy:
        d = np.sqrt((txy[:, 0] - x) ** 2 + (txy[:, 1] - y) ** 2).min()
        if d <= radius_m:
            covered += 1
    out = pd.DataFrame(
        [
            {
                "n_traps": len(traps),
                "n_captures": len(cxy),
                "n_covered": covered,
                "coverage_share": covered / len(cxy),
                "radius_m": radius_m,
            }
        ]
    )
    path = Path(cfg["paths"]["tables"]) / "trap_counterfactual.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False)
    return out


def exclude_infeasible_sites(sites: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Drop candidates sitting on waterway centerlines (not deployable cages)."""
    if sites is None or len(sites) == 0 or not {"x_m", "y_m"}.issubset(sites.columns):
        return sites if sites is not None else pd.DataFrame()
    buf_m = float(cfg.get("optimization", {}).get("exclude_water_buffer_m", 15))
    if buf_m <= 0:
        return sites
    try:
        from .enrichment import _load_or_fetch_waterways
        import geopandas as gpd

        water = _load_or_fetch_waterways(cfg)
        if water is None or len(water) == 0:
            return sites
        gdf = gpd.GeoDataFrame(
            sites.copy(),
            geometry=gpd.points_from_xy(sites["x_m"], sites["y_m"]),
            crs=cfg["crs"]["projected"],
        )
        joined = gdf.sjoin_nearest(water[["geometry"]], how="left", distance_col="_d_water")
        joined = joined.sort_values("_d_water").groupby(level=0).first()
        keep = joined["_d_water"].fillna(np.inf) >= buf_m
        out = sites.loc[keep.to_numpy()].reset_index(drop=True)
        logger.info("Infeasible water filter: %d → %d sites (buffer=%s m)", len(sites), len(out), buf_m)
        return out if len(out) else sites
    except Exception as exc:  # noqa: BLE001
        logger.warning("Infeasible-site filter skipped: %s", exc)
        return sites


def _coverage_share(traps: pd.DataFrame, captures: pd.DataFrame, radius_m: float) -> float:
    if traps is None or captures is None or not len(traps) or not len(captures):
        return float("nan")
    txy = traps[["x_m", "y_m"]].to_numpy(dtype=float)
    cxy = captures.dropna(subset=["x_m", "y_m"])[["x_m", "y_m"]].to_numpy(dtype=float)
    if len(cxy) == 0:
        return float("nan")
    covered = 0
    for x, y in cxy:
        d = np.sqrt((txy[:, 0] - x) ** 2 + (txy[:, 1] - y) ** 2).min()
        if d <= radius_m:
            covered += 1
    return covered / len(cxy)


def prospective_trap_evaluation(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    hotspot_surface: pd.DataFrame | None = None,
    radius_m: float = 500.0,
) -> pd.DataFrame:
    """Place traps on years < holdout_year; score coverage of holdout-year captures.

    Baselines: random, KDE-only, ST-only, RSF-only, configured blend, equal weights.
    """
    from .spatial_stats import kde_risk_grid

    oc = cfg.get("optimization", {})
    holdout_year = int(oc.get("holdout_year", 2025))
    if "capture_date" not in df.columns or not {"x_m", "y_m"}.issubset(df.columns):
        return pd.DataFrame()
    data = df.dropna(subset=["x_m", "y_m", "capture_date"]).copy()
    data["capture_date"] = pd.to_datetime(data["capture_date"], errors="coerce")
    data["year"] = data["capture_date"].dt.year
    train = data[data["year"] < holdout_year]
    test = data[data["year"] == holdout_year]
    if len(train) < 30 or len(test) < 10:
        logger.warning("Prospective trap eval skipped (train=%d test=%d)", len(train), len(test))
        return pd.DataFrame()

    kde = kde_risk_grid(train, cfg)
    sites = candidate_sites_from_hotspots(train, kde)
    sites = exclude_infeasible_sites(sites, cfg)
    rsf_pts = train if "habitat_rsf_prob" in train.columns else None
    st_surf = hotspot_surface

    recipes = {
        "random": None,
        "kde_only": {"kde": 1.0, "st_forecast": 0.0, "rsf": 0.0},
        "st_only": {"kde": 0.0, "st_forecast": 1.0, "rsf": 0.0},
        "rsf_only": {"kde": 0.0, "st_forecast": 0.0, "rsf": 1.0},
        "blend_default": oc.get("score_weights", {"kde": 0.5, "st_forecast": 0.3, "rsf": 0.2}),
        "blend_equal": {"kde": 1 / 3, "st_forecast": 1 / 3, "rsf": 1 / 3},
    }

    rng = np.random.default_rng(cfg["project"]["random_seed"])
    rows = []
    for name, weights in recipes.items():
        cfg2 = {**cfg, "optimization": {**oc, "score_weights": weights or oc.get("score_weights", {})}}
        if name == "random":
            idx = rng.choice(len(sites), size=min(int(oc.get("n_traps", 25)), len(sites)), replace=False)
            traps = sites.iloc[sorted(idx)].copy()
        else:
            scored = blend_site_scores(sites, cfg2, hotspot_surface=st_surf, rsf_points=rsf_pts)
            traps = optimize_trap_placement(scored, cfg2)
        share = _coverage_share(traps, test, radius_m)
        rows.append(
            {
                "method": name,
                "holdout_year": holdout_year,
                "n_train": len(train),
                "n_test": len(test),
                "n_traps": len(traps) if traps is not None else 0,
                "coverage_share": share,
                "radius_m": radius_m,
                "eval": "prospective_holdout_year",
            }
        )

    out = pd.DataFrame(rows)
    path = Path(cfg["paths"]["tables"]) / "trap_prospective.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False)
    logger.info("Prospective trap eval:\n%s", out.to_string(index=False))
    return out
