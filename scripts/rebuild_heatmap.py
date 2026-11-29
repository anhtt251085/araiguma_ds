"""Rebuild capture heatmap HTML from GIS layers + forecast grid."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.utils import load_config
from src.visualization import make_folium_map


def geojson_df(path: Path) -> pd.DataFrame:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for feat in data.get("features", []):
        props = dict(feat.get("properties") or {})
        lon, lat = feat["geometry"]["coordinates"][:2]
        props["lon"] = lon
        props["lat"] = lat
        rows.append(props)
    return pd.DataFrame(rows)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "config.yaml")
    cap = geojson_df(root / "outputs" / "gis" / "captures.geojson")
    traps = geojson_df(root / "outputs" / "gis" / "optimal_traps.geojson")
    hf = pd.read_csv(root / "outputs" / "predictions" / "hotspot_forecast_grid.csv")
    path = make_folium_map(cap, cfg, traps=traps, hotspot_forecast=hf)
    print(path)


if __name__ == "__main__":
    main()
