# Raccoon Capture Insights Brief

**Generated:** 2026-09-21T23:46:22
**Study window:** 2022-04-04 → 2026-03-30
**Records:** 807

## Executive findings

1. Seasonality peaks in month 7 and troughs in month 1; plan trap effort ahead of the peak window.
2. Monthly capture trend is increasing (~0.17 captures/month; not strongly significant, p=0.098).
3. Last 90 days vs prior 90 days: -35.8% change in daily capture rate (0.38/day).
4. Captures concentrate around hour 10:00 (median 10.0). This is consistent with morning cage-check / dispatch time, not raccoon activity.
5. Dominant time-of-day bin: morning.
6. Weekend share is 0% (or ≈0): the series is a weekday municipal operation. Model effort explicitly; do not treat Saturday/Sunday zeros as ecology.
7. Hours-after-sunset is not interpreted as nocturnal activity: capture hour is a cage-check timestamp (timezone-local). Astral times use Asia/Tokyo.
8. Strongest daily weather–capture association: temperature_2m (r=+0.20). Use as a conditional risk factor, not causal proof.
9. Average daily captures on wet days (1.93) vs dry days (1.65).
10. Warmer days coincide with more captures (r=+0.20): consistent with higher outdoor foraging / movement when temperatures rise (or with higher human trap-check effort in mild weather).
11. Warm days (>20°C) average 1.84 captures vs cold days (≤10°C) 1.40 (1.32×): raccoons (or trapping success) appear more active in warmer conditions.
12. Mild days (10–20°C) average 1.62 captures/day (cold 1.40, warm 1.84).
13. Highest average daily captures in temperature bin **>25C** (1.86/day); lowest in **<=5C** (1.31/day).
14. Within-month temperature residual correlation is weak (r=+0.08): much of the raw temp effect may be seasonal phenology rather than day-to-day weather.
15. Spatial concentration: top-3 districts ['沢野', '尾島', '生品'] account for 22% of captures (HHI=0.035).
16. Highest-capture districts: 沢野 (66), 尾島 (63), 生品 (50), 綿打 (44), 宝泉 (40)
17. Landscape traits linked to more captures: district_n_rivers (ρ=0.36), district_river_length_m (ρ=0.35), district_forest_n_patches (ρ=0.20), district_forest_pct (ρ=0.15), district_forest_lpi (ρ=0.15)
18. Traits linked to fewer captures (or hotter when lower): mean_dist_farm_m (ρ=-0.05), mean_dist_water_m (ρ=-0.04), district_elevation_mean_m (ρ=-0.02), mean_elevation_m (ρ=-0.02)
19. Median distance to nearest OSM waterway is 147 m (54% within 200 m) — riverside / irrigation corridors are priority search bands.
20. Median distance to OSM forest/woodland is 992 m (27% within 500 m).
21. Median distance to farmland/orchard/meadow is 96 m (47% within 100 m) — agricultural edges are a dominant landscape context.
22. Sentinel-2 NDVI coverage 83% (median=0.17; high NDVI>0.4 share=9%).
23. Habitat suitability median=0.72 (p90=0.8052829723035205). Score blends NDVI + forest/water/farm proximity + breeding season.
24. Gi*-style hotspot share: 0.0% of captures.
25. Sex structure among known-sex captures: 69% male.
26. Mean weight breeding vs non-breeding season: 6.47 kg vs 5.31 kg.
27. Capture footprint centroid drifted from (36.2874, 139.3380) in 2022 to (36.2730, 139.3642) in 2026.
28. DBSCAN found 41 spatial capture clusters (compare landscape medians across clusters for habitat niches).
29. Strongest landscape↔biometric link: habitat_suitability vs body_length_cm (r=+0.13).
30. Forecast outlook flags historically high-intensity months: [3, 5, 6, 7, 8, 10]. Method: seasonal_naive_blend_trend.
31. Next-month expected captures ≈ 18.4 (seasonal baseline 20.0).

## 1. Trends & seasonality

- Peak month: **Jul**; trough: **Jan**
- Linear monthly slope: **0.166** captures/month (p=0.0981)
- Recent 90d daily rate: **0.378** (Δ vs prior 90d: -35.8%)

### Annual captures
|   year |   captures |
|-------:|-----------:|
|   2022 |         96 |
|   2023 |        206 |
|   2024 |        228 |
|   2025 |        243 |
|   2026 |         34 |

### Seasonal profile
|   month |   avg_captures |   std_captures |   n_years |
|--------:|---------------:|---------------:|----------:|
|       1 |           7.75 |        2.62996 |         4 |
|       2 |           7.75 |        2.87228 |         4 |
|       3 |          17.5  |        5.68624 |         4 |
|       4 |          17    |        5.47723 |         4 |
|       5 |          20.25 |        8.01561 |         4 |
|       6 |          24    |       12.0277  |         4 |
|       7 |          31.25 |       13.326   |         4 |
|       8 |          18.25 |        4.272   |         4 |
|       9 |          13.75 |        3.20156 |         4 |
|      10 |          23.25 |       11.2953  |         4 |
|      11 |          13    |        5.16398 |         4 |
|      12 |           8    |        4.96655 |         4 |

## 2. Capture timing & behavior windows

- Peak hour: **10**; median hour: **10.0**
- TOD shares: `{'morning': 0.6332094175960347, 'afternoon': 0.35811648079306074, 'evening': 0.008674101610904586, 'night': 0.0}`
- Weekend share: **0.0**
- Within 6h after sunset: **0.739010989010989**

|   dayofweek | day   |   captures |
|------------:|:------|-----------:|
|           0 | Mon   |        255 |
|           1 | Tue   |        168 |
|           2 | Wed   |        129 |
|           3 | Thu   |        118 |
|           4 | Fri   |        137 |

