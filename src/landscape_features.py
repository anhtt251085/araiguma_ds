"""Multi-scale buffer + district landscape features (additive to point distances).

Designed for geocode collapse (town/district centroids): buffers summarize
composition/configuration around each coordinate, and district_* columns
describe the district footprint itself. Existing point features
(dist_*, ndvi, weather) are left unchanged.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.landscape")

DEFAULT_RADII = [100, 250, 500, 1000]


def enrich_landscape_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Attach buffer multi-scale + district landscape + elevation (additive)."""
    lcfg = cfg.get("landscape", {})
    if not lcfg.get("enabled", True):
        logger.info("Landscape multi-scale enrichment disabled")
        return df

    out = df.copy()
    try:
        import geopandas as gpd  # noqa: F401
    except ImportError:
        logger.warning("geopandas missing; skip landscape features")
        return out

    out = _enrich_elevation(out, cfg)
    out = _enrich_buffer_landscape(out, cfg)
    out = _enrich_district_landscape(out, cfg)
    return out


# ---------------------------------------------------------------------------
# Layers
# ---------------------------------------------------------------------------


def _load_layers(cfg: dict[str, Any]) -> dict[str, Any]:
    """Load forest / farm / urban polygons + waterway lines (EPSG projected)."""
    from .enrichment import (
        _load_or_fetch_osm_polygons,
        _load_or_fetch_waterways,
    )

    layers: dict[str, Any] = {}
    try:
        layers["forest"] = _load_or_fetch_osm_polygons(
            cfg,
            "forest",
            "data/external/forests_ota.gpkg",
            {"landuse": ["forest"], "natural": ["wood"]},
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Forest layer unavailable for buffers: %s", exc)
        layers["forest"] = None

    try:
        layers["farm"] = _load_or_fetch_osm_polygons(
            cfg,
            "farmland",
            "data/external/farmland_ota.gpkg",
            {"landuse": ["farmland", "orchard", "meadow"]},
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Farm layer unavailable for buffers: %s", exc)
        layers["farm"] = None

    try:
        layers["urban"] = _load_or_fetch_osm_polygons(
            cfg,
            "urban",
            "data/external/urban_ota.gpkg",
            {
                "landuse": ["residential", "commercial", "industrial", "retail"],
            },
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Urban layer unavailable for buffers: %s", exc)
        layers["urban"] = None

    try:
        layers["water"] = _load_or_fetch_waterways(cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Waterways unavailable for buffers: %s", exc)
        layers["water"] = None

    return layers


def _polygon_area_in_buffer(gdf: Any, buf: Any) -> tuple[float, int, float, float]:
    """Return (intersect_area, n_patches, edge_length, largest_patch_area)."""
    if gdf is None or len(gdf) == 0 or buf is None or buf.is_empty:
        return 0.0, 0, 0.0, 0.0
    try:
        idx = list(gdf.sindex.intersection(buf.bounds))
    except Exception:  # noqa: BLE001
        idx = list(range(len(gdf)))
    if not idx:
        return 0.0, 0, 0.0, 0.0
    sub = gdf.iloc[idx]
    inter = sub.geometry.intersection(buf)
    inter = inter[~inter.is_empty]
    if inter.empty:
        return 0.0, 0, 0.0, 0.0
    areas = inter.area.to_numpy(dtype=float)
    perims = inter.length.to_numpy(dtype=float)  # perimeter for polygons
    return float(areas.sum()), int(len(areas)), float(perims.sum()), float(areas.max())


def _water_metrics_in_buffer(water: Any, buf: Any, line_buffer_m: float = 10.0) -> tuple[float, float, int]:
    """Return (total_length_m, water_area_proxy, n_segments)."""
    if water is None or len(water) == 0 or buf is None or buf.is_empty:
        return 0.0, 0.0, 0
    try:
        idx = list(water.sindex.intersection(buf.bounds))
    except Exception:  # noqa: BLE001
        idx = list(range(len(water)))
    if not idx:
        return 0.0, 0.0, 0
    sub = water.iloc[idx]
    clipped = sub.geometry.intersection(buf)
    clipped = clipped[~clipped.is_empty]
    if clipped.empty:
        return 0.0, 0.0, 0
    length = float(clipped.length.sum())
    # Area proxy: buffer lines then intersect (composition %)
    try:
        area = float(clipped.buffer(line_buffer_m).intersection(buf).area.sum())
    except Exception:  # noqa: BLE001
        area = length * line_buffer_m * 2.0
    return length, area, int(len(clipped))


def _shannon(shares: list[float]) -> float:
    total = sum(shares)
    if total <= 0:
        return 0.0
    h = 0.0
    for s in shares:
        if s <= 0:
            continue
        p = s / total
        h -= p * np.log(p + 1e-12)
    return float(h)


def _buffer_row_features(
    x: float,
    y: float,
    layers: dict[str, Any],
    radii: list[int],
) -> dict[str, float]:
    from shapely.geometry import Point

    pt = Point(float(x), float(y))
    feats: dict[str, float] = {}
    for r in radii:
        buf = pt.buffer(float(r))
        buf_area = float(buf.area) + 1e-12
        f_area, f_n, f_edge, f_max = _polygon_area_in_buffer(layers.get("forest"), buf)
        a_area, a_n, a_edge, a_max = _polygon_area_in_buffer(layers.get("farm"), buf)
        u_area, u_n, u_edge, u_max = _polygon_area_in_buffer(layers.get("urban"), buf)
        w_len, w_area, w_n = _water_metrics_in_buffer(layers.get("water"), buf)

        forest_pct = 100.0 * f_area / buf_area
        farm_pct = 100.0 * a_area / buf_area
        urban_pct = 100.0 * u_area / buf_area
        water_pct = 100.0 * w_area / buf_area

        feats[f"buf_{r}m_forest_pct"] = forest_pct
        feats[f"buf_{r}m_farm_pct"] = farm_pct
        feats[f"buf_{r}m_urban_pct"] = urban_pct
        feats[f"buf_{r}m_water_pct"] = water_pct
        feats[f"buf_{r}m_water_length_m"] = w_len
        feats[f"buf_{r}m_water_n"] = float(w_n)

        # Configuration
        feats[f"buf_{r}m_forest_n_patches"] = float(f_n)
        feats[f"buf_{r}m_farm_n_patches"] = float(a_n)
        feats[f"buf_{r}m_urban_n_patches"] = float(u_n)
        # Edge density (m / ha)
        ha = buf_area / 10000.0
        feats[f"buf_{r}m_forest_edge_density"] = (f_edge / ha) if ha > 0 else 0.0
        feats[f"buf_{r}m_farm_edge_density"] = (a_edge / ha) if ha > 0 else 0.0
        feats[f"buf_{r}m_urban_edge_density"] = (u_edge / ha) if ha > 0 else 0.0
        # Fragmentation / connectivity proxies
        feats[f"buf_{r}m_forest_lpi"] = 100.0 * f_max / buf_area  # largest patch index
        feats[f"buf_{r}m_forest_connectivity"] = 1.0 / (1.0 + f_n)  # fewer patches → higher
        feats[f"buf_{r}m_shannon"] = _shannon([f_area, a_area, u_area, w_area])
        # Natural vs developed
        feats[f"buf_{r}m_natural_pct"] = forest_pct + water_pct
        feats[f"buf_{r}m_developed_pct"] = urban_pct + farm_pct
    return feats


def _enrich_buffer_landscape(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    lcfg = cfg.get("landscape", {})
    radii = [int(r) for r in lcfg.get("buffer_radii_m", DEFAULT_RADII)]
    cache_path = Path(lcfg.get("cache_path", "data/external/landscape_buffer_cache.parquet"))
    cache_path.parent.mkdir(parents=True, exist_ok=True)

    out = df.copy()
    if not {"lat", "lon"}.issubset(out.columns):
        return out
    if not {"x_m", "y_m"}.issubset(out.columns):
        # project if needed
        try:
            import geopandas as gpd

            valid = out["lat"].notna() & out["lon"].notna()
            gdf = gpd.GeoDataFrame(
                out.loc[valid],
                geometry=gpd.points_from_xy(
                    pd.to_numeric(out.loc[valid, "lon"], errors="coerce"),
                    pd.to_numeric(out.loc[valid, "lat"], errors="coerce"),
                ),
                crs=cfg["crs"]["geographic"],
            ).to_crs(cfg["crs"]["projected"])
            out.loc[valid, "x_m"] = gdf.geometry.x.to_numpy()
            out.loc[valid, "y_m"] = gdf.geometry.y.to_numpy()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Cannot project for buffers: %s", exc)
            return out

    decimals = int(lcfg.get("lat_lon_decimals", 4))
    tmp = out.dropna(subset=["lat", "lon", "x_m", "y_m"]).copy()
    if tmp.empty:
        return out
    tmp["_lk"] = (
        pd.to_numeric(tmp["lat"], errors="coerce").round(decimals).astype(str)
        + "_"
        + pd.to_numeric(tmp["lon"], errors="coerce").round(decimals).astype(str)
    )
    unique = (
        tmp.groupby("_lk", as_index=False)
        .agg(x_m=("x_m", "first"), y_m=("y_m", "first"), lat=("lat", "first"), lon=("lon", "first"))
    )

    cache = pd.read_parquet(cache_path) if cache_path.exists() else pd.DataFrame()
    known = set(cache["_lk"].astype(str)) if len(cache) and "_lk" in cache.columns else set()
    need = unique[~unique["_lk"].isin(known)].copy()
    logger.info(
        "Landscape buffers: %d unique coords (%d cached, %d new), radii=%s",
        len(unique),
        len(known & set(unique["_lk"])),
        len(need),
        radii,
    )

    if len(need):
        layers = _load_layers(cfg)
        rows = []
        for _, r in need.iterrows():
            feats = _buffer_row_features(float(r["x_m"]), float(r["y_m"]), layers, radii)
            feats["_lk"] = r["_lk"]
            rows.append(feats)
        new_df = pd.DataFrame(rows)
        cache = pd.concat([cache, new_df], ignore_index=True) if len(cache) else new_df
        cache = cache.drop_duplicates("_lk", keep="last")
        cache.to_parquet(cache_path, index=False)

    if not len(cache) or "_lk" not in cache.columns:
        return out

    feat_cols = [c for c in cache.columns if c != "_lk"]
    out["_lk"] = (
        pd.to_numeric(out["lat"], errors="coerce").round(decimals).astype(str)
        + "_"
        + pd.to_numeric(out["lon"], errors="coerce").round(decimals).astype(str)
    )
    merged = out.merge(cache[["_lk"] + feat_cols], on="_lk", how="left")
    merged = merged.drop(columns=["_lk"], errors="ignore")
    n_ok = int(merged[feat_cols[0]].notna().sum()) if feat_cols else 0
    logger.info("Buffer landscape attached for %d / %d rows", n_ok, len(merged))
    return merged


# ---------------------------------------------------------------------------
# District-level
# ---------------------------------------------------------------------------


def _district_polygon(pts_xy: np.ndarray, pad_m: float = 250.0) -> Any:
    """Capture-footprint proxy polygon for a district (convex hull + pad)."""
    from shapely.geometry import MultiPoint, Point

    if len(pts_xy) == 0:
        return None
    if len(pts_xy) == 1:
        return Point(pts_xy[0]).buffer(max(pad_m, 500.0))
    hull = MultiPoint([tuple(p) for p in pts_xy]).convex_hull
    return hull.buffer(pad_m)


def _enrich_district_landscape(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    lcfg = cfg.get("landscape", {})
    if not lcfg.get("district_features", True):
        return df
    if "district" not in df.columns or not {"x_m", "y_m"}.issubset(df.columns):
        logger.warning("District landscape skipped (need district + x_m/y_m)")
        return df

    cache_path = Path(lcfg.get("district_cache_path", "data/external/district_landscape.parquet"))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()

    layers = _load_layers(cfg)
    rows = []
    for district, sub in out.dropna(subset=["x_m", "y_m"]).groupby("district"):
        xy = sub[["x_m", "y_m"]].drop_duplicates().to_numpy(dtype=float)
        poly = _district_polygon(xy, pad_m=float(lcfg.get("district_pad_m", 250)))
        if poly is None or poly.is_empty:
            continue
        area_m2 = float(poly.area)
        f_area, f_n, f_edge, f_max = _polygon_area_in_buffer(layers.get("forest"), poly)
        a_area, a_n, _, _ = _polygon_area_in_buffer(layers.get("farm"), poly)
        u_area, u_n, _, _ = _polygon_area_in_buffer(layers.get("urban"), poly)
        w_len, w_area, w_n = _water_metrics_in_buffer(layers.get("water"), poly)

        elev = pd.to_numeric(sub.get("elevation_m"), errors="coerce")
        elev_mean = float(elev.mean()) if elev is not None and elev.notna().any() else np.nan

        # Building density proxy: urban patch count / km² (census pop density not available)
        area_km2 = area_m2 / 1e6
        building_proxy = (u_n / area_km2) if area_km2 > 0 else np.nan

        rows.append(
            {
                "district": district,
                "district_area_km2": area_km2,
                "district_n_rivers": float(w_n),
                "district_river_length_m": w_len,
                "district_forest_pct": 100.0 * f_area / (area_m2 + 1e-12),
                "district_farm_pct": 100.0 * a_area / (area_m2 + 1e-12),
                "district_urban_pct": 100.0 * u_area / (area_m2 + 1e-12),
                "district_water_pct": 100.0 * w_area / (area_m2 + 1e-12),
                "district_forest_n_patches": float(f_n),
                "district_forest_edge_density": (f_edge / (area_m2 / 10000.0)) if area_m2 > 0 else 0.0,
                "district_forest_lpi": 100.0 * f_max / (area_m2 + 1e-12),
                "district_elevation_mean_m": elev_mean,
                "district_building_density_proxy": building_proxy,
                "district_n_capture_sites": float(len(xy)),
            }
        )

    dist_df = pd.DataFrame(rows)
    if len(dist_df):
        tables = Path(cfg["paths"]["tables"])
        tables.mkdir(parents=True, exist_ok=True)
        dist_df.to_csv(tables / "district_landscape.csv", index=False)
        dist_df.to_parquet(cache_path, index=False)
        out = out.merge(dist_df, on="district", how="left")
        logger.info("District landscape features for %d districts", len(dist_df))
    return out


# ---------------------------------------------------------------------------
# Elevation (point)
# ---------------------------------------------------------------------------


def _enrich_elevation(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    lcfg = cfg.get("landscape", {})
    ecfg = lcfg.get("elevation", {})
    if not ecfg.get("enabled", True):
        return df
    if not {"lat", "lon"}.issubset(df.columns):
        return df

    cache_path = Path(ecfg.get("cache_path", "data/external/elevation_cache.parquet"))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    decimals = int(lcfg.get("lat_lon_decimals", 4))
    tmp = out.dropna(subset=["lat", "lon"]).copy()
    tmp["_ek"] = (
        pd.to_numeric(tmp["lat"], errors="coerce").round(decimals).astype(str)
        + "_"
        + pd.to_numeric(tmp["lon"], errors="coerce").round(decimals).astype(str)
    )
    unique = tmp.groupby("_ek", as_index=False).agg(
        lat=("lat", "first"), lon=("lon", "first")
    )

    cache = pd.read_parquet(cache_path) if cache_path.exists() else pd.DataFrame()
    known = set(cache["_ek"].astype(str)) if len(cache) and "_ek" in cache.columns else set()
    need = unique[~unique["_ek"].isin(known)]
    logger.info("Elevation: %d unique (%d new)", len(unique), len(need))

    if len(need):
        try:
            import requests
        except ImportError:
            logger.warning("requests missing; skip elevation")
            return out
        rows = []
        # Open-Meteo elevation API accepts batches
        lats = need["lat"].astype(float).tolist()
        lons = need["lon"].astype(float).tolist()
        keys = need["_ek"].tolist()
        batch = 50
        for i in range(0, len(lats), batch):
            slat = lats[i : i + batch]
            slon = lons[i : i + batch]
            skey = keys[i : i + batch]
            try:
                resp = requests.get(
                    "https://api.open-meteo.com/v1/elevation",
                    params={"latitude": ",".join(map(str, slat)), "longitude": ",".join(map(str, slon))},
                    timeout=int(ecfg.get("timeout_seconds", 30)),
                )
                resp.raise_for_status()
                elevs = resp.json().get("elevation", [None] * len(slat))
                for k, e in zip(skey, elevs):
                    rows.append({"_ek": k, "elevation_m": e})
            except Exception as exc:  # noqa: BLE001
                logger.warning("Elevation batch failed: %s", exc)
                for k in skey:
                    rows.append({"_ek": k, "elevation_m": np.nan})
        new_df = pd.DataFrame(rows)
        cache = pd.concat([cache, new_df], ignore_index=True) if len(cache) else new_df
        cache = cache.drop_duplicates("_ek", keep="last")
        cache.to_parquet(cache_path, index=False)

    if not len(cache) or "_ek" not in cache.columns:
        return out
    out["_ek"] = (
        pd.to_numeric(out["lat"], errors="coerce").round(decimals).astype(str)
        + "_"
        + pd.to_numeric(out["lon"], errors="coerce").round(decimals).astype(str)
    )
    merged = out.merge(cache[["_ek", "elevation_m"]], on="_ek", how="left")
    return merged.drop(columns=["_ek"], errors="ignore")


def extract_point_landscape(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    radii: list[int] | None = None,
) -> pd.DataFrame:
    """Independently compute distances + buffer composition at each (x_m, y_m).

    Used for RSF background points so covariates are not nearest-neighbor
    copies of presence locations.
    """
    from .enrichment import (
        enrich_distance_to_farmland,
        enrich_distance_to_forest,
        enrich_distance_to_water,
    )
    from .utils import haversine_m

    out = df.copy()
    if not {"x_m", "y_m"}.issubset(out.columns):
        return out

    if "lat" not in out.columns or out["lat"].isna().all():
        try:
            import geopandas as gpd

            gdf = gpd.GeoDataFrame(
                out,
                geometry=gpd.points_from_xy(out["x_m"], out["y_m"]),
                crs=cfg["crs"]["projected"],
            ).to_crs(cfg["crs"]["geographic"])
            out["lon"] = gdf.geometry.x.to_numpy()
            out["lat"] = gdf.geometry.y.to_numpy()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Cannot unproject background points: %s", exc)
            return out

    try:
        out = enrich_distance_to_water(out, cfg)
        out = enrich_distance_to_forest(out, cfg)
        out = enrich_distance_to_farmland(out, cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Background distance extract failed: %s", exc)

    cc = cfg.get("crs", {}).get("city_center") or {}
    if cc.get("lat") is not None:
        out["dist_city_center_m"] = [
            haversine_m(float(lat), float(lon), float(cc["lat"]), float(cc["lon"]))
            if pd.notna(lat) and pd.notna(lon)
            else np.nan
            for lat, lon in zip(out["lat"], out["lon"])
        ]

    rlist = [int(r) for r in (radii or [500])]
    try:
        layers = _load_layers(cfg)
        rows = []
        for _, r in out.iterrows():
            if pd.isna(r.get("x_m")) or pd.isna(r.get("y_m")):
                rows.append({})
                continue
            rows.append(_buffer_row_features(float(r["x_m"]), float(r["y_m"]), layers, rlist))
        buf = pd.DataFrame(rows, index=out.index)
        for c in buf.columns:
            out[c] = buf[c]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Background buffer extract failed: %s", exc)

    try:
        out = _enrich_elevation(out, cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Background elevation failed: %s", exc)
    return out
