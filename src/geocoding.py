"""Address geocoding with caching and projected coordinates.

Primary provider: Google Maps Geocoding API
Backup provider: OpenStreetMap Nominatim
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from .utils import haversine_m

logger = logging.getLogger("raccoon_ds.geocoding")


def _load_cache(path: Path) -> pd.DataFrame:
    if path.exists():
        cache = pd.read_parquet(path)
        for col in ("address_key", "lat", "lon", "precision", "query_used", "provider"):
            if col not in cache.columns:
                cache[col] = None
        return cache
    return pd.DataFrame(
        columns=["address_key", "lat", "lon", "precision", "query_used", "provider"]
    )


def _build_candidate_queries(address: str, district: str, cfg: dict[str, Any]) -> list[str]:
    """Build Nominatim/Google query strings. Every query includes locality_parts."""
    address = address.strip()
    district = district.strip()
    country = str(cfg.get("geocoding", {}).get("country_name", "Japan")).strip()
    locality_parts = [
        str(part).strip()
        for part in cfg.get("geocoding", {}).get("locality_parts", ["太田市", "群馬県"])
        if str(part).strip()
    ]
    # Avoid duplicating locality tokens already present in the address string.
    for part in locality_parts:
        if part and part in address:
            address = address.replace(part, "").replace("  ", " ").strip(" ,")

    queries: list[str] = []

    def add_query(parts: list[str]) -> None:
        query = ", ".join([p for p in parts if p]).strip(", ")
        if query and query not in queries:
            queries.append(query)

    # Always bias every candidate to Ota City / Gunma.
    context_parts = locality_parts + ([country] if country else [])
    district_needed = bool(district) and district not in address and district not in locality_parts

    add_query([address] + context_parts)
    if district_needed:
        add_query([address, district] + context_parts)
    return queries


def _address_key(address: str, district: str, cfg: dict[str, Any]) -> str:
    locality_parts = [
        str(part).strip()
        for part in cfg.get("geocoding", {}).get("locality_parts", ["太田市", "群馬県"])
        if str(part).strip()
    ]
    country = str(cfg.get("geocoding", {}).get("country_name", "Japan")).strip()
    parts = [address.strip()]
    if district and district.strip() and district.strip() not in address:
        parts.append(district.strip())
    parts.extend(locality_parts)
    if country:
        parts.append(country)
    return ", ".join([p for p in parts if p])


def _resolve_google_api_key(cfg: dict[str, Any]) -> str | None:
    gcfg = cfg.get("geocoding", {})
    explicit = gcfg.get("google_api_key") or gcfg.get("api_key")
    if explicit and str(explicit).strip() and not str(explicit).startswith("${"):
        return str(explicit).strip()
    env_name = str(gcfg.get("google_api_key_env", "GOOGLE_MAPS_API_KEY"))
    value = os.environ.get(env_name, "").strip()
    return value or None


def _make_rate_limiter(func: Callable[..., Any], cfg: dict[str, Any], delay_key: str) -> Callable[..., Any]:
    from geopy.extra.rate_limiter import RateLimiter

    gcfg = cfg["geocoding"]
    return RateLimiter(
        func,
        min_delay_seconds=float(gcfg.get(delay_key, gcfg.get("rate_limit_seconds", 0.2))),
        max_retries=int(gcfg.get("max_retries", 1)),
        error_wait_seconds=int(gcfg.get("error_wait_seconds", 5)),
        swallow_exceptions=True,
    )


def _build_geocoders(cfg: dict[str, Any]) -> list[tuple[str, Callable[..., Any], dict[str, Any]]]:
    """Return ordered (provider_name, callable, kwargs) list: Google first, OSM backup."""
    from geopy.geocoders import GoogleV3, Nominatim

    gcfg = cfg["geocoding"]
    timeout_seconds = int(gcfg.get("timeout_seconds", 10))
    providers: list[tuple[str, Callable[..., Any], dict[str, Any]]] = []

    primary = str(gcfg.get("provider", "google")).lower()
    backup = str(gcfg.get("backup_provider", "nominatim")).lower()
    order = [primary]
    if backup and backup not in order:
        order.append(backup)
    # Always keep google -> nominatim preference if misconfigured
    for name in ("google", "nominatim"):
        if name not in order:
            order.append(name)

    for name in order:
        if name in {"google", "googlemaps", "google_v3"}:
            api_key = _resolve_google_api_key(cfg)
            if not api_key:
                logger.warning(
                    "Google Maps API key missing (%s); skipping Google geocoder",
                    gcfg.get("google_api_key_env", "GOOGLE_MAPS_API_KEY"),
                )
                continue
            geolocator = GoogleV3(api_key=api_key, timeout=timeout_seconds)
            providers.append(
                (
                    "google",
                    _make_rate_limiter(geolocator.geocode, cfg, "google_rate_limit_seconds"),
                    {
                        "language": "ja",
                        "region": "jp",
                        "exactly_one": True,
                        "timeout": timeout_seconds,
                    },
                )
            )
        elif name in {"nominatim", "osm", "openstreetmap"}:
            geolocator = Nominatim(
                user_agent=gcfg.get("user_agent", "raccoon_ds_research/1.0"),
                timeout=timeout_seconds,
            )
            providers.append(
                (
                    "nominatim",
                    _make_rate_limiter(geolocator.geocode, cfg, "nominatim_rate_limit_seconds"),
                    {
                        "country_codes": gcfg.get("country_codes"),
                        "language": "ja",
                        "exactly_one": True,
                        "timeout": timeout_seconds,
                    },
                )
            )
        else:
            logger.warning("Unknown geocoding provider '%s'; skipping", name)

    return providers


def _geocode_query(
    query: str,
    providers: list[tuple[str, Callable[..., Any], dict[str, Any]]],
) -> tuple[Any | None, str, str]:
    """Try providers in order. Returns (location, provider, query)."""
    for provider_name, geocode_fn, kwargs in providers:
        loc = geocode_fn(query, **kwargs)
        if loc is not None:
            return loc, provider_name, query
    return None, "", query


def _location_precision(loc: Any, provider: str) -> str:
    raw = getattr(loc, "raw", None) or {}
    if provider == "google":
        return str(raw.get("geometry", {}).get("location_type", "ok"))
    if isinstance(raw, dict) and "importance" in raw:
        return str(raw["importance"])
    return "ok"


def _project_coords(out: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    if not {"lat", "lon"}.issubset(out.columns):
        out["x_m"] = None
        out["y_m"] = None
        return out
    try:
        import geopandas as gpd

        lon = pd.to_numeric(out["lon"], errors="coerce")
        lat = pd.to_numeric(out["lat"], errors="coerce")
        gdf = gpd.GeoDataFrame(
            out,
            geometry=gpd.points_from_xy(lon, lat),
            crs=cfg["crs"]["geographic"],
        )
        valid = gdf.geometry.notna()
        gdf_proj = gdf.loc[valid].to_crs(cfg["crs"]["projected"])
        out["x_m"] = None
        out["y_m"] = None
        out.loc[valid, "x_m"] = gdf_proj.geometry.x.values
        out.loc[valid, "y_m"] = gdf_proj.geometry.y.values
    except Exception as exc:  # noqa: BLE001
        logger.warning("Projection failed: %s", exc)
        out["x_m"] = pd.to_numeric(out["lon"], errors="coerce") * 111_000
        out["y_m"] = pd.to_numeric(out["lat"], errors="coerce") * 111_000
    return out


def geocode_addresses(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()

    if {"lat", "lon"}.issubset(out.columns) and not cfg.get("geocoding", {}).get(
        "enabled", True
    ):
        logger.info("Using existing lat/lon (geocoding disabled)")
        out = _project_coords(out, cfg)
        cc = cfg["crs"]["city_center"]
        out["dist_city_center_m"] = [
            haversine_m(lat, lon, cc["lat"], cc["lon"])
            if pd.notna(lat) and pd.notna(lon)
            else None
            for lat, lon in zip(out["lat"], out["lon"])
        ]
        return out

    if "address" not in out.columns:
        logger.warning("No address column; skipping geocoding")
        if {"lat", "lon"}.issubset(out.columns):
            return _project_coords(out, cfg)
        return out

    if not cfg.get("geocoding", {}).get("enabled", True):
        logger.info("Geocoding disabled in config")
        if {"lat", "lon"}.issubset(out.columns):
            return _project_coords(out, cfg)
        return out

    cache_path = Path(cfg["geocoding"]["cache_path"])
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = _load_cache(cache_path)

    try:
        providers = _build_geocoders(cfg)
    except ImportError:
        logger.warning("geopy not installed; skipping geocoding")
        return out

    if not providers:
        logger.error("No geocoding providers available; set GOOGLE_MAPS_API_KEY or enable Nominatim")
        return out

    logger.info(
        "Geocoder order: %s",
        " -> ".join(name for name, _, _ in providers),
    )

    district = out["district"] if "district" in out.columns else pd.Series([""] * len(out))
    out["address_key"] = [
        _address_key(str(a) if pd.notna(a) else "", str(d) if pd.notna(d) else "", cfg)
        for a, d in zip(out["address"], district)
    ]

    known = set(cache["address_key"].tolist()) if len(cache) else set()
    pair_df = (
        pd.DataFrame({"address": out["address"], "district": district, "address_key": out["address_key"]})
        .drop_duplicates(subset=["address_key"])
    )
    pending = pair_df[~pair_df["address_key"].isin(known) & pair_df["address_key"].astype(str).str.len().gt(0)]
    logger.info("Geocoding %d new addresses (%d cached)", len(pending), len(known))

    new_rows: list[dict[str, Any]] = []
    for row in pending.itertuples(index=False):
        address = str(row.address) if pd.notna(row.address) else ""
        district_name = str(row.district) if pd.notna(row.district) else ""
        key = str(row.address_key)
        loc = None
        provider_used = ""
        query_used = ""
        for query in _build_candidate_queries(address, district_name, cfg):
            loc, provider_used, query_used = _geocode_query(query, providers)
            if loc is not None:
                break
        if loc is None:
            new_rows.append(
                {
                    "address_key": key,
                    "lat": None,
                    "lon": None,
                    "precision": "fail",
                    "query_used": query_used,
                    "provider": "fail",
                }
            )
        else:
            new_rows.append(
                {
                    "address_key": key,
                    "lat": loc.latitude,
                    "lon": loc.longitude,
                    "precision": _location_precision(loc, provider_used),
                    "query_used": query_used,
                    "provider": provider_used,
                }
            )

    if new_rows:
        cache = pd.concat([cache, pd.DataFrame(new_rows)], ignore_index=True)
        cache.to_parquet(cache_path, index=False)

    # Prefer geocoded coords first; only fall back to existing dataset lat/lon.
    has_existing = {"lat", "lon"}.issubset(out.columns)
    merged = out.merge(cache, on="address_key", how="left", suffixes=("", "_geo"))
    if has_existing:
        if "lat_geo" in merged.columns:
            merged["lat"] = merged["lat_geo"].combine_first(merged["lat"])
            merged["lon"] = merged["lon_geo"].combine_first(merged["lon"])
            merged = merged.drop(columns=["lat_geo", "lon_geo"], errors="ignore")
        if "precision_geo" in merged.columns:
            merged["precision"] = merged["precision_geo"].combine_first(
                merged["precision"]
                if "precision" in merged.columns
                else pd.Series(index=merged.index, dtype="object")
            )
            merged = merged.drop(columns=["precision_geo"], errors="ignore")
        if "provider_geo" in merged.columns:
            merged["provider"] = merged["provider_geo"].combine_first(
                merged["provider"]
                if "provider" in merged.columns
                else pd.Series(index=merged.index, dtype="object")
            )
            merged = merged.drop(columns=["provider_geo"], errors="ignore")

    out = _project_coords(merged, cfg)
    cc = cfg["crs"]["city_center"]
    out["dist_city_center_m"] = [
        haversine_m(lat, lon, cc["lat"], cc["lon"])
        if pd.notna(lat) and pd.notna(lon)
        else None
        for lat, lon in zip(out.get("lat", []), out.get("lon", []))
    ]
    return out