## 3. Weather associations

- Daily capture↔weather correlations: `{'temperature_2m': 0.20462114421035366, 'precipitation': 0.02832484318708932, 'relative_humidity_2m': 0.050705491491923015, 'wind_speed_10m': -0.001372269967316716, 'cloud_cover': 0.02905110663245228, 'snowfall': -0.059629816137393946, 'moon_illumination': 0.02918959685284809}`
- Within-month temperature residual correlation: **0.08366955078489834**
- Avg captures wet vs dry days: **1.9310344827586208** / **1.6469298245614035**
- Temp regimes (avg captures/day): `{'cold_le_10C': {'n_days': 65, 'avg_captures': 1.4}, 'mild_10_20C': {'n_days': 146, 'avg_captures': 1.6164383561643836}, 'warm_gt_20C': {'n_days': 242, 'avg_captures': 1.8429752066115703}}`

### Ranked weather ↔ daily-capture correlations
| variable             |   pearson_r |      abs_r |
|:---------------------|------------:|-----------:|
| temperature_2m       |  0.204621   | 0.204621   |
| snowfall             | -0.0596298  | 0.0596298  |
| relative_humidity_2m |  0.0507055  | 0.0507055  |
| moon_illumination    |  0.0291896  | 0.0291896  |
| cloud_cover          |  0.0290511  | 0.0290511  |
| precipitation        |  0.0283248  | 0.0283248  |
| wind_speed_10m       | -0.00137227 | 0.00137227 |

### Captures by temperature bin
| temp_bin   |   avg_daily_captures |   total |   n_days |
|:-----------|---------------------:|--------:|---------:|
| <=5C       |              1.30769 |      17 |       13 |
| 5-10       |              1.42308 |      74 |       52 |
| 10-15      |              1.4697  |      97 |       66 |
| 15-20      |              1.7375  |     139 |       80 |
| 20-25      |              1.82022 |     162 |       89 |
| >25C       |              1.85621 |     284 |      153 |

### Foraging / outdoor-activity interpretations

- Warmer days coincide with more captures (r=+0.20): consistent with higher outdoor foraging / movement when temperatures rise (or with higher human trap-check effort in mild weather).
- Warm days (>20°C) average 1.84 captures vs cold days (≤10°C) 1.40 (1.32×): raccoons (or trapping success) appear more active in warmer conditions.
- Mild days (10–20°C) average 1.62 captures/day (cold 1.40, warm 1.84).
- Highest average daily captures in temperature bin **>25C** (1.86/day); lowest in **<=5C** (1.31/day).
- Within-month temperature residual correlation is weak (r=+0.08): much of the raw temp effect may be seasonal phenology rather than day-to-day weather.
- Wet days (≥1 mm) have more captures than dry days (1.93 vs 1.65; precip↔captures r=+0.03). Rain can suppress movement or reduce trap checks.
- Snowfall↔captures r=-0.06: snow cover often reduces foraging efficiency and can concentrate animals near reliable food sources.
- Heavier animals associate with colder capture days (weight↔temp r=-0.34): may reflect winter condition, adult bias, or seasonal demography — not just activity.
- Caveat: capture counts mix animal activity with trap placement and check effort; treat weather links as hypotheses for field validation.

### Temperature × landscape (cold vs warm capture sites)
| landscape     |   median_cold_le_10C |   median_warm_gt_20C |   n_cold |   n_warm |
|:--------------|---------------------:|---------------------:|---------:|---------:|
| dist_farm_m   |              106.051 |              88.1785 |       93 |      416 |
| dist_water_m  |              138.49  |             154.355  |       93 |      416 |
| dist_forest_m |              900.579 |             992.294  |       93 |      416 |

### Temperature ↔ landscape correlations (event-level)
| weather        | landscape           |   pearson_r |
|:---------------|:--------------------|------------:|
| temperature_2m | dist_farm_m         |  0.00161244 |
| temperature_2m | dist_water_m        |  0.0751744  |
| temperature_2m | dist_forest_m       |  0.0412299  |
| temperature_2m | dist_city_center_m  | -0.0464515  |
| temperature_2m | habitat_suitability | -0.130846   |

### Biometric ↔ weather correlations
```json
{
  "weight_kg": {
    "temperature_2m": -0.3406541806635111,
    "precipitation": 0.05310796447363216,
    "relative_humidity_2m": -0.03723710973246315,
    "wind_speed_10m": 0.11851480793948066,
    "cloud_cover": -0.052903290546134144,
    "snowfall": 0.05467820201416525,
    "moon_illumination": -0.06477112127502281
  },
  "body_length_cm": {
    "temperature_2m": -0.32325051493503076,
    "precipitation": 0.023509538417904704,
    "relative_humidity_2m": -0.04136916339177858,
    "wind_speed_10m": 0.11009635139813088,
    "cloud_cover": -0.06403794181324954,
    "snowfall": 0.026079429642915153,
    "moon_illumination": -0.025931426957591076
  },
  "bci_residual": {
    "temperature_2m": -0.22982146810899423,
    "precipitation": 0.05763809039839466,
    "relative_humidity_2m": -0.0021492058529907856,
    "wind_speed_10m": 0.08948567313633257,
    "cloud_cover": -0.038845812034179174,
    "snowfall": 0.05119447546521653,
    "moon_illumination": -0.0910476929482685
  }
}
```

## 4. Capture locations & ecological schema

- Geocode coverage: **0.9021065675340768**
- Top-3 districts: **['沢野', '尾島', '生品']** (share=0.2218091697645601)
- District HHI: **0.03487606123003644**
- Hotspot share: **0.0**

