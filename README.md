# Raccoon Capture Data Science & AI Pipeline

End-to-end reproducible research framework for Japanese raccoon (*Procyon lotor*) capture records from **Ota City, Gunma (太田市)**, fiscal years **2022–2025**.

This README documents **how data are obtained**, **how every major quantity is calculated**, and **how recommended traps are chosen**. The pipeline is journal- and DSS-ready across **15 research targets** (habitat RSF, ST hotspot forecast, intensity-risk proxy, publication pack, Decision Support dashboard).

---

## Quick start

```bash
cd e:\Workspace\Research\racoon_ds
pip install -r requirements.txt

# Optional: Google Geocoding API (primary). Nominatim is backup.
# Copy .env.example → .env and set GOOGLE_MAPS_API_KEY

python -m src.pipeline --config config.yaml
# Faster re-run (skip geocode/weather/OSM/NDVI): use cached enriched parquet
python -m src.pipeline --config config.yaml --from-enriched
python -m src.insights --config config.yaml
# Optional: Ollama human-friendly decisions (requires ollama serve + pulled model)
python -m src.llm_insights --config config.yaml
streamlit run src/dashboard.py
```

Dashboard pages: **Decision Support**, **Overview**, **Insights Brief** (quantitative + Ollama narrative), **Heatmap**, **Temporal Trends**, **Behavior**, **Spatial Distribution**, **Spatial & Temporal Drivers**, **Forecast & Traps**, **Statistics**, **Explorer**.

### Ollama LLM narration
Local LLM rewrites pipeline evidence into:
- Human-friendly summary  
- Recommended decisions (trap timing / priority areas / weather windows)  
- Analysis comments + caveats  

Config (`config.yaml` → `llm`): `enabled`, `model` (default `gemma3:12b-it-qat`), `language` (`en`/`ja`/`bilingual`). The model is **grounded on your stats JSON** — it should not invent counts. General raccoon ecology may appear only as labeled context.

Offline smoke test: `config.smoke.yaml` (network enrichments off).

---

## Feature toggles (`config.yaml`)

| Key | Default | Effect |
|-----|---------|--------|
| `io.source.mode` | `ota_excel` | Load Ota Excel sheets vs `data/raw` glob |
| `geocoding.enabled` | `true` | Address → lat/lon |
| `geocoding.provider` | `google` | Primary geocoder |
| `geocoding.backup_provider` | `nominatim` | OSM fallback |
| `weather.enabled` | `true` | Open-Meteo weather |
| `waterways.enabled` | `true` | OSM water distance |
| `forest.enabled` | `true` | OSM forest distance |
| `farmland.enabled` | `true` / `false` | OSM farmland distance |
| `urban.enabled` | `true` | OSM urban polygons for buffers |
| `landscape.enabled` | `true` | Multi-scale buffers + district aggregates |
| `ndvi.enabled` | `true` | Sentinel-2 NDVI |
| `ndvi.provider` | `planetary_computer` | or `none` |
| `ndvi.max_new_samples` | `60` | New STAC samples per run |
| `habitat_model.enabled` | `true` | Presence–background RSF (`habitat_rsf_prob`) |
| `st_hotspot.enabled` | `true` | Monthly grid next-month hotspot forecast |
| `intensity_risk.enabled` | `true` | High-intensity day proxy (not trap success) |
| `publication.enabled` | `true` | Manuscript methods pack + GIS exports |
| `optimization.score_weights` | kde/st/rsf | Blend weights for trap siting |

---

## Research target → module matrix

| # | Target | Module(s) | Key artifact |
|---|--------|-----------|--------------|
| 1 | Spatio-temporal hotspot prediction | `st_hotspot`, `spatial_stats` | `outputs/predictions/hotspot_forecast_grid.csv` |
| 2 | Population trend analysis | `insights`, `statistical_analysis` | `outputs/tables/pop_structure_*.csv` |
| 3 | Habitat preference modeling | `habitat_model` | `outputs/tables/habitat_rsf_metrics.csv` |
| 4 | Capture success (proxy) | `modeling.evaluate_intensity_risk` | `outputs/tables/intensity_risk_metrics.csv` |
| 5 | Ecological / seasonal behavior | `insights`, `behavior_glm_daily` | `outputs/tables/behavior_glm_daily.csv` |
| 6 | Health / body condition | BCI + Moran | `outputs/tables/morans_i_bci.json` |
| 7 | Explainable AI | `explainability` | `outputs/tables/explainability_*.json` |
| 8 | Time-series forecasting | Prophet + backtest | `outputs/tables/forecast_backtest.csv` |
| 9 | Trap placement optimization | `optimization` | `outputs/predictions/optimal_traps.csv` |
| 10 | GIS decision support | Folium + GeoJSON/GPKG | `outputs/gis/` |
| 11 | Anomaly detection | `modeling` anomaly suite | `outputs/tables/anomaly_report.csv` |
| 12 | Statistical ecology / structure | `statistical_analysis` | `outputs/tables/hypothesis_tests.csv` |
| 13 | Interactive visualization | Streamlit DSS | `src/dashboard.py` |
| 14 | Invasive-species decisions | DSS page + LLM | Decision Support + `insights_llm.md` |
| 15 | Publication-ready analyses | `publication` | `outputs/reports/manuscript_methods.md` |

