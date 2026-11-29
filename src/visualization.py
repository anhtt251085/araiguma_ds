"""Publication-quality figures and interactive maps."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

logger = logging.getLogger("raccoon_ds.viz")

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "font.size": 11,
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "figure.facecolor": "white",
        # Prefer common Windows Japanese fonts so district labels render correctly.
        "font.family": "sans-serif",
        "font.sans-serif": [
            "Yu Gothic",
            "Meiryo",
            "MS Gothic",
            "Noto Sans CJK JP",
            "IPAexGothic",
            "DejaVu Sans",
        ],
        "axes.unicode_minus": False,
    }
)


def _save(fig: Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_monthly_captures(df: pd.DataFrame, cfg: dict[str, Any]) -> Path | None:
    if "capture_date" not in df.columns:
        return None
    ts = df.set_index("capture_date").resample("MS").size()
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(ts.index.to_numpy(), np.asarray(ts, dtype=float), marker="o", lw=1.5, color="#1f4e79")
    ax.set_xlabel("Month")
    ax.set_ylabel("Captures")
    ax.set_title("Monthly raccoon captures")
    ax.grid(True, alpha=0.3)
    path = Path(cfg["paths"]["figures"]) / "monthly_captures.png"
    _save(fig, path)
    return path


def plot_district_comparison(
    df: pd.DataFrame, cfg: dict[str, Any], top_n: int = 15
) -> Path | None:
    if "district" not in df.columns:
        return None
    counts = df["district"].value_counts().head(top_n).sort_values()
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(
        counts.index.astype(str).tolist(),
        np.asarray(counts, dtype=float),
        color="#2e7d4f",
    )
    ax.set_xlabel("Captures")
    ax.set_title(f"Top {top_n} districts by capture count")
    path = Path(cfg["paths"]["figures"]) / "district_comparison.png"
    _save(fig, path)
    return path


def plot_weight_length_by_sex(df: pd.DataFrame, cfg: dict[str, Any]) -> Path | None:
    if not {"sex", "weight_kg", "body_length_cm"}.issubset(df.columns):
        return None
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    sns.boxplot(data=df, x="sex", y="weight_kg", ax=axes[0], color="#8fbc8f")
    axes[0].set_title("Weight by sex")
    sns.scatterplot(
        data=df, x="body_length_cm", y="weight_kg", hue="sex", ax=axes[1], alpha=0.7
    )
    axes[1].set_title("Length–weight allometry")
    path = Path(cfg["paths"]["figures"]) / "biometrics_sex.png"
    _save(fig, path)
    return path


def plot_correlation_matrix(df: pd.DataFrame, cfg: dict[str, Any]) -> Path | None:
    cols = [
        c
        for c in [
            "body_length_cm",
            "weight_kg",
            "bci_residual",
            "capture_hour",
            "month",
            "temperature_2m",
            "precipitation",
            "moon_illumination",
            "habitat_suitability",
        ]
        if c in df.columns
    ]
    if len(cols) < 2:
        return None
    corr = df[cols].corr(method="spearman")
    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", center=0, ax=ax)
    ax.set_title("Spearman correlation matrix")
    path = Path(cfg["paths"]["figures"]) / "correlation_matrix.png"
    _save(fig, path)
    return path


def plot_forecast(forecast: pd.DataFrame, cfg: dict[str, Any]) -> Path | None:
    if forecast is None or len(forecast) == 0 or "ds" not in forecast.columns:
        return None
    fig, ax = plt.subplots(figsize=(10, 4.2))
    if "y" in forecast.columns:
        obs = forecast.dropna(subset=["y"])
        if len(obs):
            ax.plot(obs["ds"], obs["y"], "o-", color="#1F4E79", label="observed")
    if "yhat_prophet" in forecast.columns:
        ax.plot(
            forecast["ds"],
            forecast["yhat_prophet"],
            "s--",
            color="#B85C38",
            label="Prophet (log1p)",
        )
    if "yhat_naive" in forecast.columns:
        ax.plot(
            forecast["ds"],
            forecast["yhat_naive"],
            "^-.",
            color="#2E7D74",
            label="seasonal naive",
        )
    if "yhat" in forecast.columns:
        pref = "preferred"
        if "preferred_model" in forecast.columns and forecast["preferred_model"].notna().any():
            pref = str(forecast["preferred_model"].dropna().iloc[-1])
        ax.plot(forecast["ds"], forecast["yhat"], color="#333333", linewidth=1.6, alpha=0.75, label=f"DSS ({pref})")
    ax.set_title("Monthly capture counts (non-negative)")
    ax.set_ylabel("captures")
    ax.legend()
    ax.grid(True, alpha=0.3)
    path = Path(cfg["paths"]["figures"]) / "monthly_forecast.png"
    _save(fig, path)
    return path


def _traps_to_wgs84(traps: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Ensure trap table has lat/lon (convert from projected x_m/y_m if needed)."""
    out = traps.copy()
    if {"lat", "lon"}.issubset(out.columns) and out[["lat", "lon"]].notna().any().any():
        return out
    if not {"x_m", "y_m"}.issubset(out.columns):
        return out
    try:
        import geopandas as gpd

        gdf = gpd.GeoDataFrame(
            out,
            geometry=gpd.points_from_xy(out["x_m"], out["y_m"]),
            crs=cfg["crs"]["projected"],
        ).to_crs(cfg["crs"]["geographic"])
        out["lon"] = gdf.geometry.x
        out["lat"] = gdf.geometry.y
    except Exception as exc:  # noqa: BLE001
        logger.warning("Trap CRS conversion failed: %s", exc)
    return out