### Proximity & vegetation

- Water (`dist_water_m`): `{'n': 728, 'median_m': 147.05034645054252, 'mean_m': 226.22564623396173, 'p25_m': 77.66751753968325, 'p75_m': 392.3893807038987, 'share_within_100m': 0.32094175960346966, 'share_within_200m': 0.5439900867410161, 'share_within_500m': 0.7992565055762082}`
- Forest (`dist_forest_m`): `{'n': 728, 'median_m': 992.2942513669014, 'mean_m': 1243.077466131503, 'share_within_200m': 0.13135068153655513, 'share_within_500m': 0.2738537794299876, 'share_within_1000m': 0.46964064436183395}`
- Farmland (`dist_farm_m`): `{'n': 728, 'median_m': 96.4966708505117, 'mean_m': 158.4541598614895, 'share_within_50m': 0.298636926889715, 'share_within_100m': 0.46716232961586124, 'share_within_200m': 0.644361833952912}`
- NDVI: `{'n': 671, 'coverage': 0.8314745972738538, 'median': 0.16830664163266035, 'mean': 0.21415604584256984, 'p25': 0.11860455609798713, 'p75': 0.2852520086224713, 'share_high_gt_0_4': 0.09045848822800495, 'share_low_lt_0_2': 0.483271375464684}`
- NDVI correlations: `{'weight_kg': -0.06470828165109162, 'body_length_cm': -0.07177020345148691, 'dist_water_m': 0.1165107473457201, 'dist_forest_m': -0.2708644245432109, 'dist_farm_m': 0.040348103805121015, 'habitat_suitability': 0.3781255441501798}`
- Habitat suitability median/mean/p90: **0.7163331848136777** / **0.7116238494201452** / **0.8052829723035205**

### Waterway types
| waterway_type   |   captures |
|:----------------|-----------:|
| drain           |        270 |
| river           |        241 |
| stream          |        217 |
| (none)          |         79 |

### Forest / farm types
| forest_type   |   captures |
|:--------------|-----------:|
| (none)        |        633 |
| forest        |        174 |

| farm_type   |   captures |
|:------------|-----------:|
| farmland    |        728 |
| (none)      |         79 |

### District rank
| district   |   captures |     share |   cum_share |
|:-----------|-----------:|----------:|------------:|
| 沢野         |         66 | 0.0817844 |   0.0817844 |
| 尾島         |         63 | 0.0780669 |   0.159851  |
| 生品         |         50 | 0.0619579 |   0.221809  |
| 綿打         |         44 | 0.0545229 |   0.276332  |
| 宝泉         |         40 | 0.0495663 |   0.325898  |
| 毛里田        |         38 | 0.047088  |   0.372986  |
| 韮川         |         37 | 0.0458488 |   0.418835  |
| 木崎         |         30 | 0.0371747 |   0.45601   |
| 強戸         |         24 | 0.0297398 |   0.48575   |
| 細谷町        |         22 | 0.0272615 |   0.513011  |
| 新田中        |         19 | 0.023544  |   0.536555  |
| 押切町        |         18 | 0.0223048 |   0.55886   |
| 藪塚東部       |         16 | 0.0198265 |   0.578686  |
| 休泊         |         16 | 0.0198265 |   0.598513  |
| 新田小        |         15 | 0.0185874 |   0.6171    |
| 下田島        |         13 | 0.016109  |   0.633209  |
| 鳥之郷        |         13 | 0.016109  |   0.649318  |
| 米沢町        |         13 | 0.016109  |   0.665428  |
| 世良田        |         13 | 0.016109  |   0.681537  |
| 由良町        |         11 | 0.0136307 |   0.695167  |

### Why some districts have more captures (landscape drivers)

- Highest-capture districts: 沢野 (66), 尾島 (63), 生品 (50), 綿打 (44), 宝泉 (40)
- Landscape traits linked to more captures: district_n_rivers (ρ=0.36), district_river_length_m (ρ=0.35), district_forest_n_patches (ρ=0.20), district_forest_pct (ρ=0.15), district_forest_lpi (ρ=0.15)
- Traits linked to fewer captures (or hotter when lower): mean_dist_farm_m (ρ=-0.05), mean_dist_water_m (ρ=-0.04), district_elevation_mean_m (ρ=-0.02), mean_elevation_m (ρ=-0.02)
- Note: district_area_km2 / district_n_capture_sites also correlate strongly but partly reflect larger capture footprints (mechanical), not ecology alone.
- Caveat: associations only — trap effort, reporting, and geocode centroid collapse can inflate shared landscape values within a district.

