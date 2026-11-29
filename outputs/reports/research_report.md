
# Raccoon Capture Spatio-Temporal Analysis (2022–2025)

**Generated:** 2026-09-21T23:46:20
**Config hash:** `c173079eb0667115`
**Dataset fingerprint:** `f6e91ce96f3543d3`
**N records:** 807 (2022–2026)

## 1. Data cleaning summary

```json
{
  "from_enriched":true
}
```

## 2. District summary (preview)

| district   |   n |   mean_length |   mean_weight |   median_weight |   var_weight |   std_weight |   mean_hour |   mean_month |   male_ratio |   female_ratio |   juvenile_ratio |   health_index |
|:-----------|----:|--------------:|--------------:|----------------:|-------------:|-------------:|------------:|-------------:|-------------:|---------------:|-----------------:|---------------:|
| 0          |   1 |       70      |       5       |            5    |   nan        |   nan        |    10       |      7       |     1        |       1e-09    |         0        |      0.0714286 |
| 上強戸        |   4 |       85      |       8.25    |            8    |     1.58333  |     1.25831  |     9.25    |      5.5     |     0.5      |       0.5      |         0        |      0.0970588 |
| 上江田        |   1 |       80      |       7       |            7    |   nan        |   nan        |    16       |     11       |     1        |       1e-09    |         0        |      0.0875    |
| 下浜田町       |   1 |       85      |       7.5     |            7.5  |   nan        |   nan        |    11       |     10       |     1        |       1e-09    |         0        |      0.0882353 |
| 下田島        |  13 |       66.5385 |       3.75385 |            4    |     6.52103  |     2.55363  |    11.2308  |      6.53846 |     0.615385 |       0.384615 |         0.230769 |      0.0564162 |
| 世良田        |  13 |       72.6923 |       5.15385 |            4    |     7.47436  |     2.73393  |     9.84615 |      7.84615 |     0.615385 |       0.384615 |         0        |      0.0708995 |
| 中根町        |   3 |       83.3333 |       8.66667 |            9    |    12.3333   |     3.51188  |    11.6667  |      3.66667 |     0.333333 |       0.666667 |         0        |      0.104     |
| 九合         |  10 |       71.8    |       4.45    |            4.25 |     3.46944  |     1.86264  |    10       |      7       |     0.9      |       0.1      |         0.1      |      0.0619777 |
| 休泊         |  16 |       78.75   |       6.46875 |            5.75 |     7.58229  |     2.7536   |    10.25    |      5.625   |     0.8      |       0.2      |         0        |      0.0821429 |
| 八重笠        |   1 |       90      |      10       |           10    |   nan        |   nan        |    13       |      4       |     0        |       1        |         0        |      0.111111  |
| 内ケ島        |   5 |       57      |       4.5     |            1    |    25.25     |     5.02494  |    12.4     |      4.4     |     0.8      |       0.2      |         0.6      |      0.0789474 |
| 別所町        |   3 |       80      |       7.66667 |            7    |     4.33333  |     2.08167  |     9.66667 |      6       |     0.666667 |       0.333333 |         0        |      0.0958333 |
| 前小屋        |   4 |       78.75   |       5.375   |            5.75 |     0.895833 |     0.946485 |     9       |      9.25    |     0.25     |       0.75     |         0        |      0.068254  |
| 前島町        |   4 |       73.75   |       4       |            3.5  |     2        |     1.41421  |    11.75    |      7.5     |     0.75     |       0.25     |         0        |      0.0542373 |
| 北金井        |   3 |       83.3333 |       6.33333 |            6.5  |     3.08333  |     1.75594  |    12       |      5       |     0.666667 |       0.333333 |         0        |      0.076     |

## 3. Hypothesis tests (FDR-controlled)

| test                   |    statistic |       pvalue |      effect | reject_fdr_05   |
|:-----------------------|-------------:|-------------:|------------:|:----------------|
| ttest_weight_sex       |    -1.18499  | 0.236582     |  -0.0885028 | False           |
| mannwhitney_weight_sex | 64623        | 0.526775     |  -0.0885028 | False           |
| anova_weight_season    |    41.6218   | 5.25641e-25  | nan         | True            |
| kruskal_weight_season  |   114.827    | 1.00289e-24  | nan         | True            |
| chi2_sex_season        |    22.9991   | 4.04004e-05  |   0.0291497 | True            |
| pearson_length_weight  |     0.734558 | 1.00822e-137 |   0.734558  | True            |
| spearman_length_weight |     0.786208 | 1.89202e-170 |   0.786208  | True            |

## 4. Model comparison — regression