def _add_waterway_layers(m: Any, cfg: dict[str, Any], folium: Any) -> None:
    """Overlay OSM waterways (river/stream/canal/drain) from local GeoPackage cache."""
    cache_path = Path(cfg.get("waterways", {}).get("cache_path", "data/external/waterways_ota.gpkg"))
    if not cache_path.exists():
        logger.info("No waterway cache at %s; skip water overlay", cache_path)
        return
    try:
        import geopandas as gpd
    except ImportError:
        return

    water = gpd.read_file(cache_path)
    if water.crs is None:
        water = water.set_crs(cfg["crs"]["geographic"])
    water = water.to_crs(cfg["crs"]["geographic"])
    water = water[water.geometry.notna() & ~water.geometry.is_empty]
    if water.empty:
        return

    style = {
        "river": {"color": "#0077b6", "weight": 3.0, "opacity": 0.85},
        "stream": {"color": "#48cae4", "weight": 2.0, "opacity": 0.75},
        "canal": {"color": "#023e8a", "weight": 2.5, "opacity": 0.8},
        "drain": {"color": "#90a4ae", "weight": 1.2, "opacity": 0.55},
    }
    # Cap features for browser performance
    max_features = int(cfg.get("waterways", {}).get("map_max_features", 2500))
    if len(water) > max_features:
        water = water.copy()
        if "waterway" in water.columns:
            water["_prio"] = (
                water["waterway"]
                .map({"river": 0, "canal": 1, "stream": 2, "drain": 3})
                .fillna(9)
            )
        else:
            water["_prio"] = 9
        water = water.sort_values("_prio").head(max_features)

    groups: dict[str, Any] = {}
    for wtype, sty in style.items():
        groups[wtype] = folium.FeatureGroup(name=f"Waterway: {wtype}", show=(wtype in {"river", "stream", "canal"}))

    other = folium.FeatureGroup(name="Waterway: other", show=False)
    for _, row in water.iterrows():
        wtype = str(row.get("waterway", "other") or "other")
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        sty = style.get(wtype, {"color": "#546e7a", "weight": 1.5, "opacity": 0.5})
        name = row.get("name")
        popup = f"{wtype}" + (f": {name}" if pd.notna(name) and str(name).strip() else "")
        target = groups.get(wtype, other)
        # Handle multi-geometries
        geoms = list(geom.geoms) if geom.geom_type.startswith("Multi") else [geom]
        for g in geoms:
            if g.geom_type != "LineString":
                continue
            coords = [(lat, lon) for lon, lat in g.coords]
            folium.PolyLine(coords, popup=popup, tooltip=popup, **sty).add_to(target)

    for fg in groups.values():
        fg.add_to(m)
    other.add_to(m)