#### Correlations (district feature ↔ capture count)
| feature                           |   pearson_r |   pearson_p |   spearman_rho |   spearman_p |   n_districts |
|:----------------------------------|------------:|------------:|---------------:|-------------:|--------------:|
| district_area_km2                 |  0.819194   | 5.50251e-22 |      0.566705  |  1.28657e-08 |            86 |
| district_n_capture_sites          |  0.834089   | 2.05821e-23 |      0.551436  |  3.74602e-08 |            86 |
| district_n_rivers                 |  0.682134   | 4.77984e-13 |      0.356599  |  0.000751446 |            86 |
| district_river_length_m           |  0.795051   | 6.24583e-20 |      0.350686  |  0.000931843 |            86 |
| district_forest_n_patches         |  0.276349   | 0.010006    |      0.19605   |  0.0704368   |            86 |
| district_forest_pct               | -0.0756063  | 0.489016    |      0.154973  |  0.154228    |            86 |
| district_forest_lpi               | -0.0709992  | 0.515947    |      0.152831  |  0.160074    |            86 |
| mean_buf_1000m_farm_pct           |  0.117542   | 0.278249    |      0.144081  |  0.18305     |            87 |
| district_forest_edge_density      | -0.102951   | 0.345544    |      0.141569  |  0.193531    |            86 |
| mean_buf_500m_farm_pct            |  0.128476   | 0.235647    |      0.134162  |  0.215385    |            87 |
| mean_habitat_suitability          |  0.0183594  | 0.859829    |      0.129229  |  0.211982    |            95 |
| district_building_density_proxy   | -0.0449243  | 0.681276    |      0.124508  |  0.253371    |            86 |
| mean_buf_500m_forest_pct          | -0.0522003  | 0.631101    |      0.123147  |  0.255809    |            87 |
| mean_ndvi                         |  0.00788566 | 0.943945    |      0.122171  |  0.274207    |            82 |
| district_water_pct                |  0.077156   | 0.480127    |      0.118775  |  0.276056    |            86 |
| district_farm_pct                 |  0.11821    | 0.278365    |      0.11764   |  0.280706    |            86 |
| mean_buf_500m_forest_edge_density | -0.0269539  | 0.804275    |      0.111869  |  0.302264    |            87 |
| mean_buf_1000m_forest_pct         | -0.0453752  | 0.67644     |      0.106273  |  0.327239    |            87 |
| mean_buf_500m_shannon             |  0.033253   | 0.759786    |      0.0908748 |  0.402537    |            87 |
| mean_buf_500m_urban_pct           |  0.0809101  | 0.45628     |      0.0822326 |  0.448927    |            87 |

#### Top vs bottom district means
| feature                           |    top_mean |   bottom_mean |   top_minus_bottom |
|:----------------------------------|------------:|--------------:|-------------------:|
| district_river_length_m           | 11065.8     |   1720.31     |         9345.51    |
| mean_dist_farm_m                  |   144.869   |    270.277    |         -125.407   |
| mean_dist_forest_m                |  1190.85    |   1117.15     |           73.7031  |
| district_n_rivers                 |    66.1     |     10.75     |           55.35    |
| mean_dist_water_m                 |   184.225   |    137.006    |           47.2195  |
| mean_buf_500m_farm_pct            |    23.0478  |     17.0407   |            6.00715 |
| mean_buf_1000m_farm_pct           |    21.025   |     15.2414   |            5.78356 |
| district_area_km2                 |     5.72399 |      0.784137 |            4.93985 |
| district_farm_pct                 |    23.737   |     19.1598   |            4.57719 |
| district_n_capture_sites          |     5.1     |      1        |            4.1     |
| mean_buf_500m_forest_edge_density |     8.80191 |      5.46377  |            3.33813 |
| district_elevation_mean_m         |    46.7289  |     50        |           -3.2711  |
| mean_buf_500m_urban_pct           |     5.42959 |      2.74545  |            2.68414 |
| mean_elevation_m                  |    46.7289  |     49.3333   |           -2.60444 |
| district_forest_n_patches         |     2.7     |      0.375    |            2.325   |