| target    | model         |    rmse |      mae |    mape |        r2 |   n_train |   n_test |
|:----------|:--------------|--------:|---------:|--------:|----------:|----------:|---------:|
| weight_kg | ridge         | 1.3908  | 1.17978  | 21.3779 | 0.0268296 |       718 |       89 |
| weight_kg | random_forest | 1.19665 | 0.96259  | 16.4311 | 0.279565  |       718 |       89 |
| weight_kg | xgboost       | 1.21586 | 0.988302 | 16.9669 | 0.256249  |       718 |       89 |
| weight_kg | lightgbm      | 1.23748 | 1.02287  | 17.7072 | 0.229565  |       718 |       89 |
| weight_kg | catboost      | 1.18974 | 0.960816 | 16.561  | 0.287861  |       718 |       89 |

## 5. Model comparison — classification

_none_

## 6. Spatial statistics

- Moran’s I: {'I': 0.11017050246595418, 'p_value': 0.001, 'n': 728}
- Hotspot captures (Gi* > 1.96): 0

## 7. Forecast preview

| ds                  |      yhat |   yhat_lower |   yhat_upper |
|:--------------------|----------:|-------------:|-------------:|
| 2026-02-01 00:00:00 | -510.381  |   -521.756   |    -498.51   |
| 2026-03-01 00:00:00 |  431.269  |    419.314   |     443.217  |
| 2026-04-01 00:00:00 |   92.926  |     81.6754  |     104.809  |
| 2026-05-01 00:00:00 |  -92.0517 |   -103.545   |     -81.1359 |
| 2026-06-01 00:00:00 | -128.322  |   -140.177   |    -116.806  |
| 2026-07-01 00:00:00 |  -76.1145 |    -87.1368  |     -64.4424 |
| 2026-08-01 00:00:00 |   17.1659 |      5.34469 |      29.2799 |
| 2026-09-01 00:00:00 |  120.379  |    108.484   |     131.859  |

## 8. Ecological enrichment schema (current run)

| Layer | Column(s) | Coverage / summary |
|------|-----------|--------------------|
| Waterways (OSM) | `dist_water_m`, `nearest_waterway_*` | median 147 m; ≤200 m: 54% |
| Forest (OSM) | `dist_forest_m`, `nearest_forest_type` | median 992 m; ≤500 m: 27% |
| Farmland (OSM) | `dist_farm_m`, `nearest_farm_type` | median 96 m; ≤100 m: 47% |
| NDVI (Sentinel-2) | `ndvi` | coverage 83%; median 0.17 |
| Habitat score | `habitat_suitability` | median 0.72; mean 0.71; p90 0.81 |

**Habitat formula (heuristic):**  
`0.5 + 0.2·NDVI + 0.15·forest_prox + 0.10·water_prox + 0.05·farm_prox + 0.05·breeding_season` (clipped to [0,1]).

## 9. Pipeline capabilities

- **Source:** Ota City Excel (`太田市` / sheet `アライグマ`, FY 2022–2025).
- **Geocoding:** Google Maps primary, OSM Nominatim backup; queries biased to `太田市, 群馬県`.
- **Map:** `outputs/maps/capture_heatmap.html` — capture / near-water / near-forest / NDVI / habitat heatmaps + OSM overlays.
- **Insights brief:** `outputs/reports/insights_brief.md` (trends, timing, weather, ecology, outlook).
- **Toggles:** `waterways.enabled`, `forest.enabled`, `farmland.enabled`, `ndvi.enabled` in `config.yaml`.

## 10. Research target coverage

See `outputs/tables/target_coverage_matrix.csv` and `outputs/reports/manuscript_methods.md` for the full 15-target matrix (hotspot forecast, habitat RSF, intensity-risk proxy, XAI, GIS layers, DSS).

## 11. Conclusions (template for authors)

1. Capture activity shows measurable seasonal structure; validate against local breeding phenology.
2. Landscape context is farmland- and water-proximate (see §8); prioritize irrigation / field-edge corridors.
3. Fitted habitat RSF complements the heuristic habitat score — prefer RSF probabilities for siting when AUC is adequate.
4. Body-condition residuals differ by sex/season where FDR-significant — interpret with measurement error in mind.
5. Temporal holdout / Prophet backtest metrics are the primary generalization estimate; random CV is secondary.
6. Intensity-risk classifiers predict high-capture days, **not** trap success (no trap-nights in source data).
7. Use Decision Support dashboard + forecast hotspot layer + optimized traps for operational planning.

---
*Reproducible pipeline `raccoon_ds` v1.0.0*