def _add_forest_layer(m: Any, cfg: dict[str, Any], folium: Any) -> None:
    """Overlay OSM forest polygons when forest.enabled and cache exists."""
    if not cfg.get("forest", {}).get("enabled", False):
        return
    cache_path = Path(cfg.get("forest", {}).get("cache_path", "data/external/forests_ota.gpkg"))
    if not cache_path.exists():
        return
    try:
        import geopandas as gpd
    except ImportError:
        return

    forests = gpd.read_file(cache_path)
    if forests.crs is None:
        forests = forests.set_crs(cfg["crs"]["geographic"])
    forests = forests.to_crs(cfg["crs"]["geographic"])
    forests = forests[forests.geometry.notna() & ~forests.geometry.is_empty]
    if forests.empty:
        return

    max_features = int(cfg.get("forest", {}).get("map_max_features", 1500))
    if len(forests) > max_features:
        forests = forests.head(max_features)

    fg = folium.FeatureGroup(name="Forest / woodland (OSM)", show=False)
    style = {"fillColor": "#2d6a4f", "color": "#1b4332", "weight": 1, "fillOpacity": 0.25}
    for _, row in forests.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        name = row.get("name") or row.get("landuse") or row.get("natural") or "forest"
        geoms = list(geom.geoms) if geom.geom_type.startswith("Multi") else [geom]
        for g in geoms:
            if g.geom_type != "Polygon":
                continue
            coords = [(lat, lon) for lon, lat in g.exterior.coords]
            folium.Polygon(coords, popup=str(name), tooltip=str(name), **style).add_to(fg)
    fg.add_to(m)


def _add_farmland_layer(m: Any, cfg: dict[str, Any], folium: Any) -> None:
    """Overlay OSM farmland polygons when farmland.enabled and cache exists."""
    if not cfg.get("farmland", {}).get("enabled", False):
        return
    cache_path = Path(cfg.get("farmland", {}).get("cache_path", "data/external/farmland_ota.gpkg"))
    if not cache_path.exists():
        return
    try:
        import geopandas as gpd
    except ImportError:
        return

    farms = gpd.read_file(cache_path)
    if farms.crs is None:
        farms = farms.set_crs(cfg["crs"]["geographic"])
    farms = farms.to_crs(cfg["crs"]["geographic"])
    farms = farms[farms.geometry.notna() & ~farms.geometry.is_empty]
    if farms.empty:
        return

    max_features = int(cfg.get("farmland", {}).get("map_max_features", 2000))
    if len(farms) > max_features:
        farms = farms.head(max_features)

    fg = folium.FeatureGroup(name="Farmland / orchard / meadow (OSM)", show=False)
    style = {"fillColor": "#dda15e", "color": "#bc6c25", "weight": 0.8, "fillOpacity": 0.2}
    for _, row in farms.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        name = row.get("name") or row.get("landuse") or "farmland"
        geoms = list(geom.geoms) if geom.geom_type.startswith("Multi") else [geom]
        for g in geoms:
            if g.geom_type != "Polygon":
                continue
            coords = [(lat, lon) for lon, lat in g.exterior.coords]
            folium.Polygon(coords, popup=str(name), tooltip=str(name), **style).add_to(fg)
    fg.add_to(m)


def _add_weighted_proximity_heatmap(
    m: Any,
    sub: pd.DataFrame,
    *,
    dist_col: str,
    max_m: float,
    name: str,
    folium: Any,
    HeatMap: Any,
    gradient: dict[float, str],
    show: bool = False,
    scale_m: float = 100.0,
) -> None:
    if dist_col not in sub.columns or sub[dist_col].notna().sum() == 0:
        return
    near = sub[pd.to_numeric(sub[dist_col], errors="coerce") <= max_m].dropna(subset=["lat", "lon"])
    if near.empty:
        return
    dist = pd.to_numeric(near[dist_col], errors="coerce").clip(lower=1)
    weights = (1.0 / (1.0 + dist / scale_m)).tolist()
    pts = near[["lat", "lon"]].to_numpy().tolist()
    fg = folium.FeatureGroup(name=name, show=show)
    HeatMap(
        [[p[0], p[1], w] for p, w in zip(pts, weights)],
        radius=16,
        blur=18,
        max_zoom=16,
        gradient=gradient,
    ).add_to(fg)
    fg.add_to(m)