#### District profile (top 15)
| district   |   n_captures |   district_area_km2 |   district_n_rivers |   district_river_length_m |   district_forest_pct |   district_farm_pct |   district_urban_pct |   district_water_pct |   district_forest_n_patches |   district_forest_edge_density |   district_forest_lpi |   district_elevation_mean_m |   district_building_density_proxy |   district_n_capture_sites |   mean_dist_water_m |   mean_dist_forest_m |   mean_dist_farm_m |   mean_ndvi |   mean_elevation_m |   mean_habitat_suitability |   mean_buf_500m_forest_pct |   mean_buf_500m_farm_pct |   mean_buf_500m_urban_pct |   mean_buf_500m_water_pct |   mean_buf_500m_shannon |   mean_buf_500m_forest_edge_density |   mean_buf_1000m_farm_pct |   mean_buf_1000m_urban_pct |   mean_buf_1000m_forest_pct |   capture_share |   rank |
|:-----------|-------------:|--------------------:|--------------------:|--------------------------:|----------------------:|--------------------:|---------------------:|---------------------:|----------------------------:|-------------------------------:|----------------------:|----------------------------:|----------------------------------:|---------------------------:|--------------------:|---------------------:|-------------------:|------------:|-------------------:|---------------------------:|---------------------------:|-------------------------:|--------------------------:|--------------------------:|------------------------:|------------------------------------:|--------------------------:|---------------------------:|----------------------------:|----------------:|-------:|
| 沢野         |           66 |            8.90339  |                  70 |                 14172.2   |            0.473105   |            15.4333  |            10.4101   |              3.39864 |                          14 |                      3.56572   |            0.116908   |                     34.5909 |                           3.81877 |                          8 |            293.19   |              441.088 |            23.9291 |   0.320372  |            34.5909 |                   0.755274 |                  1.6782    |                 15.2972  |                  5.74963  |                  3.14191  |                0.86313  |                           12.2122   |                   9.48333 |                   9.33784  |                  0.61029    |       0.0817844 |      1 |
| 尾島         |           63 |           14.8444   |                 112 |                 22831.3   |            0.00335076 |            29.0874  |             6.06456  |              3.29725 |                           1 |                      0.0756459 |            0.00335076 |                     36.2167 |                           4.04193 |                         11 |            240.24   |             2321.67  |           125.734  |   0.180336  |            36.2167 |                   0.699474 |                  0         |                 30.2735  |                  5.34663  |                  2.69266  |                0.564592 |                            0        |                  31.109   |                   5.55156  |                  0.00290734 |       0.0780669 |      2 |
| 生品         |           50 |            1.85017  |                  45 |                  6427.54  |            0.201762   |            52.9213  |             1.04758  |              7.54295 |                           1 |                      2.57094   |            0.201762   |                     52.3333 |                           3.78343 |                          2 |             24.4106 |             1631.87  |             0      |   0.0906723 |            52.3333 |                   0.531674 |                  0         |                 55.3472  |                  7.88359  |                  9.5188   |                0.640883 |                            0        |                  35.9836  |                  14.6009   |                  0          |       0.0619579 |      3 |
| 綿打         |           44 |            8.64516  |                  17 |                  9412.66  |            0          |            21.0668  |             7.27562  |              2.22451 |                           0 |                      0         |            0          |                     51.5227 |                           3.58582 |                          6 |            557.78   |             2133.09  |           311.094  |   0.190771  |            51.5227 |                   0.665172 |                  0         |                 10.4352  |                  4.52821  |                  0.905989 |                0.123132 |                            0        |                  20.7682  |                   4.2049   |                  0          |       0.0545229 |      4 |
| 宝泉         |           40 |           10.0386   |                 148 |                 21805.6   |            0          |            17.944   |            13.5409   |              4.75677 |                           0 |                      0         |            0          |                     42.7    |                           3.7854  |                          9 |            132.388  |             1515.22  |           240.594  |   0.174968  |            42.7    |                   0.707114 |                  0.0498777 |                 20.9466  |                 24.5394   |                  4.53486  |                0.559263 |                            0.508951 |                  25.9074  |                  12.7105   |                  0.0171871  |       0.0495663 |      5 |
| 毛里田        |           38 |            3.87316  |                 146 |                 15825.1   |            2.67689    |            16.7902  |             1.83789  |              9.27189 |                           3 |                      9.88893   |            2.16316    |                     57.0789 |                           2.84006 |                          4 |             93.0452 |              265.614 |           120.012  |   0.175323  |            57.0789 |                   0.794589 |                  8.53333   |                 19.7503  |                  0.832183 |                  6.34052  |                0.981065 |                           32.1593   |                  17.107   |                   1.26809  |                 18.6948     |       0.047088  |      6 |
| 韮川         |           37 |            4.14407  |                  48 |                  9979.33  |            3.65091    |            11.8379  |             3.88018  |              5.11505 |                           6 |                     10.3525    |            1.66943    |                     47.7297 |                           4.34355 |                          4 |            193.566  |             1061.87  |           233.488  |   0.152547  |            47.7297 |                   0.75213  |                  6.38087   |                 18.1536  |                  4.86037  |                  4.31844  |                0.878287 |                           21.0888   |                  20.5309  |                   4.2119   |                 10.4101     |       0.0458488 |      7 |
| 木崎         |           30 |            3.3373   |                   5 |                  1647.88  |            0          |             8.96807 |             1.63467  |              1.01372 |                           0 |                      0         |            0          |                     41.8667 |                           3.89536 |                          4 |            199.508  |             1666.64  |           229.3    |   0.177604  |            41.8667 |                   0.712673 |                  0         |                 16.684   |                  0.217243 |                  3.44766  |                0.607409 |                            0        |                  15.9742  |                   7.85524  |                  0.00020363 |       0.0371747 |      8 |
| 強戸         |           24 |            0.81952  |                  55 |                  6523.16  |            5.65468    |            48.5219  |             0.320411 |             17.7046  |                           2 |                     23.2249    |            5.62071    |                     63.25   |                           3.66068 |                          2 |             75.0858 |              314.385 |            58.4892 |   0.250362  |            63.25   |                   0.798932 |                  6.70111   |                 28.7915  |                  0.338624 |                 13.7291   |                0.818449 |                           22.0499   |                  25.8145  |                   2.32904  |                  2.69294    |       0.0297398 |      9 |
| 細谷町        |           22 |            0.784137 |                  15 |                  2033.47  |            0          |            14.7993  |             0        |              5.67184 |                           0 |                      0         |            0          |                     40      |                           0       |                          1 |             33.0397 |              557.067 |           106.051  |   0.29221   |            40      |                   0.748744 |                  0         |                 14.7993  |                  0        |                  5.67184  |                0.59016  |                            0        |                   7.57134 |                   6.60167  |                  0.139105   |       0.0272615 |     10 |
| 新田中        |           19 |            0.784137 |                   0 |                     0     |            0          |             5.44046 |             0.436941 |              0       |                           0 |                      0         |            0          |                     43      |                           1.27529 |                          1 |            532.607  |              992.294 |            88.1785 |   0.331674  |            43      |                   0.70176  |                  0         |                  5.44046 |                  0.436941 |                  0        |                0.26473  |                            0        |                  13.0312  |                   4.94453  |                  0.0061089  |       0.023544  |     11 |
| 押切町        |           18 |            0.784137 |                   4 |                   710.127 |            0          |             6.3085  |             0        |              1.90501 |                           0 |                      0         |            0          |                     33      |                           0       |                          1 |            473.79   |             2108.83  |           193.032  |   0.183972  |            33      |                   0.689673 |                  0         |                  6.3085  |                  0        |                  1.90501  |                0.541605 |                            0        |                  11.0999  |                   4.6858   |                  0          |       0.0223048 |     12 |
| 藪塚東部       |           16 |            0.784137 |                  12 |                  1775.04  |            0          |            19.3607  |             0.794195 |              4.91551 |                           0 |                      0         |            0          |                     96      |                           6.37644 |                          1 |            138.49   |              565.746 |           134.089  |   0.119177  |            96      |                   0.753186 |                  0         |                 19.3607  |                  0.794195 |                  4.91551  |                0.628394 |                            0        |                  13.3167  |                   0.597294 |                  3.68873    |       0.0198265 |     13 |
| 休泊         |           16 |            1.12952  |                  17 |                  3152.02  |            0          |            37.0084  |             3.06038  |              5.88654 |                           0 |                      0         |            0          |                     27.1875 |                           1.77067 |                          2 |            119.19   |             2414.2   |            49.8297 |   0.142918  |            27.1875 |                   0.717483 |                  0         |                 39.9087  |                  1.2258   |                  3.92466  |                0.363484 |                            0        |                  48.1901  |                   0.508231 |                  0          |       0.0198265 |     14 |
| 新田小        |           15 |            0.784137 |                  41 |                  4548.04  |            0          |            61.8844  |            11.0855   |             13.0396  |                           0 |                      0         |            0          |                     55      |                           5.10115 |                          1 |             24.731  |             1710.69  |             0      |   0.163737  |            55      |                   0.721605 |                  0         |                 61.8844  |                 11.0855   |                 13.0396   |                0.78692  |                            0        |                  43.062   |                  15.2992   |                  0          |       0.0185874 |     15 |