**Hard constraint:** source Excel has successful captures only — intensity-risk is labeled as a proxy, not trap-night success.

Auto-generated methods pack + coverage checklist: `outputs/reports/manuscript_methods.md`, `outputs/tables/target_coverage_matrix.csv`.

---

## End-to-end data flow

```text
Ota Excel (アライグマ)
    → clean / standardize
    → geocode (Google → Nominatim)
    → weather (Open-Meteo) + astro
    → OSM water / forest / farm distances
    → Sentinel-2 NDVI
    → feature engineering (+ habitat_suitability + habitat_rsf_prob)
    → spatial stats (DBSCAN, KDE, Moran, Gi*) + ST hotspot forecast
    → ML + intensity-risk proxy + Prophet forecast/backtest
    → trap optimization (KDE+ST+RSF blend) + route + scenarios
    → GIS exports, publication pack, Folium map, research_report, insights_brief
    → Streamlit Decision Support
```

---

## 1. How capture data are obtained

### Source files
- Folder: `Data/260625 捕獲データ`
- Files: Excel workbooks whose names contain `太田市`, years **2022–2025**
- Sheet: name contains `アライグマ` (exact `アライグマ`, or e.g. `アライグマ (2)` in 2023)

### Loader mechanics (`src/preprocessing.py` → `load_ota_excel`)
1. Open each workbook; pick the raccoon sheet.
2. Detect header row by finding cells `捕獲日` and `捕獲場所` (or `檻設置住所`).
3. Map Japanese headers → English schema (`capture_date`, `address`, `sex`, …).
4. Blank columns after `捕獲日` are treated as weekday then `capture_time`.
5. Concatenate years; attach `source_file`, `source_sheet`, `source_year`.

### Year-to-year schema differences
| Year | District (`地区`) | Spatial unit |
|------|-------------------|--------------|
| 2022 | **Absent** | Address only |
| 2023–2024 | Present | District + address |
| 2025 | **Absent** | `メッシュ番号` + `４分割` → `mesh_id`, `mesh_quad`, `mesh_key` |

That is why district showed as `(unknown)` so often: ~100% missing in 2022 and 2025 by schema, not random data loss.

### District imputation (`impute_district_from_address`)
1. Extract leading town token from `address` (e.g. `龍舞町…` → `龍舞町`).
2. Learn town → mode(`district`) from 2023–2024 rows that already have `地区`.
3. Fill missing district via that lookup; unmatched towns fall back to the town name.
4. Flag `district_imputed=True`; keep `mesh_*` for 2025 mesh-level analysis.
5. Do not coerce missing district to the string `"nan"`.

### Cleaning
- Parse Gregorian / Reiwa dates; parse times → `capture_hour` / `capture_minutes`.
- Sex map: オス/メス/… → `male`/`female`; unknown → missing.
- Drop impossible length/weight outside config bounds.
- Deduplicate on date/time/address/sex/biometrics.
- Numeric missing: median within sex×district, then global median.
- Assign `record_id`.

---

## 2. Geocoding (Google Maps + OpenStreetMap)

### Goal
Convert `address` (+ optional `district`) to `lat`/`lon`, then project to meters.

### Query construction
Every candidate query **always** includes locality context:

```text
{address}[, {district}], 太田市, 群馬県, Japan
```

Bare address-only queries are **not** sent (avoids wrong-city matches).

### Provider order
1. **Google Maps Geocoding API** (`geopy.GoogleV3`) — primary  
   - Key from env `GOOGLE_MAPS_API_KEY` (or config).  
   - Precision stored as Google `location_type` (e.g. `ROOFTOP`).
2. **OSM Nominatim** — backup if Google missing/fails/no hit  
   - User-agent + rate limit / retries from config.  
   - Precision stored as OSM `importance` (not meter accuracy).

### Caching
- Path: `data/external/geocode_cache.parquet`
- Key: full address key including 太田市 / 群馬県
- Columns: `lat`, `lon`, `precision`, `query_used`, `provider`

### Projection & city distance
- Geographic CRS: **EPSG:4326**
- Projected CRS: **EPSG:6677** (Japan plane) → `x_m`, `y_m`
- `dist_city_center_m` = haversine distance to configured Ota city center  
  `(36.2911, 139.3754)`

---

## 3. Weather (Open-Meteo)

