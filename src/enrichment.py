"""Weather, lunar, and external enrichment."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.enrichment")


def enrich_weather_open_meteo(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Fetch hourly weather near each capture (cached by lat/lon/date)."""
    if not cfg.get("weather", {}).get("enabled", True):
        logger.info("Weather enrichment disabled")
        return df

    if not {"lat", "lon", "capture_date"}.issubset(df.columns):
        logger.warning("Missing lat/lon/date; skipping weather")
        return df

    try:
        import requests
    except ImportError:
        logger.warning("requests not installed; skipping weather")
        return df

    cache_path = Path(cfg["weather"]["cache_path"])
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = pd.read_parquet(cache_path) if cache_path.exists() else pd.DataFrame()
    cache_keys = set(cache["cache_key"]) if len(cache) and "cache_key" in cache.columns else set()

    out = df.copy()
    timeout = int(cfg.get("weather", {}).get("timeout_seconds", 20))

    # Weather data depends on rounded lat/lon, day, and hour bucket. Build keys once
    # and fetch each unique key at most once instead of re-requesting per row.
    out["_weather_day"] = pd.to_datetime(out["capture_date"]).dt.strftime("%Y-%m-%d")
    out["_weather_hour"] = (
        out["capture_hour"].where(out["capture_hour"].notna(), 12).round().clip(0, 23).astype(int)
    )
    out["_weather_lat"] = pd.to_numeric(out["lat"], errors="coerce").round(3)
    out["_weather_lon"] = pd.to_numeric(out["lon"], errors="coerce").round(3)
    weather_key = (
        out["_weather_lat"].astype(str)
        + "_"
        + out["_weather_lon"].astype(str)
        + "_"
        + out["_weather_day"]
    )
    out["_weather_key"] = weather_key.where(
        out[["_weather_lat", "_weather_lon", "_weather_day"]].notna().all(axis=1)
    )

    unique_weather = (
        out.loc[out["_weather_key"].notna(), ["_weather_key", "_weather_lat", "_weather_lon", "_weather_day", "_weather_hour"]]
        .drop_duplicates("_weather_key")
        .reset_index(drop=True)
    )
    rows: list[dict[str, Any]] = []
    logger.info("Weather enrichment: %d unique keys (%d cached)", len(unique_weather), len(cache_keys))

    for _, r in unique_weather.iterrows():
        key = str(r["_weather_key"])
        if key in cache_keys:
            cached_row = cast(dict[str, Any], dict(cache.loc[cache["cache_key"] == key].iloc[0].to_dict()))
            rows.append(cached_row)
            continue

        url = "https://archive-api.open-meteo.com/v1/archive"
        params = {
            "latitude": float(r["_weather_lat"]),
            "longitude": float(r["_weather_lon"]),
            "start_date": str(r["_weather_day"]),
            "end_date": str(r["_weather_day"]),
            "hourly": ",".join(cfg["weather"]["variables"]),
            "timezone": cfg["project"]["timezone"],
        }
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            hourly = resp.json().get("hourly", {})
            hour = int(r["_weather_hour"])
            rec: dict[str, Any] = {"cache_key": key}
            for v in cfg["weather"]["variables"]:
                vals = hourly.get(v, [None] * 24)
                rec[v] = vals[hour] if hour < len(vals) else None
            rows.append(rec)
            cache_keys.add(key)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Weather fetch failed for %s: %s", key, exc)
            rows.append({"cache_key": key})

    weather_df = pd.DataFrame(rows)
    if "cache_key" in weather_df.columns:
        new_cache = pd.concat(
            [cache, weather_df.dropna(subset=["cache_key"])], ignore_index=True
        )
        new_cache = new_cache.drop_duplicates("cache_key", keep="last")
        new_cache.to_parquet(cache_path, index=False)

    if "cache_key" in weather_df.columns:
        out = out.merge(weather_df, left_on="_weather_key", right_on="cache_key", how="left")
        out = out.drop(columns=["cache_key"], errors="ignore")
    out = out.drop(
        columns=["_weather_day", "_weather_hour", "_weather_lat", "_weather_lon", "_weather_key"],
        errors="ignore",
    )
    return out