### Highest habitat-suitability capture sites
| district   | address    | capture_date        |     lat |     lon |   dist_water_m |   dist_forest_m |   dist_farm_m |      ndvi |   habitat_suitability |
|:-----------|:-----------|:--------------------|--------:|--------:|---------------:|----------------:|--------------:|----------:|----------------------:|
| 鳥之郷        | 長手町328-1   | 2024-05-24 00:00:00 | 36.3152 | 139.367 |      241.568   |          0      |      516.931  | 0.663026  |              0.896646 |
| 吉沢町        | 吉沢町2451-2  | 2025-05-19 00:00:00 | 36.3509 | 139.368 |      322.763   |          9.0799 |      625.18   | 0.630113  |              0.885998 |
| 吉沢町        | 吉沢町773-5   | 2023-05-29 00:00:00 | 36.3509 | 139.368 |      322.763   |          9.0799 |      625.18   | 0.583183  |              0.87924  |
| 強戸         | 大鷲町187     | 2025-04-28 00:00:00 | 36.3397 | 139.352 |       70.7828  |         67.6609 |      155.971  | 0.324312  |              0.866411 |
| 強戸         | 大鷲町187     | 2024-04-25 00:00:00 | 36.3397 | 139.352 |       70.7828  |         67.6609 |      155.971  | 0.339547  |              0.862948 |
| 上強戸        | 上強戸町1757   | 2023-05-26 00:00:00 | 36.3376 | 139.359 |        3.18924 |        121.356  |       28.5918 | 0.228059  |              0.862723 |
| 上強戸        | 上強戸町1757   | 2022-04-26 00:00:00 | 36.3376 | 139.359 |        3.18924 |        121.356  |       28.5918 | 0.187322  |              0.86039  |
| 菅塩町        | 菅塩町978-1   | 2025-04-25 00:00:00 | 36.348  | 139.34  |       17.7943  |        188.832  |      257.315  | 0.0960521 |              0.855831 |
| 韮川         | 東金井町2311-2 | 2024-05-10 00:00:00 | 36.3171 | 139.388 |       39.4627  |         39.8356 |      367.152  | 0.233599  |              0.855645 |
| 韮川         | 東金井町2311-2 | 2024-05-10 00:00:00 | 36.3171 | 139.388 |       39.4627  |         39.8356 |      367.152  | 0.233599  |              0.855645 |

## 5. Distribution trends (spatial × temporal)

- DBSCAN clusters: **41**

### Yearly capture centroids
|   year |   n |   lat_mean |   lon_mean |   lat_std |   lon_std |
|-------:|----:|-----------:|-----------:|----------:|----------:|
|   2022 |  83 |    36.2874 |    139.338 | 0.0292556 | 0.0351484 |
|   2023 | 189 |    36.2904 |    139.342 | 0.0316681 | 0.0376365 |
|   2024 | 209 |    36.2917 |    139.343 | 0.0327476 | 0.0418526 |
|   2025 | 215 |    36.2892 |    139.333 | 0.0280166 | 0.0425636 |
|   2026 |  32 |    36.273  |    139.364 | 0.0276031 | 0.0408403 |

### Top districts by year
|   year | district   |   captures |
|-------:|:-----------|-----------:|
|   2022 | 尾島         |          8 |
|   2022 | 生品         |          8 |
|   2022 | 毛里田        |          6 |
|   2022 | 由良町        |          6 |
|   2022 | 韮川         |          6 |
|   2023 | 細谷町        |         14 |
|   2023 | 大島町        |         11 |
|   2023 | 吉沢町        |          9 |
|   2023 | 世良田        |          8 |
|   2023 | 押切町        |          8 |
|   2024 | 尾島         |         37 |
|   2024 | 沢野         |         31 |
|   2024 | 毛里田        |         20 |
|   2024 | 綿打         |         19 |
|   2024 | 生品         |         17 |
|   2025 | 宝泉         |         23 |
|   2025 | 生品         |         22 |
|   2025 | 沢野         |         21 |
|   2025 | 綿打         |         19 |
|   2025 | 尾島         |         18 |
|   2026 | 沢野         |         10 |
|   2026 | 押切町        |          8 |
|   2026 | 休泊         |          5 |
|   2026 | 韮川         |          3 |
|   2026 | 生品         |          2 |

