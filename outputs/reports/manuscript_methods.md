# Manuscript methods (auto-generated)

**Generated:** 2026-09-22T01:32:20
**Project:** raccoon_capture_ds v1.0.0

## Study system
Ota City (太田市), Gunma, Japan — invasive raccoon (*Procyon lotor*) capture records, FY2022–2025.

## Analytical targets

Coverage status is a scientific verdict, not file existence. `supported` = estimand + comparator + non-invalid numbers. `diagnostic_only` = ran, but a simpler baseline wins or the claim is not operational. `invalid` = artifact exists but the numbers cannot support the claim (e.g. negative counts).

### Encounter intensity (effort × phenology)
- **Role:** science
- **Method module:** `intensity_model Poisson GLM`
- **Primary artifact:** `outputs/tables/intensity_effort_glm.csv`
- **Coverage:** `available` — artifact present

### Habitat selection (blocked RSF GLM)
- **Role:** science
- **Method module:** `habitat_model independent background`
- **Primary artifact:** `outputs/tables/habitat_rsf_metrics.csv`
- **Coverage:** `available` — artifact present

### Prospective trap siting
- **Role:** science
- **Method module:** `optimization holdout-year coverage`
- **Primary artifact:** `outputs/tables/trap_prospective.csv`
- **Coverage:** `available` — artifact present

### Spatio-temporal hotspot (lattice + zeros)
- **Role:** science
- **Method module:** `st_hotspot Poisson vs naive`
- **Primary artifact:** `outputs/predictions/hotspot_forecast_grid.csv`
- **Coverage:** `available` — artifact present

### Wildlife population structure (descriptive)
- **Role:** science
- **Method module:** `insights + pop_structure`
- **Primary artifact:** `outputs/tables/pop_structure_sex_ratio_by_year.csv`
- **Coverage:** `available` — artifact present

### Capture-intensity day proxy (not trap success)
- **Role:** science
- **Method module:** `intensity_risk PROXY`
- **Primary artifact:** `outputs/tables/intensity_risk_metrics.csv`
- **Coverage:** `available` — artifact present

### Seasonal / weather associations
- **Role:** science
- **Method module:** `insights + behavior_glm`
- **Primary artifact:** `outputs/tables/behavior_glm_daily.csv`
- **Coverage:** `available` — artifact present

### Body condition (descriptive BCI + Moran)
- **Role:** science
- **Method module:** `BCI + Moran bci_residual`
- **Primary artifact:** `outputs/tables/morans_i_bci.json`
- **Coverage:** `available` — artifact present

### Citywide monthly counts (Prophet vs naive)
- **Role:** diagnostic
- **Method module:** `log1p Prophet + seasonal naive + persistence`
- **Primary artifact:** `outputs/tables/forecast_backtest_summary.csv`
- **Coverage:** `diagnostic_only` — seasonal_naive MAE-wins vs Prophet (6.2 vs 9.2); Prophet kept as comparator; DSS yhat uses the winner; not a trap-siting claim

### GIS decision support
- **Role:** tooling
- **Method module:** `Folium + GeoPackage`
- **Primary artifact:** `outputs/gis/captures.geojson`
- **Coverage:** `available` — artifact present

### Publication pack
- **Role:** tooling
- **Method module:** `publication pack`
- **Primary artifact:** `outputs/reports/manuscript_methods.md`
- **Coverage:** `available` — tooling artifact

## Statistical conventions
- Temporal train/test splits for ML; GroupKFold by district×year where noted.
- Multiple testing: Benjamini–Hochberg FDR on hypothesis battery.
- Biometric regression excludes tautological transforms (see `leakage_audit.json`).
- Capture-intensity risk is a **proxy** — trap-nights are not in the source Excel.
- Geocode precision varies (Nominatim town centroids possible).
- Citywide monthly forecast is log1p-Prophet vs seasonal naive vs persistence; DSS uses the MAE winner; negative counts invalidate the claim.

## Reproducibility
- Config fingerprint path: models/ and parquet meta.json
- Random seed: 42