### Source
[Open-Meteo Archive API](https://open-meteo.com/) — free historical weather, no OSM.

### Mechanics (`enrich_weather_open_meteo`)
1. Round lat/lon to 3 decimals; take capture calendar day (+ hour bucket).
2. Build unique keys so each lat/lon/day is fetched **once**.
3. Cache: `data/external/weather_cache.parquet`
4. Merge variables onto captures: temperature, humidity, precipitation, snowfall, wind, pressure, cloud cover.

### Derived weather features (later in ecology)
- `temp_anomaly`, `rain_anomaly` vs month means  
- `dry_period` / `wet_period` from 7-day precipitation rolling sum  

---

## 4. Astronomy / moon (`enrich_astro`)
Uses `astral` / `ephem` when installed:
- sunrise/sunset hours, day length  
- moon phase / illumination  
- hours after sunset / before sunrise  

---

## 5. Landscape layers from OpenStreetMap (osmnx)

Downloaded once for place `"太田市, 群馬県, Japan"`, projected to EPSG:6677, cached as GeoPackage. Re-download by deleting the cache file.

### Waterways (`waterways.enabled`)
| Item | Detail |
|------|--------|
| OSM tags | `waterway` ∈ {river, stream, canal, drain} |
| Geometry kept | LineString / MultiLineString (channel centerlines) |
| Cache | `data/external/waterways_ota.gpkg` |
| Distance | `geopandas.sjoin_nearest` → `dist_water_m` (meters) |
| Metadata | `nearest_waterway_type`, `nearest_waterway_name` |
| Cap | distances > `max_distance_m` (default 10 km) → null |

**Not** bank distance — distance to mapped centerline.

### Forest (`forest.enabled`)
| Item | Detail |
|------|--------|
| OSM tags | `landuse=forest`, `natural=wood` |
| Geometry | Polygon / MultiPolygon |
| Cache | `data/external/forests_ota.gpkg` |
| Output | `dist_forest_m`, `nearest_forest_type` |

### Farmland (`farmland.enabled`)
| Item | Detail |
|------|--------|
| OSM tags | `landuse` ∈ {farmland, orchard, meadow} |
| Cache | `data/external/farmland_ota.gpkg` |
| Output | `dist_farm_m`, `nearest_farm_type` |

### Proximity kernel used in habitat score
For any distance \(d\) (meters):

\[
\text{proximity}(d) = \frac{1}{1 + d/500}
\]

At 0 m ≈ 1; at 500 m ≈ 0.5; far away → 0.

---

## 6. NDVI from satellites (not OSM)

### Source
**Sentinel-2 L2A** via **Microsoft Planetary Computer** STAC API (`pystac-client` + signed COG URLs + `rasterio`).

### Mechanics (`enrich_ndvi`)
1. Round lat/lon; key = `lat_lon_day`.
2. Search scenes within ±`window_days` (default 16), cloud cover < `cloud_cover_max`.
3. Prefer lowest cloud, then closest date.
4. Read bands **B04 (red)** and **B08 (NIR)** at the point (UTM-aware window).
5. Reflectance often scaled ×10000 → divide if needed.
6. \[
   \mathrm{NDVI} = \frac{\mathrm{NIR} - \mathrm{Red}}{\mathrm{NIR} + \mathrm{Red}}
   \]
7. **Point column `ndvi`:** median over ~30 m (legacy single-site sample at the geocode).
8. **Buffer columns (use these when geocodes are town/district centroids):** circular disks of `buffer_radii_m` (default 100 / 250 / 500 / 1000 m) → `ndvi_buf_{r}m_mean`, `_median`, `_std`, `_n_pix` (mean of all valid Sentinel-2 pixels in the disk).
9. Caches: `data/external/ndvi_cache.parquet`, `ndvi_buffer_cache.parquet`.
10. `max_new_samples` / `max_new_buffer_samples` limit new STAC pulls per run (cache grows across runs).

| NDVI        | Interpretation                       |
| ----------- | ------------------------------------ |
| -1.0 to 0.0 | Water, snow, clouds                  |
| 0.0 to 0.2  | Bare soil, rocks, urban areas        |
| 0.2 to 0.5  | Grassland, shrubs, sparse vegetation |
| 0.5 to 0.7  | Dense vegetation                     |
| 0.7 to 1.0  | Very healthy forest or crops         |


Toggle: `ndvi.enabled` / `ndvi.provider: none`.

---

## 7. Feature engineering calculations

### Temporal
- Calendar parts: year, month, season, weekday, weekend, Japan holidays  
- Time-of-day bins: morning / afternoon / evening / night  
- Rolling capture counts over 7 / 30 / 90 days  
- Days since previous / until next capture  

### Biological / body condition
- `bci_w_over_l = weight / length`  
- `bci_w_over_l2 = weight / length² × 1000`  
- **BCI residual:** within sex, OLS of \(\log W\) on \(\log L\); residual = observed − predicted  
- Age class from length thresholds (juvenile / subadult / adult)  

### Historical district (leakage-safe past-only rolls)
District cumulative and rolling means/std of past captures.

### Habitat suitability (heuristic, not a trained model)

\[
\begin{aligned}
s &= 0.5 \\
&\quad + 0.20 \cdot \mathrm{clip}(\mathrm{NDVI},0,1) \\
&\quad + 0.15 \cdot \mathrm{proximity}(d_{\mathrm{forest}}) \\
&\quad + 0.10 \cdot \mathrm{proximity}(d_{\mathrm{water}}) \\
&\quad + 0.05 \cdot \mathrm{proximity}(d_{\mathrm{farm}}) \\
&\quad + 0.05 \cdot \mathbf{1}[\text{breeding season months }\{2,3,4,5\}] \\
\mathrm{habitat\_suitability} &= \mathrm{clip}(s, 0, 1)
\end{aligned}
\]

Missing layers simply omit their term (score stays nearer 0.5).

### Multi-scale buffers & district landscape (`src/landscape_features.py`)

**Additive** to point distances — does not replace them. Useful when geocodes collapse to town/district centroids: buffers still summarize composition around that coordinate, and `district_*` columns characterize the district footprint.

| Family | Examples | Notes |
|--------|----------|-------|
| Point (existing) | `dist_water_m`, `ndvi`, `elevation_m` | Per capture lat/lon (+ date for NDVI/weather) |
| Buffer composition | `buf_{100,250,500,1000}m_{forest,farm,urban,water}_pct` | % of buffer area |
| Buffer configuration | `*_n_patches`, `*_edge_density`, `*_lpi`, `*_connectivity`, `*_shannon` | Fragmentation / diversity proxies |
| District aggregates | `district_area_km2`, `district_n_rivers`, `district_river_length_m`, `district_{forest,farm,urban}_pct`, `district_elevation_mean_m`, `district_building_density_proxy` | Hull of capture sites + pad (not official admin polygons) |
| Temporal / biometry (existing) | year, month, season, weather, moon, historical rolls, sex, weight, length | Still vary within a district even if spatial fields repeat |

Caches: `data/external/landscape_buffer_cache.parquet`, `elevation_cache.parquet`, `district_landscape.parquet`.  
Table: `outputs/tables/district_landscape.csv`.

True census **population density** is not in the source Excel; `district_building_density_proxy` uses OSM urban patch count / km² as a stand-in.

### Habitat RSF / presence–background (`src/habitat_model.py`)

Fitted complement to the heuristic score (toggle `habitat_model.enabled`):

1. Presence = geocoded captures with landscape covariates (`dist_water_m`, `dist_forest_m`, `dist_farm_m`, `ndvi`, `dist_city_center_m`, `habitat_suitability`).
2. Sample ~`n_background` uniform background points in the EPSG:6677 bbox; transfer covariates from nearest presence point.
3. Fit **logistic GLM** + **RandomForest**; report holdout ROC-AUC, coefficients / importances.
4. Attach `habitat_rsf_prob` on captures from the best-AUC model.

Outputs: `outputs/tables/habitat_rsf_metrics.csv`, `habitat_rsf_coefs.csv`, `outputs/figures/habitat_rsf_importance.png`, GIS layer `outputs/gis/habitat_suitability.geojson`.

---

## 8. Spatial statistics (detailed)

All use projected coordinates `x_m`, `y_m` (**EPSG:6677** meters). Geographic lat/lon are **not** used for clustering/KDE distances.

### 8.1 `cluster_captures` — DBSCAN + HDBSCAN

Code: `src/spatial_stats.py` → `cluster_captures`.

**Inputs:** rows with valid `x_m`, `y_m`.

**DBSCAN** (`sklearn.cluster.DBSCAN`)
| Parameter | Config key | Default | Meaning |
|-----------|------------|---------|---------|
| `eps` | `spatial.dbscan_eps_m` | **800 m** | Neighborhood radius: two points are neighbors if Euclidean distance ≤ 800 m |
| `min_samples` | `spatial.dbscan_min_samples` | **5** | A core point must have ≥ 5 points (including itself) within `eps` |

Algorithm idea:
1. Build neighborhoods in the meter plane.
2. Grow clusters from core points through density-reachable chains.
3. Points that never join a dense region get label **-1** (noise).
4. Stored in `dbscan_label` (0, 1, 2, … for clusters; −1 = noise).

**HDBSCAN** (`hdbscan.HDBSCAN`)
| Parameter | Config key | Default |
|-----------|------------|---------|
| `min_cluster_size` | `spatial.hdbscan_min_cluster_size` | **8** |

HDBSCAN builds a hierarchy of density-based clusters and extracts stable clusters without a fixed `eps`. Better when clusters have **different densities**. Labels in `hdbscan_label` (−1 = noise).

**How to read labels**
- Same label → same capture cluster in space.
- Different algorithms can disagree; DBSCAN is stricter about a single scale (800 m); HDBSCAN adapts.
- These labels are **analytical features**, not the Folium “MarkerCluster” UI grouping (that is only for map display).

### 8.2 KDE risk grid

Code: `kde_risk_grid`.

1. Take all valid `(x_m, y_m)` capture points.  
2. Build a **100 × 100** regular grid over the bounding box of captures.  
3. Fit `sklearn.neighbors.KernelDensity` with:
   - kernel = **gaussian**
   - bandwidth = `spatial.kde_bandwidth_m` (**500 m**)
4. Score every grid cell → `log_density`, then `density = exp(log_density)`.

Intuition: each capture contributes a Gaussian “bump” of ~500 m width; overlapping bumps create hot ridges used later for trap candidates.

Output table: `outputs/tables/kde_grid.csv`.

### 8.3 Moran’s I (global spatial autocorrelation)

Code: `morans_i`.

1. Standardize the value column (default `weight_kg`) to z-scores.  
2. Build a **row-standardized** spatial weights matrix from **k-nearest neighbors** (k ≈ 8).  
3. Compute global Moran’s I.  
4. Permute values 999 times for a two-sided p-value.

High positive I → similar values cluster in space.

Also run on `bci_residual` when available → `outputs/tables/morans_i_bci.json` (spatial structure of body-condition residuals).

### 8.4 Getis-Ord Gi\* (local hotspots)

Code: `getis_ord_gi_star`.

1. For each point, take k nearest neighbors (k ≈ 8).  
2. Weight neighbors by inverse distance \(w = 1/(d+1)\).  
3. Compute a local Gi\* z-like score.  
4. **`hotspot = 1`** if Gi\* > **1.96** (≈ 95% two-sided normal cutoff).  
5. **`coldspot = 1`** if Gi\* < **−1.96**.

If the intensity field is nearly uniform or neighbors are sparse, few/no hotspots may be flagged (seen in some Ota runs).

### 8.5 Spatio-temporal hotspot forecast (`src/st_hotspot.py`)

Toggle: `st_hotspot.enabled` (default cell size 1000 m).

1. Bin captures into monthly grid cells `(cx, cy)`.
2. Build lag features: `prev_1m`, `prev_3m`, calendar month.
3. Train RandomForest (or GLM) to predict **next-month** cell counts; temporal holdout metrics → `outputs/tables/st_hotspot_metrics.csv`.
4. Export predicted surface → `outputs/predictions/hotspot_forecast_grid.csv` (+ GeoJSON / Folium layer **“Forecast hotspot next month”**).

This is a **grid intensity forecast**, not abundance or trap success.

---

## 9. Machine learning & forecasting

### Train/test
- Prefer **temporal holdout**: last `holdout_months` (6) as test.
- Features: numeric + one-hot categoricals; median / most-frequent imputation; standard scaling.
- Classification targets label-encoded to integers (required for XGBoost).
- Drop ID/text leaks: address, notes, source files, `query_used`, `provider`, etc.

### Leakage audit (biometry)
Near-tautological predictors are dropped before regression (e.g. `log_w`, `bci_w_over_l*` when predicting `weight_kg`).  
See `outputs/tables/leakage_audit.json` for excluded columns and honest baseline R².

### Models (from config)
- Regression: Ridge, RandomForest, XGBoost, LightGBM, CatBoost  
- Classification: logistic, RF, XGBoost, LightGBM, CatBoost (optional isotonic calibration)  
- Metrics: RMSE/MAE/MAPE/R²; accuracy/F1/ROC-AUC  
- Grouped CV: district×year blocks (`spatial_temporal_cv`)

### Capture-intensity risk proxy (**not trap success**)
Excel records successful captures only (no trap-nights). Target `high_intensity_day` = top-quartile **citywide daily capture counts**, predicted from weather/season features with temporal split.  
`n_captures` is excluded as a feature (would leak the label).  
Labeled explicitly in tables/dashboard: **proxy_high_intensity_day_NOT_trap_success**.  
Output: `outputs/tables/intensity_risk_metrics.csv`.

### Anomaly suite
- Biometry `IsolationForest` → `anomaly_iforest`  
- Geocode/spatial cluster duplicates → `anomaly_geocode_cluster`  
- Temporal spikes vs monthly baseline → `anomaly_temporal_spike`  
Summary: `outputs/tables/anomaly_report.csv`.

### Monthly forecast (`forecast_monthly`)
1. Aggregate captures to month-start series.  
2. Fit **Prophet** with yearly seasonality → `yhat`, intervals.  
3. Fallback: seasonal naive (shift 12 months).  
4. Output: `outputs/predictions/monthly_forecast.csv`

### Forecast backtest (`forecast_backtest`)
Rolling-origin 1-month-ahead Prophet evaluation (MAPE, RMSE, interval coverage) →  
`outputs/tables/forecast_backtest.csv`, `forecast_backtest_summary.csv`, figure `outputs/figures/forecast_backtest.png`  
(surfaced on **Forecast & Traps** and **Decision Support**).

### Insights outlook (separate, simpler)
Seasonal-naive blend + mild trend for briefing only (`insights_brief.md`) — not a substitute for Prophet.

### Population structure & behavior GLM (`src/statistical_analysis.py`)
- Sex-ratio / juvenile-share by year + trend tests → `outputs/tables/pop_structure_*.csv`  
- Poisson GLM: daily captures ~ temperature + precip + season → `outputs/tables/behavior_glm_daily.csv`

### Explainability (`src/explainability.py`)
- Permutation importance + SHAP for best regression, intensity-risk classifiers, and habitat RSF RF.  
- Optional 1D PDP for top-3 numeric drivers (`outputs/figures/pdp_*.png`).  
- Artifacts: `outputs/tables/explainability_*.json`.

---

## 10. How recommended traps are decided

Code: `src/optimization.py`. Output: `outputs/predictions/optimal_traps.csv`.

### Step A — Candidate sites from KDE
1. Build KDE density grid over the study area (see §8.2).  
2. Take the **top 200** grid cells by `density` as candidate sites `(x_m, y_m, density)`.  
3. If KDE unavailable, fall back to unique capture coordinates.

### Step B — Multi-score blend
Config weights (`optimization.score_weights`, defaults):

| Component | Column | Default weight |
|-----------|--------|----------------|
| Historical KDE density | `score_kde` | 0.5 |
| ST next-month forecast | `score_st` | 0.3 |
| Habitat RSF probability | `score_rsf` | 0.2 |

\[
\mathrm{blend\_score} = w_{\mathrm{kde}}\cdot\mathrm{score\_kde} + w_{\mathrm{st}}\cdot\mathrm{score\_st} + w_{\mathrm{rsf}}\cdot\mathrm{score\_rsf}
\]

Each component is min–max normalized onto candidates (nearest-neighbor join for ST/RSF surfaces).

### Step C — Greedy selection under spacing
Config: `optimization.n_traps` (25), `max_distance_between_traps_m` (2000).

1. Rank candidates by `blend_score` (fallback: KDE `density`).  
2. Greedily add a site if its distance to all already chosen sites is  
   \(\ge 0.25 \times\) `max_distance_between_traps_m` (i.e. ≥ **500 m** with defaults).  
3. If still short of `n_traps`, fill remaining highest-score sites even if closer.  
4. Assign `trap_id`, `objective_risk`, `score_components`, manager text `why_this_site`.

**Interpretation:** traps prioritize **blended historical + forecast + habitat** ridges, spaced so they are not stacked on one hotspot.

### Step D — Inspection route
Nearest-neighbor TSP heuristic on selected traps in projected meters → `route_order` (visit order, not risk rank).

### Step E — Counterfactual & effort scenarios
- Coverage of historical captures within 500 m of recommended traps → `outputs/tables/trap_counterfactual.csv`.  
- Vary `n_traps` (5…60) for diminishing-returns curve → `trap_scenarios.csv` / `trap_scenarios.png`.

### Map display
Trap `x_m`/`y_m` are converted back to lat/lon for Folium markers.

> Default optimizer is **greedy spacing**. If `pymoo` is installed it is noted on the trap table; full NSGA-II multi-objective is optional / experimental. Scenarios that vary `n_traps` approximate a coverage–effort Pareto curve.

---

## 11. How the interactive heatmap is made

Code: `src/visualization.py` → `make_folium_map`.  
Output: `outputs/maps/capture_heatmap.html`.

### 11.1 Library & basemap
- Built with **Folium** (Leaflet.js in the browser).
- Basemaps (toggleable): CartoDB Positron + OpenStreetMap.
- Map center = mean lat/lon of geocoded captures; default zoom ≈ 12.

### 11.2 Folium `HeatMap` rendering (all heat layers)
Each heat layer is a list of points `[lat, lon]` or `[lat, lon, weight]`.

Leaflet HeatMap (via `folium.plugins.HeatMap`) then:
1. Places a radial kernel at each point (parameters `radius`, `blur`, `max_zoom`).
2. Accumulates intensity on a canvas.
3. Colors intensity with a gradient (blue→red, green, etc.).

Defaults used in this project: `radius≈14–16`, `blur≈18–20`.  
**This is a visualization smoother**, independent of the sklearn KDE used for trap siting (§8.2). The trap KDE is in projected meters; the Folium heatmap is in web-map screen space.

### 11.3 Heat layer formulas

| Layer | Points included | Weight \(w\) | Default visible? |
|-------|-----------------|--------------|------------------|
| **Captures** | All geocoded captures | \(w = 1\) (equal) | Yes |
| **Near-water ≤200 m** | `dist_water_m ≤ 200` | \(w = 1/(1 + d/100)\) | Yes |
| **Near-forest ≤500 m** | `dist_forest_m ≤ 500` | \(w = 1/(1 + d/200)\) | No |
| **Near-farm ≤200 m** | `dist_farm_m ≤ 200` | \(w = 1/(1 + d/80)\) | No |
| **NDVI-weighted** | Rows with `ndvi` | \(w = (\mathrm{NDVI}+0.2)/1.2\) clipped | No |
| **Habitat suitability** | Rows with score | \(w =\) `habitat_suitability` | Yes |

Closer to water/forest/farm → **larger weight** → hotter locally. Habitat/NDVI heatmaps emphasize **ecological score**, not raw count.

### 11.4 Vector overlays (OSM caches)
| Overlay | Source file | Geometry drawn |
|---------|-------------|----------------|
| Waterway: river/stream/canal/drain | `waterways_ota.gpkg` | Polylines, color by type |
| Forest / woodland | `forests_ota.gpkg` | Polygons (capped by `map_max_features`) |
| Farmland / orchard / meadow | `farmland_ota.gpkg` | Polygons |

Only drawn if the corresponding config `enabled` flag is true **and** the cache exists.

### 11.5 Point markers (not the same as DBSCAN)
1. **MarkerCluster** (Folium plugin): groups nearby *map markers* for readability when zoomed out. This is **UI clustering**, not `dbscan_label`.  
2. Sample up to 600 captures; color by water distance (≤100 m / ≤200 m / farther).  
3. Popup shows district, date, sex/weight, `dist_water/forest/farm`, NDVI, habitat.  
4. Optional layer: all captures with `dist_water_m ≤ 200`.  
5. Optional Gi\* hotspot markers if any `hotspot==1`.  
6. Top district centroids as text labels.  
7. Recommended traps as red markers (`trap_id`, `route_order`, blend scores).  
8. Optional **Forecast hotspot next month** layer from `hotspot_forecast_grid` (when ST module ran).

### 11.6 Layer control & legend
- Leaflet Layer Control lists every FeatureGroup (heat + overlays + markers).  
- Fixed HTML legend in the bottom-left explains colors.

---

## 12. Other mechanisms worth knowing

### Historical district features (`add_historical_district_features`)
For each district, build a daily capture series, then **shift by 1 day** before rolling so features only use the past:
- `prev_1d`, `prev_7d`, `prev_30d`, `prev_365d`  
- rolling mean/std of district intensity  
- `same_month_prev_year`, `growth_rate_30`  
- `district_cum` = cumulative captures in that district up to the row  

Used as predictors without peeking at future captures.

### Astronomy (`enrich_astro`)
Per capture date at city-center (or capture) location via `astral`/`ephem`:
- `sunrise_hour`, `sunset_hour`, `day_length_h`  
- `moon_phase` / `moon_illumination` (ephem Moon phase / 100)  
- `hours_after_sunset`, `hours_before_sunrise`  

### Insights time-of-day / weather
- Peak hour, TOD bin shares, weekday counts.  
- Daily capture counts correlated with mean daily weather (Pearson r).  
- Wet day = daily precipitation ≥ 1 mm.

### Parquet safety
Before writing Parquet, mixed object columns (e.g. Excel `notes` with ints + strings) are coerced to strings so PyArrow does not fail.

### Reproducibility
- `project.random_seed` seeds numpy / sklearn paths where used.  
- Config + dataframe fingerprints stored in report metadata.

---

## 13. Insights brief methods (`src/insights.py`)

| Analysis | Method |
|----------|--------|
| Trend | Monthly counts; OLS slope vs time; recent 90d vs prior 90d rate |
| Seasonality | Mean captures by calendar month |
| Time of day | Hour histogram; TOD bins; share within 6h after sunset |
| Weather links | Daily capture count vs mean weather; Pearson r; wet vs dry days |
| Location / ecology | District HHI; water/forest/farm/NDVI/habitat summaries |
| Outlook | Seasonal-naive blend + trend (briefing only) |

Outputs: `outputs/reports/insights_brief.md`, `outputs/tables/insight_*.csv`, `insight_ecology_summary.json`.

---

## 13b. Publication pack & GIS (`src/publication.py`)

Toggle: `publication.enabled`.

| Artifact | Role |
|----------|------|
| `outputs/reports/manuscript_methods.md` | Auto methods text for all 15 targets |
| `outputs/reports/results_tables.md` | Index of result CSVs |
| `outputs/tables/target_coverage_matrix.csv` | Target → status checklist (DSS) |
| `outputs/gis/captures.geojson` (+ `.gpkg`) | Capture points for QGIS |
| `outputs/gis/optimal_traps.geojson` | Recommended traps |
| `outputs/gis/hotspot_forecast.geojson` | Next-month ST surface |
| `outputs/gis/habitat_suitability.geojson` | Heuristic + RSF scores |

Research report (`src/reporting.py`) includes a **Target coverage** section pointing at this matrix.

---

## 13c. Decision Support dashboard

`streamlit run src/dashboard.py` — top page **Decision Support**:

- Next-month Prophet forecast + embedded heatmap (incl. forecast hotspots / traps)  
- Recommended traps + route + effort scenarios curve  
- Habitat RSF AUC / trap counterfactual KPIs  
- LLM narrative excerpt (`insights_llm.md`)  
- 15-target coverage checklist  

Other pages unchanged: Overview, Insights, Heatmap, Temporal, Behavior, Spatial, Drivers, Forecast & Traps (incl. backtest), Statistics, Explorer.

---

## 14. Project layout

```
racoon_ds/
├── config.yaml / config.smoke.yaml
├── .env.example
├── Data/260625 捕獲データ/     # Ota Excel (source of truth)
├── data/processed|enriched|external
├── src/
│   ├── preprocessing.py       # Ota load + clean
│   ├── geocoding.py           # Google → Nominatim
│   ├── enrichment.py          # weather, astro, OSM layers, NDVI
│   ├── landscape_features.py  # multi-scale buffers + district aggregates
│   ├── feature_engineering.py # temporal/bio/habitat heuristic
│   ├── habitat_model.py       # presence–background RSF
│   ├── spatial_stats.py       # DBSCAN, HDBSCAN, KDE, Moran, Gi*
│   ├── st_hotspot.py          # monthly grid next-month forecast
│   ├── statistical_analysis.py# tests, pop structure, behavior GLM
│   ├── modeling.py            # ML, intensity risk, Prophet, backtest, anomalies
│   ├── explainability.py      # SHAP / PDP / why_this_site
│   ├── optimization.py        # blended traps + route + counterfactual
│   ├── publication.py         # methods pack + GIS export + scenarios
│   ├── visualization.py       # figures + Folium heatmap
│   ├── insights.py            # research brief (+ optional LLM hook)
│   ├── llm_insights.py        # Ollama grounded narrative
│   ├── reporting.py           # research_report.md
│   ├── dashboard.py           # Streamlit DSS
│   └── pipeline.py            # orchestration (--from-enriched)
└── outputs/
    ├── figures|reports|maps|tables|predictions
    └── gis/                   # GeoJSON / GPKG for QGIS
```

---

## 15. Key outputs

| Path | Contents |
|------|----------|
| `data/enriched/captures_enriched.parquet` | Full analysis table (+ `habitat_rsf_prob` after RSF) |
| `data/external/geocode_cache.parquet` | Address cache |
| `data/external/waterways_ota.gpkg` | OSM waterways |
| `data/external/forests_ota.gpkg` | OSM forest |
| `data/external/farmland_ota.gpkg` | OSM farmland |
| `data/external/ndvi_cache.parquet` | Sentinel-2 NDVI cache |
| `data/external/weather_cache.parquet` | Open-Meteo cache |
| `outputs/tables/kde_grid.csv` | KDE density surface for traps |
| `outputs/tables/leakage_audit.json` | Biometry leakage exclusions |
| `outputs/tables/habitat_rsf_metrics.csv` | Fitted habitat RSF AUC |
| `outputs/tables/intensity_risk_metrics.csv` | High-intensity day **proxy** metrics |
| `outputs/tables/forecast_backtest.csv` | Prophet rolling-origin backtest |
| `outputs/tables/pop_structure_*.csv` | Sex / juvenile structure |
| `outputs/tables/behavior_glm_daily.csv` | Daily captures GLM |
| `outputs/tables/anomaly_report.csv` | QA anomaly flags |
| `outputs/tables/trap_counterfactual.csv` | Historical coverage of recommended traps |
| `outputs/tables/trap_scenarios.csv` | Effort diminishing returns |
| `outputs/tables/target_coverage_matrix.csv` | 15-target checklist |
| `outputs/predictions/monthly_forecast.csv` | Prophet forecast |
| `outputs/predictions/hotspot_forecast_grid.csv` | ST next-month surface |
| `outputs/predictions/optimal_traps.csv` | Blended traps + route + `why_this_site` |
| `outputs/gis/*.geojson` | QGIS layers (captures, traps, habitat, ST) |
| `outputs/maps/capture_heatmap.html` | Interactive ecological map |
| `outputs/reports/research_report.md` | Pipeline report |
| `outputs/reports/insights_brief.md` | Trend / ecology briefing |
| `outputs/reports/insights_llm.md` | Ollama decisions narrative |
| `outputs/reports/manuscript_methods.md` | Auto methods pack |

---

## 16. Caveats (read before interpreting)

1. **Geocode quality** drives all spatial metrics (water/forest/farm/NDVI/habitat/map). Nominatim may snap house numbers to town centroids.  
2. **OSM** is volunteer-mapped: incomplete ditches/forests possible; distances are to geometries, not true banks/edges.  
3. **NDVI** has cloud gaps and `max_new_samples` limits; coverage grows across runs.  
4. **`habitat_suitability`** is a transparent heuristic prior; prefer **`habitat_rsf_prob`** for fitted preference when AUC is adequate. RSF background covariates are nearest-neighbor transferred (approximate).  
4b. **Multi-scale buffers** mitigate centroid collapse but still share values across captures snapped to the same coordinate; district_* uses capture-footprint hulls, not official admin boundaries. Census pop density is not available — use `district_building_density_proxy`.  
4c. **Point `ndvi`** is a ~30 m Sentinel-2 sample at the geocode; prefer **`ndvi_buf_500m_mean`** (etc.) when addresses snap to town/district centroids.  
5. **Intensity-risk** predicts high-capture *days*, **not** trap success (no trap-nights in source Excel).  
6. **DBSCAN/HDBSCAN labels ≠ Folium MarkerCluster** — different purposes.  
7. **Folium heatmap ≠ sklearn KDE** — map heat is for display; trap siting uses meter-based KDE (+ ST + RSF blend).  
8. **Trap sites** optimize blended score + spacing, not legal access, ownership, or cost.  
9. Weather–capture correlations / GLM links are **associational** (effort/detectability confound).  
10. Out of scope without new field design: capture–recapture / N-mixture abundance; true trap success.

---

## Tests

```bash
pytest -q
```