### Season × year captures
|   year | season   |   captures |
|-------:|:---------|-----------:|
|   2022 | autumn   |         24 |
|   2022 | spring   |         21 |
|   2022 | summer   |         49 |
|   2022 | winter   |          2 |
|   2023 | autumn   |         49 |
|   2023 | spring   |         43 |
|   2023 | summer   |         89 |
|   2023 | winter   |         25 |
|   2024 | autumn   |         68 |
|   2024 | spring   |         72 |
|   2024 | summer   |         60 |
|   2024 | winter   |         28 |
|   2025 | autumn   |         59 |
|   2025 | spring   |         63 |
|   2025 | summer   |         96 |
|   2025 | winter   |         25 |
|   2026 | spring   |         20 |
|   2026 | winter   |         14 |

### Cluster landscape profiles
|   cluster |   n |   dist_water_m_median |   dist_forest_m_median |   dist_farm_m_median |   ndvi_median |   habitat_suitability_median |   weight_kg_median |
|----------:|----:|----------------------:|-----------------------:|---------------------:|--------------:|-----------------------------:|-------------------:|
|         7 |  41 |              154.355  |              3665.92   |             90.5473  |      0.177132 |                     0.692104 |               6    |
|        34 |  35 |              404.774  |                82.2057 |              0       |      0.384325 |                     0.783057 |               5.7  |
|        35 |  30 |               33.0397 |               557.067  |            106.051   |      0.328999 |                     0.751142 |               6    |
|        23 |  29 |              651.643  |              2199.7    |            469.793   |      0.189088 |                     0.646976 |               5.5  |
|        33 |  26 |               83.7473 |               249.341  |             41.8484  |      0.139934 |                     0.807922 |               6    |
|        20 |  25 |              473.79   |              2108.83   |            193.032   |      0.172736 |                     0.699779 |               5    |
|        38 |  23 |              138.49   |               565.746  |            134.089   |      0.127045 |                     0.73811  |               5    |
|        29 |  23 |              183.862  |              2041.93   |            359.312   |      0.114142 |                     0.71017  |               6    |
|        17 |  23 |               63.3364 |               663.638  |              1.04958 |      0.220472 |                     0.749954 |               6    |
|         6 |  22 |               58.3301 |              1513.17   |             60.1746  |      0.117604 |                     0.703122 |               6    |
|        26 |  20 |              532.607  |               992.294  |             88.1785  |      0.31448  |                     0.698169 |               5.25 |
|         3 |  20 |              147.05   |               649.038  |             83.0722  |      0.3144   |                     0.730825 |               4.75 |
|        31 |  19 |              106.284  |               262.649  |            200.9     |      0.258723 |                     0.776497 |               6    |
|        32 |  18 |               39.4627 |                39.8356 |            367.152   |      0.211208 |                     0.812879 |               7    |
|         1 |  17 |               70.7828 |                67.6609 |            155.971   |      0.29456  |                     0.842663 |               6.5  |

### 2025 mesh rank
|   mesh_key |   captures |
|-----------:|-----------:|
|     4324_4 |         29 |
|     4324_3 |         23 |
|     4323_2 |         20 |
|     4322_2 |         15 |
|     4321_3 |         15 |
|     4323_4 |         14 |
|     4333_2 |         14 |
|     4322_1 |         12 |
|     4324_1 |         10 |
|     4321_2 |         10 |
|     4331_4 |         10 |
|     4222_2 |         10 |
|     4321_4 |          9 |
|     4322_3 |          9 |
|     4221_2 |          9 |

## 6. Landscape drivers of behavior / condition

### Landscape ↔ biometric correlations
| driver              | outcome        |   pearson_r |
|:--------------------|:---------------|------------:|
| dist_water_m        | weight_kg      | -0.0480079  |
| dist_water_m        | body_length_cm | -0.00320956 |
| dist_water_m        | bci_residual   | -0.0738305  |
| dist_forest_m       | weight_kg      | -0.0266621  |
| dist_forest_m       | body_length_cm | -0.024395   |
| dist_forest_m       | bci_residual   | -0.0192704  |
| dist_farm_m         | weight_kg      | -0.0222157  |
| dist_farm_m         | body_length_cm | -0.0555256  |
| dist_farm_m         | bci_residual   |  0.00142604 |
| ndvi                | weight_kg      | -0.0647083  |
| ndvi                | body_length_cm | -0.0717702  |
| ndvi                | bci_residual   | -0.0269704  |
| habitat_suitability | weight_kg      |  0.0664545  |
| habitat_suitability | body_length_cm |  0.132802   |
| habitat_suitability | bci_residual   | -0.0299426  |
| dist_city_center_m  | weight_kg      | -0.0238793  |
| dist_city_center_m  | body_length_cm |  0.0318083  |
| dist_city_center_m  | bci_residual   | -0.0352897  |

### Landscape medians by season
| season   |   n |   dist_water_m_median |   dist_forest_m_median |   dist_farm_m_median |   ndvi_median |   habitat_suitability_median |   dist_city_center_m_median |
|:---------|----:|----------------------:|-----------------------:|---------------------:|--------------:|-----------------------------:|----------------------------:|
| autumn   | 200 |               129.793 |                663.638 |             106.051  |      0.203522 |                     0.710178 |                     4522.48 |
| spring   | 219 |               138.49  |                992.294 |             106.051  |      0.147496 |                     0.746406 |                     5269.76 |
| summer   | 294 |               177.451 |               1096.81  |              86.187  |      0.18328  |                     0.705087 |                     5194.34 |
| winter   |  94 |               134.142 |                905.896 |              84.6296 |      0.158436 |                     0.714681 |                     5108.82 |