def enrich_astro(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Sunrise/sunset, day length, moon phase in the project local timezone."""
    from zoneinfo import ZoneInfo

    from .utils import wrap_hour_delta

    out = df.copy()
    try:
        import ephem
        from astral import LocationInfo
        from astral.sun import sun
    except ImportError:
        logger.warning("astral/ephem not installed; skipping astro enrichment")
        return out

    if not {"lat", "lon", "capture_date"}.issubset(out.columns):
        return out

    tz_name = str(cfg.get("project", {}).get("timezone", "Asia/Tokyo"))
    try:
        tz = ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001
        tz = ZoneInfo("Asia/Tokyo")

    n = len(out)
    sun_rise = np.full(n, np.nan)
    sun_set = np.full(n, np.nan)
    day_len = np.full(n, np.nan)
    moon_phase = np.full(n, np.nan)
    moon_illum = np.full(n, np.nan)

    for i, (_, r) in enumerate(out.iterrows()):
        if pd.isna(r.get("lat")) or pd.isna(r.get("lon")) or pd.isna(r.get("capture_date")):
            continue
        city = LocationInfo(latitude=float(r["lat"]), longitude=float(r["lon"]))
        try:
            s = sun(city.observer, date=pd.Timestamp(r["capture_date"]).date(), tzinfo=tz)
            sr, ss = s["sunrise"], s["sunset"]
            sun_rise[i] = sr.hour + sr.minute / 60.0
            sun_set[i] = ss.hour + ss.minute / 60.0
            day_len[i] = (ss - sr).total_seconds() / 3600.0
        except Exception:  # noqa: BLE001
            pass
        try:
            moon = ephem.Moon(pd.Timestamp(r["capture_date"]).to_pydatetime())
            phase = float(moon.phase) / 100.0
            moon_phase[i] = phase
            moon_illum[i] = phase
        except Exception:  # noqa: BLE001
            pass

    out["sunrise_hour"] = sun_rise
    out["sunset_hour"] = sun_set
    out["day_length_h"] = day_len
    out["moon_phase"] = moon_phase
    out["moon_illumination"] = moon_illum
    out["astro_timezone"] = tz_name

    if "capture_hour" in out.columns:
        cap = pd.to_numeric(out["capture_hour"], errors="coerce").to_numpy(dtype=float)
        out["hours_after_sunset"] = [
            wrap_hour_delta(a, b) for a, b in zip(cap, sun_set)
        ]
        out["hours_before_sunrise"] = [
            wrap_hour_delta(b, a) for a, b in zip(cap, sun_rise)
        ]
    return out


def _load_or_fetch_waterways(cfg: dict[str, Any]) -> Any:
    """Load cached Ota waterways or download once from OSM via osmnx."""
    import geopandas as gpd

    wcfg = cfg.get("waterways", {})
    cache_path = Path(wcfg.get("cache_path", "data/external/waterways_ota.gpkg"))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    projected = cfg["crs"]["projected"]

    if cache_path.exists():
        water = gpd.read_file(cache_path)
        if water.crs is None:
            water = water.set_crs(cfg["crs"]["geographic"])
        if str(water.crs) != projected:
            water = water.to_crs(projected)
        logger.info("Loaded waterways cache: %d features from %s", len(water), cache_path)
        return water

    try:
        import osmnx as ox
    except ImportError as exc:
        raise ImportError("osmnx is required for waterway enrichment") from exc

    place = str(wcfg.get("place", "太田市, 群馬県, Japan"))
    tags_list = list(wcfg.get("tags", ["river", "stream", "canal", "drain"]))
    logger.info("Downloading OSM waterways for %s (%s)", place, ", ".join(tags_list))
    water = ox.features_from_place(place, tags={"waterway": tags_list})
    if water.empty:
        raise RuntimeError(f"No OSM waterways found for {place}")

    # Keep line-like geometries for distance-to-network analysis.
    water = water[water.geometry.notna() & ~water.geometry.is_empty].copy()
    water = water[water.geom_type.isin(["LineString", "MultiLineString"])].copy()
    keep_cols = [c for c in ["waterway", "name", "geometry"] if c in water.columns]
    water = water[keep_cols].to_crs(projected)
    water.to_file(cache_path, driver="GPKG")
    logger.info("Cached %d waterway features -> %s", len(water), cache_path)
    return water


def enrich_distance_to_water(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Nearest OSM waterway distance (m) for each geocoded capture."""
    wcfg = cfg.get("waterways", {})
    if not wcfg.get("enabled", True):
        logger.info("Waterway enrichment disabled")
        return df

    out = df.copy()
    out["dist_water_m"] = np.nan
    out["nearest_waterway_type"] = pd.Series(pd.NA, index=out.index, dtype="string")
    out["nearest_waterway_name"] = pd.Series(pd.NA, index=out.index, dtype="string")

    if not {"lat", "lon"}.issubset(out.columns):
        logger.warning("Missing lat/lon; skipping waterway distance")
        return out

    try:
        import geopandas as gpd
    except ImportError:
        logger.warning("geopandas not installed; skipping waterway distance")
        return out

    try:
        water = _load_or_fetch_waterways(cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Waterway layer unavailable: %s", exc)
        return out

    if water is None or len(water) == 0:
        logger.warning("Empty waterway layer; skipping distance enrichment")
        return out

    valid = out["lat"].notna() & out["lon"].notna()
    if not valid.any():
        logger.warning("No geocoded captures for waterway distance")
        return out

    pts = gpd.GeoDataFrame(
        out.loc[valid].copy(),
        geometry=gpd.points_from_xy(
            pd.to_numeric(out.loc[valid, "lon"], errors="coerce"),
            pd.to_numeric(out.loc[valid, "lat"], errors="coerce"),
        ),
        crs=cfg["crs"]["geographic"],
    ).to_crs(cfg["crs"]["projected"])
    pts = pts[pts.geometry.notna()].copy()
    if pts.empty:
        return out

    water_cols = [c for c in ["waterway", "name", "geometry"] if c in water.columns]
    joined = pts.sjoin_nearest(
        water[water_cols],
        how="left",
        distance_col="dist_water_m",
    )
    # Ties can duplicate left rows; keep the nearest match per capture index.
    joined = joined.sort_values("dist_water_m").groupby(level=0).first()

    max_m = wcfg.get("max_distance_m", 10000)
    dist = pd.to_numeric(joined["dist_water_m"], errors="coerce")
    if max_m is not None:
        too_far = dist > float(max_m)
        dist = dist.mask(too_far)
        if "waterway" in joined.columns:
            joined.loc[too_far, "waterway"] = pd.NA
        if "name" in joined.columns:
            joined.loc[too_far, "name"] = pd.NA

    out.loc[joined.index, "dist_water_m"] = dist.to_numpy()
    if "waterway" in joined.columns:
        out.loc[joined.index, "nearest_waterway_type"] = (
            joined["waterway"].astype("string").to_numpy()
        )
    if "name" in joined.columns:
        out.loc[joined.index, "nearest_waterway_name"] = (
            joined["name"].astype("string").to_numpy()
        )

    n_ok = int(out["dist_water_m"].notna().sum())
    logger.info(
        "Waterway distance: %d / %d captures within %s m (median=%.1f m)",
        n_ok,
        int(valid.sum()),
        max_m,
        float(out["dist_water_m"].median()) if n_ok else float("nan"),
    )
    return out


def enrich_all(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = enrich_weather_open_meteo(df, cfg)
    out = enrich_astro(out, cfg)
    out = enrich_distance_to_water(out, cfg)
    out = enrich_distance_to_forest(out, cfg)
    out = enrich_distance_to_farmland(out, cfg)
    out = enrich_ndvi(out, cfg)
    # Additive multi-scale buffers + district aggregates (does not replace point distances)
    try:
        from .landscape_features import enrich_landscape_features

        out = enrich_landscape_features(out, cfg)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Landscape multi-scale enrichment failed: %s", exc)
    return out


def _load_or_fetch_osm_polygons(
    cfg: dict[str, Any],
    section: str,
    default_cache: str,
    default_tags: dict[str, list[str]],
) -> Any:
    """Load cached OSM polygon layer or download once via osmnx."""
    import geopandas as gpd

    scfg = cfg.get(section, {})
    cache_path = Path(scfg.get("cache_path", default_cache))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    projected = cfg["crs"]["projected"]

    if cache_path.exists():
        gdf = gpd.read_file(cache_path)
        if gdf.crs is None:
            gdf = gdf.set_crs(cfg["crs"]["geographic"])
        if str(gdf.crs) != projected:
            gdf = gdf.to_crs(projected)
        logger.info("Loaded %s cache: %d features from %s", section, len(gdf), cache_path)
        return gdf

    try:
        import osmnx as ox
    except ImportError as exc:
        raise ImportError(f"osmnx is required for {section} enrichment") from exc

    place = str(scfg.get("place", cfg.get("waterways", {}).get("place", "太田市, 群馬県, Japan")))
    tags = scfg.get("osm_tags", default_tags)
    logger.info("Downloading OSM %s for %s (%s)", section, place, tags)
    gdf = ox.features_from_place(place, tags=tags)
    if gdf.empty:
        raise RuntimeError(f"No OSM {section} features found for {place}")

    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
    gdf = gdf[gdf.geom_type.isin(["Polygon", "MultiPolygon"])].copy()
    keep = [c for c in ["landuse", "natural", "name", "geometry"] if c in gdf.columns]
    gdf = gdf[keep].to_crs(projected)
    gdf.to_file(cache_path, driver="GPKG")
    logger.info("Cached %d %s features -> %s", len(gdf), section, cache_path)
    return gdf


def _enrich_nearest_polygon_distance(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    section: str,
    distance_col: str,
    type_col: str,
    default_cache: str,
    default_tags: dict[str, list[str]],
) -> pd.DataFrame:
    """Generic nearest-distance enrichment for OSM polygon layers."""
    scfg = cfg.get(section, {})
    if not scfg.get("enabled", False):
        logger.info("%s enrichment disabled", section.capitalize())
        return df

    out = df.copy()
    out[distance_col] = np.nan
    out[type_col] = pd.Series(pd.NA, index=out.index, dtype="string")

    if not {"lat", "lon"}.issubset(out.columns):
        logger.warning("Missing lat/lon; skipping %s distance", section)
        return out

    try:
        import geopandas as gpd
    except ImportError:
        logger.warning("geopandas not installed; skipping %s distance", section)
        return out

    try:
        layer = _load_or_fetch_osm_polygons(cfg, section, default_cache, default_tags)
    except Exception as exc:  # noqa: BLE001
        logger.warning("%s layer unavailable: %s", section.capitalize(), exc)
        return out

    if layer is None or len(layer) == 0:
        logger.warning("Empty %s layer; skipping", section)
        return out

    valid = out["lat"].notna() & out["lon"].notna()
    if not valid.any():
        return out

    pts = gpd.GeoDataFrame(
        out.loc[valid].copy(),
        geometry=gpd.points_from_xy(
            pd.to_numeric(out.loc[valid, "lon"], errors="coerce"),
            pd.to_numeric(out.loc[valid, "lat"], errors="coerce"),
        ),
        crs=cfg["crs"]["geographic"],
    ).to_crs(cfg["crs"]["projected"])
    pts = pts[pts.geometry.notna()].copy()
    if pts.empty:
        return out

    type_source = "landuse" if "landuse" in layer.columns else (
        "natural" if "natural" in layer.columns else None
    )
    layer_cols = ["geometry"] + ([type_source] if type_source else [])
    joined = pts.sjoin_nearest(layer[layer_cols], how="left", distance_col=distance_col)
    joined = joined.sort_values(distance_col).groupby(level=0).first()

    max_m = scfg.get("max_distance_m", 10000)
    dist = pd.to_numeric(joined[distance_col], errors="coerce")
    if max_m is not None:
        too_far = dist > float(max_m)
        dist = dist.mask(too_far)
        if type_source and type_source in joined.columns:
            joined.loc[too_far, type_source] = pd.NA

    out.loc[joined.index, distance_col] = dist.to_numpy()
    if type_source and type_source in joined.columns:
        out.loc[joined.index, type_col] = joined[type_source].astype("string").to_numpy()

    n_ok = int(out[distance_col].notna().sum())
    logger.info(
        "%s distance: %d / %d captures (median=%.1f m)",
        section.capitalize(),
        n_ok,
        int(valid.sum()),
        float(out[distance_col].median()) if n_ok else float("nan"),
    )
    return out


def enrich_distance_to_forest(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    return _enrich_nearest_polygon_distance(
        df,
        cfg,
        section="forest",
        distance_col="dist_forest_m",
        type_col="nearest_forest_type",
        default_cache="data/external/forests_ota.gpkg",
        default_tags={"landuse": ["forest"], "natural": ["wood"]},
    )


def enrich_distance_to_farmland(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    return _enrich_nearest_polygon_distance(
        df,
        cfg,
        section="farmland",
        distance_col="dist_farm_m",
        type_col="nearest_farm_type",
        default_cache="data/external/farmland_ota.gpkg",
        default_tags={"landuse": ["farmland", "orchard", "meadow"]},
    )


def _find_sentinel2_item(lat: float, lon: float, day: str, cfg: dict[str, Any]) -> Any | None:
    """Pick best Sentinel-2 L2A item near (lat, lon, day)."""
    import planetary_computer
    import pystac_client

    ncfg = cfg.get("ndvi", {})
    window_days = int(ncfg.get("window_days", 16))
    cloud_max = float(ncfg.get("cloud_cover_max", 40))
    collection = str(ncfg.get("collection", "sentinel-2-l2a"))
    day_ts = pd.Timestamp(day)
    start = (day_ts - pd.Timedelta(days=window_days)).strftime("%Y-%m-%d")
    end = (day_ts + pd.Timedelta(days=window_days)).strftime("%Y-%m-%d")

    catalog = pystac_client.Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )
    search = catalog.search(
        collections=[collection],
        intersects={"type": "Point", "coordinates": [lon, lat]},
        datetime=f"{start}/{end}",
        query={"eo:cloud_cover": {"lt": cloud_max}},
        max_items=5,
    )
    items = list(search.items())
    if not items:
        return None

    def _item_key(it: Any) -> tuple[float, float]:
        cloud = float(it.properties.get("eo:cloud_cover", 99))
        dt = pd.Timestamp(it.properties.get("datetime", day_ts))
        if dt.tzinfo is not None:
            dt = dt.tz_convert(None)
        return (cloud, abs((dt - day_ts).total_seconds()))

    items.sort(key=_item_key)
    return items[0]


def _read_ndvi_window(
    item: Any, lat: float, lon: float, radius_m: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Read NIR/red and per-pixel distance-to-center (m) for a square window of radius_m."""
    import planetary_computer
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import from_bounds

    red_asset = item.assets.get("B04")
    nir_asset = item.assets.get("B08")
    if red_asset is None or nir_asset is None:
        return None
    red_href = planetary_computer.sign(red_asset.href)
    nir_href = planetary_computer.sign(nir_asset.href)

    with rasterio.open(red_href) as red_ds, rasterio.open(nir_href) as nir_ds:
        to_raster = Transformer.from_crs("EPSG:4326", red_ds.crs, always_xy=True)
        x, y = to_raster.transform(lon, lat)
        pad = max(float(radius_m), 30.0)
        window = from_bounds(x - pad, y - pad, x + pad, y + pad, transform=red_ds.transform)
        red = red_ds.read(1, window=window, boundless=True, fill_value=0).astype(float)
        nir = nir_ds.read(1, window=window, boundless=True, fill_value=0).astype(float)
        if red.size == 0 or nir.size == 0:
            return None
        if np.nanmax(red) > 1.5:
            red = red / 10000.0
            nir = nir / 10000.0

        transform = red_ds.window_transform(window)
        rows, cols = np.meshgrid(
            np.arange(red.shape[0]), np.arange(red.shape[1]), indexing="ij"
        )
        xs = transform.c + (cols + 0.5) * transform.a + (rows + 0.5) * transform.b
        ys = transform.f + (cols + 0.5) * transform.d + (rows + 0.5) * transform.e
        dist = np.sqrt((xs - x) ** 2 + (ys - y) ** 2)
        return red, nir, dist


def _ndvi_stats_from_arrays(
    red: np.ndarray, nir: np.ndarray, valid: np.ndarray
) -> dict[str, float | None]:
    if valid is None or not np.any(valid):
        return {"mean": None, "median": None, "std": None, "n_pix": 0}
    ndvi = (nir[valid] - red[valid]) / (nir[valid] + red[valid] + 1e-6)
    return {
        "mean": float(np.nanmean(ndvi)),
        "median": float(np.nanmedian(ndvi)),
        "std": float(np.nanstd(ndvi)) if ndvi.size > 1 else 0.0,
        "n_pix": int(ndvi.size),
    }


def _sample_sentinel2_ndvi(lat: float, lon: float, day: str, cfg: dict[str, Any]) -> float | None:
    """Legacy point NDVI (~30 m window median) for backward compatibility."""
    item = _find_sentinel2_item(lat, lon, day, cfg)
    if item is None:
        return None
    arrays = _read_ndvi_window(item, lat, lon, radius_m=30.0)
    if arrays is None:
        return None
    red, nir, dist = arrays
    valid = (red > 0) & (nir > 0) & (dist <= 30.0)
    return _ndvi_stats_from_arrays(red, nir, valid)["median"]


def _sample_sentinel2_ndvi_buffers(
    lat: float, lon: float, day: str, cfg: dict[str, Any], radii: list[int]
) -> dict[str, float | None]:
    """Mean/median/std NDVI inside circular buffers (meters) around the point.

    One STAC scene read covers the largest radius; smaller radii reuse the same arrays.
    Mitigates geocode-centroid collapse vs single-pixel NDVI.
    """
    out: dict[str, float | None] = {}
    if not radii:
        return out

    def _empty() -> dict[str, float | None]:
        empty: dict[str, float | None] = {}
        for r in radii:
            empty[f"ndvi_buf_{r}m_mean"] = None
            empty[f"ndvi_buf_{r}m_median"] = None
            empty[f"ndvi_buf_{r}m_std"] = None
            empty[f"ndvi_buf_{r}m_n_pix"] = None
        return empty

    item = _find_sentinel2_item(lat, lon, day, cfg)
    if item is None:
        return _empty()

    max_r = max(int(r) for r in radii)
    arrays = _read_ndvi_window(item, lat, lon, radius_m=float(max_r))
    if arrays is None:
        return _empty()

    red, nir, dist = arrays
    for r in radii:
        valid = (red > 0) & (nir > 0) & (dist <= float(r))
        stats = _ndvi_stats_from_arrays(red, nir, valid)
        out[f"ndvi_buf_{r}m_mean"] = stats["mean"]
        out[f"ndvi_buf_{r}m_median"] = stats["median"]
        out[f"ndvi_buf_{r}m_std"] = stats["std"]
        out[f"ndvi_buf_{r}m_n_pix"] = float(stats["n_pix"] or 0)
    return out


def enrich_ndvi(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Attach Sentinel-2 NDVI (cached). Toggle via ndvi.enabled in config."""
    ncfg = cfg.get("ndvi", {})
    if not ncfg.get("enabled", False):
        logger.info("NDVI enrichment disabled")
        return df
    provider = str(ncfg.get("provider", "planetary_computer")).lower()
    if provider in {"none", "off", "disabled", ""}:
        logger.info("NDVI provider disabled (%s)", provider)
        return df

    out = df.copy()
    if "ndvi" not in out.columns:
        out["ndvi"] = np.nan

    if not {"lat", "lon", "capture_date"}.issubset(out.columns):
        logger.warning("Missing lat/lon/date; skipping NDVI")
        return out

    if provider != "planetary_computer":
        logger.warning("Unknown NDVI provider '%s'; skipping", provider)
        return out

    try:
        import planetary_computer  # noqa: F401
        import pystac_client  # noqa: F401
        import rasterio  # noqa: F401
    except ImportError:
        logger.warning(
            "NDVI deps missing (pip install pystac-client planetary-computer rasterio); skipping"
        )
        return out

    cache_path = Path(ncfg.get("cache_path", "data/external/ndvi_cache.parquet"))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = pd.read_parquet(cache_path) if cache_path.exists() else pd.DataFrame(
        columns=["cache_key", "ndvi", "lat", "lon", "day"]
    )
    known = set(cache["cache_key"].tolist()) if len(cache) else set()

    decimals = int(ncfg.get("lat_lon_decimals", 3))
    tmp = out.dropna(subset=["lat", "lon", "capture_date"]).copy()
    tmp["_lat"] = pd.to_numeric(tmp["lat"], errors="coerce").round(decimals)
    tmp["_lon"] = pd.to_numeric(tmp["lon"], errors="coerce").round(decimals)
    tmp["_day"] = pd.to_datetime(tmp["capture_date"]).dt.strftime("%Y-%m-%d")
    tmp["_key"] = (
        tmp["_lat"].astype(str) + "_" + tmp["_lon"].astype(str) + "_" + tmp["_day"]
    )
    unique = (
        tmp.loc[tmp["_key"].notna(), ["_key", "_lat", "_lon", "_day"]]
        .drop_duplicates("_key")
        .reset_index(drop=True)
    )
    logger.info("NDVI enrichment: %d unique keys (%d cached)", len(unique), len(known))

    pending = unique[~unique["_key"].isin(known)].reset_index(drop=True)
    # Re-try keys cached as null / NaN so a prior bug does not stick forever.
    if len(cache) and "ndvi" in cache.columns:
        failed_keys = set(cache.loc[cache["ndvi"].isna(), "cache_key"].astype(str))
        retry = unique[unique["_key"].isin(failed_keys)].reset_index(drop=True)
        if len(retry):
            pending = pd.concat([pending, retry], ignore_index=True).drop_duplicates("_key")
            cache = cache[~cache["cache_key"].isin(failed_keys)].copy()
            known = set(cache["cache_key"].tolist()) if len(cache) else set()
            logger.info("NDVI will retry %d previously failed keys", len(retry))
    max_new = int(ncfg.get("max_new_samples", 60))
    if max_new > 0 and len(pending) > max_new:
        logger.info(
            "NDVI limiting new samples to %d / %d this run (raise ndvi.max_new_samples to fetch more)",
            max_new,
            len(pending),
        )
        pending = pending.head(max_new)

    new_rows: list[dict[str, Any]] = []
    for _, r in pending.iterrows():
        key = str(r["_key"])
        try:
            val = _sample_sentinel2_ndvi(
                float(r["_lat"]), float(r["_lon"]), str(r["_day"]), cfg
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("NDVI sample failed for %s: %s", key, exc)
            val = None
        new_rows.append(
            {
                "cache_key": key,
                "ndvi": val,
                "lat": float(r["_lat"]),
                "lon": float(r["_lon"]),
                "day": str(r["_day"]),
            }
        )
        known.add(key)

    if new_rows:
        cache = pd.concat([cache, pd.DataFrame(new_rows)], ignore_index=True)
        cache.to_parquet(cache_path, index=False)

    # Merge onto captures
    key_series = (
        pd.to_numeric(out["lat"], errors="coerce").round(decimals).astype(str)
        + "_"
        + pd.to_numeric(out["lon"], errors="coerce").round(decimals).astype(str)
        + "_"
        + pd.to_datetime(out["capture_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    )
    out["_ndvi_key"] = key_series
    merged = out.merge(
        cache.rename(columns={"cache_key": "_ndvi_key", "ndvi": "ndvi_cached"})[
            ["_ndvi_key", "ndvi_cached"]
        ],
        on="_ndvi_key",
        how="left",
    )
    merged["ndvi"] = merged["ndvi_cached"].combine_first(merged.get("ndvi"))
    merged = merged.drop(columns=["_ndvi_key", "ndvi_cached"], errors="ignore")
    n_ok = int(merged["ndvi"].notna().sum())
    logger.info(
        "NDVI attached for %d / %d rows (median=%.3f)",
        n_ok,
        len(merged),
        float(merged["ndvi"].median()) if n_ok else float("nan"),
    )

    # Buffer-polygon NDVI (mean/median over circular neighborhoods)
    merged = _enrich_ndvi_buffers(merged, cfg)
    return merged


def _enrich_ndvi_buffers(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Attach Sentinel-2 NDVI mean/median/std inside circular buffers around each capture.

    Addresses geocode centroid collapse: a 250–500 m disk summarizes vegetation
    around the snapped coordinate instead of one ~10 m pixel.
    """
    ncfg = cfg.get("ndvi", {})
    radii = [int(r) for r in ncfg.get("buffer_radii_m", [])]
    if not radii:
        return df
    if not {"lat", "lon", "capture_date"}.issubset(df.columns):
        return df

    out = df.copy()
    cache_path = Path(ncfg.get("buffer_cache_path", "data/external/ndvi_buffer_cache.parquet"))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = pd.read_parquet(cache_path) if cache_path.exists() else pd.DataFrame()
    known = set(cache["cache_key"].astype(str)) if len(cache) and "cache_key" in cache.columns else set()

    # Need all mean columns present in cache to count as complete
    need_cols = [f"ndvi_buf_{r}m_mean" for r in radii]
    if len(cache) and all(c in cache.columns for c in need_cols):
        incomplete = cache[need_cols].isna().all(axis=1)
        # keep known only for rows that have at least one mean
        known = set(cache.loc[~incomplete, "cache_key"].astype(str))

    decimals = int(ncfg.get("lat_lon_decimals", 3))
    tmp = out.dropna(subset=["lat", "lon", "capture_date"]).copy()
    tmp["_lat"] = pd.to_numeric(tmp["lat"], errors="coerce").round(decimals)
    tmp["_lon"] = pd.to_numeric(tmp["lon"], errors="coerce").round(decimals)
    tmp["_day"] = pd.to_datetime(tmp["capture_date"]).dt.strftime("%Y-%m-%d")
    tmp["_key"] = (
        tmp["_lat"].astype(str) + "_" + tmp["_lon"].astype(str) + "_" + tmp["_day"]
    )
    unique = (
        tmp.loc[tmp["_key"].notna(), ["_key", "_lat", "_lon", "_day"]]
        .drop_duplicates("_key")
        .reset_index(drop=True)
    )
    pending = unique[~unique["_key"].isin(known)].reset_index(drop=True)
    max_new = int(ncfg.get("max_new_buffer_samples", ncfg.get("max_new_samples", 60)))
    logger.info(
        "NDVI buffers radii=%s: %d unique (%d cached, %d pending)",
        radii,
        len(unique),
        len(unique) - len(pending),
        len(pending),
    )
    if max_new > 0 and len(pending) > max_new:
        logger.info("NDVI buffers limited to %d / %d new samples this run", max_new, len(pending))
        pending = pending.head(max_new)

    new_rows: list[dict[str, Any]] = []
    for _, r in pending.iterrows():
        key = str(r["_key"])
        try:
            feats = _sample_sentinel2_ndvi_buffers(
                float(r["_lat"]), float(r["_lon"]), str(r["_day"]), cfg, radii
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("NDVI buffer sample failed for %s: %s", key, exc)
            feats = {f"ndvi_buf_{rr}m_mean": None for rr in radii}
        row = {
            "cache_key": key,
            "lat": float(r["_lat"]),
            "lon": float(r["_lon"]),
            "day": str(r["_day"]),
            **feats,
        }
        new_rows.append(row)

    if new_rows:
        cache = pd.concat([cache, pd.DataFrame(new_rows)], ignore_index=True)
        cache = cache.drop_duplicates("cache_key", keep="last")
        cache.to_parquet(cache_path, index=False)

    if not len(cache) or "cache_key" not in cache.columns:
        return out

    feat_cols = [c for c in cache.columns if c.startswith("ndvi_buf_")]
    key_series = (
        pd.to_numeric(out["lat"], errors="coerce").round(decimals).astype(str)
        + "_"
        + pd.to_numeric(out["lon"], errors="coerce").round(decimals).astype(str)
        + "_"
        + pd.to_datetime(out["capture_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    )
    out["_ndvi_key"] = key_series
    merged = out.merge(
        cache.rename(columns={"cache_key": "_ndvi_key"})[["_ndvi_key"] + feat_cols],
        on="_ndvi_key",
        how="left",
    )
    merged = merged.drop(columns=["_ndvi_key"], errors="ignore")
    # Prefer buffer mean as primary vegetation context when present
    if "ndvi_buf_500m_mean" in merged.columns:
        n_buf = int(merged["ndvi_buf_500m_mean"].notna().sum())
        logger.info("NDVI 500 m buffer mean attached for %d / %d rows", n_buf, len(merged))
    return merged
