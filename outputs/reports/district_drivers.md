# Why do some districts have more captures?

Associational analysis of district landscape / buffer characteristics vs capture counts.

- Highest-capture districts: 沢野 (66), 尾島 (63), 生品 (50), 綿打 (44), 宝泉 (40)
- Landscape traits linked to more captures: district_n_rivers (ρ=0.36), district_river_length_m (ρ=0.35), district_forest_n_patches (ρ=0.20), district_forest_pct (ρ=0.15), district_forest_lpi (ρ=0.15)
- Traits linked to fewer captures (or hotter when lower): mean_dist_farm_m (ρ=-0.05), mean_dist_water_m (ρ=-0.04), district_elevation_mean_m (ρ=-0.02), mean_elevation_m (ρ=-0.02)
- Note: district_area_km2 / district_n_capture_sites also correlate strongly but partly reflect larger capture footprints (mechanical), not ecology alone.
- Caveat: associations only — trap effort, reporting, and geocode centroid collapse can inflate shared landscape values within a district.

## Strongest Spearman links

- `district_area_km2`: ρ=0.57 (p=1.29e-08) — ↑ feature → ↑ captures
- `district_n_capture_sites`: ρ=0.55 (p=3.75e-08) — ↑ feature → ↑ captures
- `district_n_rivers`: ρ=0.36 (p=0.000751) — ↑ feature → ↑ captures
- `district_river_length_m`: ρ=0.35 (p=0.000932) — ↑ feature → ↑ captures
- `district_forest_n_patches`: ρ=0.20 (p=0.0704) — ↑ feature → ↑ captures
- `district_forest_pct`: ρ=0.15 (p=0.154) — ↑ feature → ↑ captures
- `district_forest_lpi`: ρ=0.15 (p=0.16) — ↑ feature → ↑ captures
- `mean_buf_1000m_farm_pct`: ρ=0.14 (p=0.183) — ↑ feature → ↑ captures
- `district_forest_edge_density`: ρ=0.14 (p=0.194) — ↑ feature → ↑ captures
- `mean_buf_500m_farm_pct`: ρ=0.13 (p=0.215) — ↑ feature → ↑ captures
- `mean_habitat_suitability`: ρ=0.13 (p=0.212) — ↑ feature → ↑ captures
- `district_building_density_proxy`: ρ=0.12 (p=0.253) — ↑ feature → ↑ captures
- `mean_buf_500m_forest_pct`: ρ=0.12 (p=0.256) — ↑ feature → ↑ captures
- `mean_ndvi`: ρ=0.12 (p=0.274) — ↑ feature → ↑ captures
- `district_water_pct`: ρ=0.12 (p=0.276) — ↑ feature → ↑ captures

## Top vs bottom district means

- `district_river_length_m`: top=11065.83, bottom=1720.31, Δ=+9345.51
- `mean_dist_farm_m`: top=144.87, bottom=270.28, Δ=-125.41
- `mean_dist_forest_m`: top=1190.85, bottom=1117.15, Δ=+73.70
- `district_n_rivers`: top=66.10, bottom=10.75, Δ=+55.35
- `mean_dist_water_m`: top=184.23, bottom=137.01, Δ=+47.22
- `mean_buf_500m_farm_pct`: top=23.05, bottom=17.04, Δ=+6.01
- `mean_buf_1000m_farm_pct`: top=21.02, bottom=15.24, Δ=+5.78
- `district_area_km2`: top=5.72, bottom=0.78, Δ=+4.94
- `district_farm_pct`: top=23.74, bottom=19.16, Δ=+4.58
- `district_n_capture_sites`: top=5.10, bottom=1.00, Δ=+4.10
- `mean_buf_500m_forest_edge_density`: top=8.80, bottom=5.46, Δ=+3.34
- `district_elevation_mean_m`: top=46.73, bottom=50.00, Δ=-3.27