### Landscape medians by sex
| sex    |   n |   dist_water_m_median |   dist_forest_m_median |   dist_farm_m_median |   ndvi_median |   habitat_suitability_median |   dist_city_center_m_median |   weight_kg_median |   body_length_cm_median |
|:-------|----:|----------------------:|-----------------------:|---------------------:|--------------:|-----------------------------:|----------------------------:|-------------------:|------------------------:|
| female | 244 |                147.05 |                992.294 |              88.1785 |      0.16422  |                     0.716624 |                     5254.57 |                5.5 |                      80 |
| male   | 545 |                147.05 |                954.115 |              96.4967 |      0.170287 |                     0.716333 |                     4871.22 |                5.5 |                      80 |

### Landscape medians by breeding season
|   breeding_season |   n |   dist_water_m_median |   dist_forest_m_median |   dist_farm_m_median |   ndvi_median |   habitat_suitability_median |   dist_city_center_m_median |   weight_kg_median |   body_length_cm_median |   bci_residual_median |
|------------------:|----:|----------------------:|-----------------------:|---------------------:|--------------:|-----------------------------:|----------------------------:|-------------------:|------------------------:|----------------------:|
|                 0 | 557 |                147.05 |                954.115 |              88.1785 |      0.189427 |                     0.705234 |                     4663.74 |                5.5 |                      80 |            -0.0255064 |
|                 1 | 250 |                138.49 |                992.294 |             106.051  |      0.147345 |                     0.746028 |                     5269.76 |                6   |                      85 |            -0.0198108 |

### Captures by distance-to-water bins
| bin              |   captures |    share |
|:-----------------|-----------:|---------:|
| (-0.001, 100.0]  |        259 | 0.355769 |
| (100.0, 200.0]   |        180 | 0.247253 |
| (200.0, 500.0]   |        206 | 0.282967 |
| (500.0, 1000.0]  |         83 | 0.114011 |
| (1000.0, 5000.0] |          0 | 0        |

### Captures by distance-to-farm bins
| bin             |   captures |     share |
|:----------------|-----------:|----------:|
| (-0.001, 50.0]  |        241 | 0.331044  |
| (50.0, 100.0]   |        136 | 0.186813  |
| (100.0, 200.0]  |        143 | 0.196429  |
| (200.0, 500.0]  |        174 | 0.239011  |
| (500.0, 5000.0] |         34 | 0.0467033 |

## 7. Biological / behavioral structure

- Sex counts: `{'male': 545, 'female': 244, None: 18}`
- Male share: **0.6907477820025348**
- Age-class: `{'adult': 732, 'juvenile': 44, 'subadult': 31}`
- Weight summary: `{'median': 5.5, 'mean': 5.665489467162328, 'std': 2.6300518873398375}`
- Breeding-season share: **0.3097893432465923**

| season   |   median |    mean |   count |
|:---------|---------:|--------:|--------:|
| autumn   |      6   | 6.027   |     200 |
| spring   |      6   | 6.46826 |     219 |
| summer   |      4   | 4.43469 |     294 |
| winter   |      6.5 | 6.87553 |      94 |

## 8. Forecast & operational outlook

- Method: `seasonal_naive_blend_trend`
- High-risk months (historical): **[3, 5, 6, 7, 8, 10]**
- Trend slope used: **0.16581632653061223**

| ds                  |    yhat |   seasonal_naive |   recent_mean_6m |
|:--------------------|--------:|-----------------:|-----------------:|
| 2026-04-01 00:00:00 | 18.3749 |               20 |             14.5 |
| 2026-05-01 00:00:00 | 23.9997 |               28 |             14.5 |
| 2026-06-01 00:00:00 | 28.9246 |               35 |             14.5 |
| 2026-07-01 00:00:00 | 36.6495 |               46 |             14.5 |
| 2026-08-01 00:00:00 | 14.9744 |               15 |             14.5 |
| 2026-09-01 00:00:00 | 14.9992 |               15 |             14.5 |

## 9. Figures

- `outputs/figures/insight_monthly_trend.png`
  ![](..\figures\insight_monthly_trend.png)
- `outputs/figures/insight_seasonal_profile.png`
  ![](..\figures\insight_seasonal_profile.png)
- `outputs/figures/insight_hour_profile.png`
  ![](..\figures\insight_hour_profile.png)
- `outputs/figures/insight_weather_temp.png`
  ![](..\figures\insight_weather_temp.png)
- `outputs/figures/insight_district_rank.png`
  ![](..\figures\insight_district_rank.png)
- `outputs/figures/insight_forecast_outlook.png`
  ![](..\figures\insight_forecast_outlook.png)
- `outputs/figures/insight_dist_water.png`
  ![](..\figures\insight_dist_water.png)
- `outputs/figures/insight_dist_forest.png`
  ![](..\figures\insight_dist_forest.png)
- `outputs/figures/insight_dist_farm.png`
  ![](..\figures\insight_dist_farm.png)
- `outputs/figures/insight_ndvi.png`
  ![](..\figures\insight_ndvi.png)
- `outputs/figures/insight_habitat.png`
  ![](..\figures\insight_habitat.png)
- `outputs/figures/insight_proximity_medians.png`
  ![](..\figures\insight_proximity_medians.png)

## 10. Caveats

1. Weather links are associational (capture effort & detectability can confound).
2. Water/forest/farm distances use OSM geometries; geocode error propagates into spatial metrics.
3. NDVI is Sentinel-2 via Planetary Computer (cloud gaps / max_new_samples limit coverage).
4. Habitat suitability is a transparent heuristic (not a fitted occupancy model).
5. Outlook is a seasonal-naive blend — cross-check `outputs/predictions/monthly_forecast.csv`.
6. District labels are imputed for some fiscal-year sheets; interpret ranks with coverage bias.
7. Many Japanese addresses geocode to town centroids (Nominatim); spatial precision varies.

---
*raccoon_ds insights · v1.0.0*