def _projected_square_latlon(
    x_m: float, y_m: float, cell_m: float, cfg: dict[str, Any]
) -> list[tuple[float, float]]:
    """1 km (or cell_m) square around a projected centroid → (lat, lon) ring."""
    half = float(cell_m) / 2.0
    try:
        import geopandas as gpd
        from shapely.geometry import box

        gdf = gpd.GeoDataFrame(
            geometry=[box(x_m - half, y_m - half, x_m + half, y_m + half)],
            crs=cfg["crs"]["projected"],
        ).to_crs(cfg["crs"]["geographic"])
        geom = gdf.geometry.iloc[0]
        return [(float(lat), float(lon)) for lon, lat in geom.exterior.coords]
    except Exception:
        return []


def _elevated_forecast_cells(hf: pd.DataFrame) -> pd.DataFrame:
    """Drop the flat background lattice; keep only cells that stand out."""
    pred = pd.to_numeric(hf["pred_next"], errors="coerce")
    data = hf.assign(_pred=pred).dropna(subset=["lat", "lon", "_pred"])
    if data.empty:
        return data
    if "is_elevated" in data.columns:
        flag = data["is_elevated"].astype(str).str.lower().isin(["1", "true", "yes"]) | (
            pd.to_numeric(data["is_elevated"], errors="coerce").fillna(0) > 0
        )
        picked = data.loc[flag]
        if len(picked):
            return picked.sort_values("_pred", ascending=False)
    med = float(data["_pred"].median())
    q97 = float(data["_pred"].quantile(0.97))
    thresh = max(2.0 * med if med > 0 else 0.2, q97)
    n_now = pd.to_numeric(data["n"], errors="coerce").fillna(0.0) if "n" in data.columns else 0.0
    picked = data[(data["_pred"] >= thresh) | (n_now >= 2.0)]
    if picked.empty:
        picked = data.nlargest(min(8, len(data)), "_pred")
    return picked.sort_values("_pred", ascending=False)


def _add_forecast_hotspot_layers(
    m: Any,
    hotspot_forecast: pd.DataFrame,
    cfg: dict[str, Any],
    folium: Any,
    HeatMap: Any,
) -> None:
    """Render ST forecast as a surface, not as a matrix of equal-spaced pins.

    The model lives on a regular 1 km lattice. Plotting the top-80 cell *centroids*
    therefore looks like a chessboard. Instead: (1) a weighted heatmap of intensity,
    (2) 1 km squares only for cells that rise above the background floor.
    """
    hf = hotspot_forecast.dropna(subset=["lat", "lon"]).copy()
    if hf.empty or "pred_next" not in hf.columns:
        return
    pred = pd.to_numeric(hf["pred_next"], errors="coerce")
    hf = hf.assign(_pred=pred).dropna(subset=["_pred"])
    if hf.empty:
        return

    vmax = float(hf["_pred"].max() or 1.0)
    heat_pts = [
        [float(lat), float(lon), max(float(val), 0.0) / vmax]
        for lat, lon, val in zip(hf["lat"], hf["lon"], hf["_pred"])
        if float(val) > 0
    ]
    fg_heat = folium.FeatureGroup(name="Forecast intensity (next month)", show=True)
    if heat_pts:
        HeatMap(
            heat_pts,
            radius=28,
            blur=32,
            max_zoom=14,
            min_opacity=0.25,
            gradient={0.2: "#fff3b0", 0.45: "#f77f00", 0.7: "#d62828", 1.0: "#6a040f"},
        ).add_to(fg_heat)
    fg_heat.add_to(m)

    elevated = _elevated_forecast_cells(hf)
    if elevated.empty:
        return
    cell_m = float(cfg.get("st_hotspot", {}).get("cell_size_m", 1000))
    if "cell_size_m" in elevated.columns and pd.notna(elevated["cell_size_m"].iloc[0]):
        cell_m = float(elevated["cell_size_m"].iloc[0])
    fg_cells = folium.FeatureGroup(
        name=f"Forecast cells ({int(cell_m)} m grid, elevated only)",
        show=True,
    )
    for _, r in elevated.iterrows():
        val = float(r["_pred"])
        t = min(1.0, val / (vmax + 1e-9))
        fill = "#9b2226" if t > 0.6 else "#ee9b00" if t > 0.3 else "#e9c46a"
        popup = f"pred_next={val:.2f}"
        if "n" in r.index and pd.notna(r.get("n")):
            popup += f"<br>last month n={float(r['n']):.0f}"
        ring: list[tuple[float, float]] = []
        if {"x_m", "y_m"}.issubset(elevated.columns) and pd.notna(r.get("x_m")):
            ring = _projected_square_latlon(float(r["x_m"]), float(r["y_m"]), cell_m, cfg)
        if ring:
            folium.Polygon(
                ring,
                color="#9b2226",
                weight=2,
                fill=True,
                fill_color=fill,
                fill_opacity=0.35,
                popup=popup,
            ).add_to(fg_cells)
        else:
            folium.CircleMarker(
                [float(r["lat"]), float(r["lon"])],
                radius=8 + 10 * t,
                color="#9b2226",
                fill=True,
                fill_color=fill,
                fill_opacity=0.7,
                popup=popup,
            ).add_to(fg_cells)
    fg_cells.add_to(m)


def make_folium_map(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    traps: pd.DataFrame | None = None,
    hotspot_forecast: pd.DataFrame | None = None,
) -> Path | None:
    if not {"lat", "lon"}.issubset(df.columns):
        return None
    try:
        import folium
        from folium.plugins import HeatMap, MarkerCluster
    except ImportError:
        logger.warning("folium not installed; skipping map")
        return None

    sub = df.dropna(subset=["lat", "lon"]).copy()
    if len(sub) == 0:
        return None

    center = [float(sub["lat"].mean()), float(sub["lon"].mean())]
    m = folium.Map(location=center, zoom_start=12, tiles=None)
    folium.TileLayer("CartoDB positron", name="Basemap (light)").add_to(m)
    folium.TileLayer("OpenStreetMap", name="Basemap (OSM)").add_to(m)

    # --- Heatmaps: captures + ecological weights ---
    heat_all = folium.FeatureGroup(name="Heatmap: captures", show=True)
    HeatMap(
        sub[["lat", "lon"]].to_numpy().tolist(),
        radius=14,
        blur=20,
        max_zoom=16,
    ).add_to(heat_all)
    heat_all.add_to(m)

    _add_weighted_proximity_heatmap(
        m,
        sub,
        dist_col="dist_water_m",
        max_m=200,
        name="Heatmap: near-water weighted (≤200m)",
        folium=folium,
        HeatMap=HeatMap,
        gradient={0.2: "#caf0f8", 0.5: "#00b4d8", 0.8: "#0077b6", 1.0: "#03045e"},
        show=True,
        scale_m=100.0,
    )
    _add_weighted_proximity_heatmap(
        m,
        sub,
        dist_col="dist_forest_m",
        max_m=500,
        name="Heatmap: near-forest weighted (≤500m)",
        folium=folium,
        HeatMap=HeatMap,
        gradient={0.2: "#d8f3dc", 0.5: "#74c69d", 0.8: "#40916c", 1.0: "#1b4332"},
        show=False,
        scale_m=200.0,
    )
    _add_weighted_proximity_heatmap(
        m,
        sub,
        dist_col="dist_farm_m",
        max_m=200,
        name="Heatmap: near-farm weighted (≤200m)",
        folium=folium,
        HeatMap=HeatMap,
        gradient={0.2: "#faedcd", 0.5: "#dda15e", 0.8: "#bc6c25", 1.0: "#6c584c"},
        show=False,
        scale_m=80.0,
    )

    if "ndvi" in sub.columns and sub["ndvi"].notna().any():
        nd = sub.dropna(subset=["ndvi", "lat", "lon"])
        # Shift NDVI to non-negative weights for HeatMap
        vals = pd.to_numeric(nd["ndvi"], errors="coerce").clip(lower=-0.2, upper=1.0)
        w = ((vals + 0.2) / 1.2).tolist()
        heat_n = folium.FeatureGroup(name="Heatmap: NDVI-weighted", show=False)
        HeatMap(
            [[float(r.lat), float(r.lon), ww] for r, ww in zip(nd.itertuples(), w)],
            radius=14,
            blur=18,
            max_zoom=16,
            gradient={0.2: "#fefae0", 0.5: "#80b918", 0.8: "#55a630", 1.0: "#245501"},
        ).add_to(heat_n)
        heat_n.add_to(m)

    if "habitat_suitability" in sub.columns and sub["habitat_suitability"].notna().any():
        hs = sub.dropna(subset=["habitat_suitability"])
        heat_h = folium.FeatureGroup(name="Heatmap: habitat suitability", show=True)
        HeatMap(
            [
                [float(r.lat), float(r.lon), float(r.habitat_suitability)]
                for r in hs.itertuples()
            ],
            radius=14,
            blur=18,
            max_zoom=16,
            gradient={0.3: "#d8f3dc", 0.6: "#52b788", 0.9: "#1b4332"},
        ).add_to(heat_h)
        heat_h.add_to(m)

    # --- Waterways / forest / farmland ---
    _add_waterway_layers(m, cfg, folium)
    _add_forest_layer(m, cfg, folium)
    _add_farmland_layer(m, cfg, folium)

    # --- Capture points by water proximity ---
    cluster = MarkerCluster(name="Captures (clustered)").add_to(m)
    sample = sub.sample(min(len(sub), 600), random_state=42)
    for _, r in sample.iterrows():
        dw = pd.to_numeric(r.get("dist_water_m"), errors="coerce")
        if pd.notna(dw) and dw <= 100:
            color = "#0077b6"
        elif pd.notna(dw) and dw <= 200:
            color = "#00b4d8"
        elif pd.notna(dw):
            color = "#1f4e79"
        else:
            color = "#6c757d"
        parts = [
            f"<b>{r.get('district', '')}</b>",
            f"{r.get('capture_date', '')}",
            f"sex={r.get('sex', '')} wt={r.get('weight_kg', '')}",
        ]
        if pd.notna(dw):
            parts.append(f"dist_water={dw:.0f} m ({r.get('nearest_waterway_type', '')})")
        df_ = pd.to_numeric(r.get("dist_forest_m"), errors="coerce")
        if pd.notna(df_):
            parts.append(f"dist_forest={df_:.0f} m")
        dfa = pd.to_numeric(r.get("dist_farm_m"), errors="coerce")
        if pd.notna(dfa):
            parts.append(f"dist_farm={dfa:.0f} m")
        ndvi = pd.to_numeric(r.get("ndvi"), errors="coerce")
        if pd.notna(ndvi):
            parts.append(f"NDVI={ndvi:.2f}")
        hs = pd.to_numeric(r.get("habitat_suitability"), errors="coerce")
        if pd.notna(hs):
            parts.append(f"habitat={hs:.2f}")
        folium.CircleMarker(
            [float(r["lat"]), float(r["lon"])],
            radius=4,
            color=color,
            fill=True,
            fill_opacity=0.75,
            popup="<br>".join(parts),
        ).add_to(cluster)

    # Near-water highlight layer (not clustered)
    if "dist_water_m" in sub.columns:
        near200 = sub[pd.to_numeric(sub["dist_water_m"], errors="coerce") <= 200]
        fg_near = folium.FeatureGroup(name="Captures ≤200 m of water", show=False)
        for _, r in near200.iterrows():
            folium.CircleMarker(
                [float(r["lat"]), float(r["lon"])],
                radius=5,
                color="#03045e",
                fill=True,
                fill_color="#90e0ef",
                fill_opacity=0.9,
                popup=f"dist_water={float(r['dist_water_m']):.0f} m<br>{r.get('address', '')}",
            ).add_to(fg_near)
        fg_near.add_to(m)

    # Hotspot / high Gi* if available
    if "hotspot" in sub.columns and pd.to_numeric(sub["hotspot"], errors="coerce").fillna(0).sum() > 0:
        fg_hot = folium.FeatureGroup(name="Hotspot captures (Gi*)", show=True)
        hot = sub[pd.to_numeric(sub["hotspot"], errors="coerce").fillna(0).astype(int) == 1]
        for _, r in hot.iterrows():
            folium.CircleMarker(
                [float(r["lat"]), float(r["lon"])],
                radius=7,
                color="#d00000",
                fill=True,
                fill_opacity=0.85,
                popup="Hotspot",
            ).add_to(fg_hot)
        fg_hot.add_to(m)

    # Top districts as labeled centroids
    if "district" in sub.columns:
        fg_dist = folium.FeatureGroup(name="Top district centroids", show=True)
        top = (
            sub.assign(district=sub["district"].fillna("(unknown)").astype(str))
            .groupby("district")
            .agg(n=("lat", "size"), lat=("lat", "mean"), lon=("lon", "mean"))
            .sort_values("n", ascending=False)
            .head(8)
            .reset_index()
        )
        for _, r in top.iterrows():
            if str(r["district"]).startswith("("):
                continue
            folium.Marker(
                [float(r["lat"]), float(r["lon"])],
                icon=folium.DivIcon(
                    html=(
                        f'<div style="font-size:11px;font-weight:700;color:#3d348b;'
                        f'text-shadow:0 0 4px #fff">{r["district"]} ({int(r["n"])})</div>'
                    )
                ),
            ).add_to(fg_dist)
        fg_dist.add_to(m)

    # Recommended traps
    if traps is not None and len(traps):
        traps_wgs = _traps_to_wgs84(traps, cfg)
        if {"lat", "lon"}.issubset(traps_wgs.columns):
            fg_trap = folium.FeatureGroup(name="Recommended traps", show=True)
            for _, t in traps_wgs.dropna(subset=["lat", "lon"]).iterrows():
                tid = t.get("trap_id", "")
                route = t.get("route_order", "")
                try:
                    tid = int(float(tid))
                except (TypeError, ValueError):
                    pass
                try:
                    route = int(float(route))
                except (TypeError, ValueError):
                    pass
                folium.Marker(
                    [float(t["lat"]), float(t["lon"])],
                    icon=folium.Icon(color="red", icon="info-sign"),
                    popup=f"Trap {tid}<br>route={route}",
                    tooltip=f"Trap {tid} (route {route})",
                ).add_to(fg_trap)
            fg_trap.add_to(m)

    # Next-month ST forecast: heatmap + 1 km squares for elevated cells only.
    # Do not pin the top-80 lattice centroids — that looks like a regular matrix.
    if hotspot_forecast is not None and len(hotspot_forecast):
        _add_forecast_hotspot_layers(m, hotspot_forecast, cfg, folium, HeatMap)

    # Legend
    legend_html = """
    <div style="position:fixed;bottom:24px;left:24px;z-index:9999;background:white;
         padding:10px 12px;border:1px solid #ccc;border-radius:6px;font-size:12px;
         box-shadow:0 1px 4px rgba(0,0,0,.2);max-width:280px">
      <b>Capture heatmap + ecological layers</b><br>
      Heatmaps: captures · near-water · near-forest · near-farm · NDVI · habitat · forecast intensity<br>
      <span style="color:#ee9b00">■</span> elevated 1 km forecast cell
      <span style="color:#d00000">▲</span> recommended trap<br>
      <span style="color:#0077b6">━</span> river
      <span style="color:#48cae4">━</span> stream
      <span style="color:#023e8a">━</span> canal
      <span style="color:#90a4ae">━</span> drain<br>
      <span style="color:#2d6a4f">■</span> forest
      <span style="color:#bc6c25">■</span> farmland<br>
      <span style="color:#0077b6">●</span> ≤100 m water
      <span style="color:#00b4d8">●</span> ≤200 m<br>
      <span style="color:#d00000">▲</span> recommended trap
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))
    folium.LayerControl(collapsed=False).add_to(m)

    path = Path(cfg["paths"]["maps"]) / "capture_heatmap.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(path))
    logger.info("Enhanced heatmap saved: %s", path)
    return path
