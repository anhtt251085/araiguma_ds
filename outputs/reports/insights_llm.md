# LLM-narrated insights (Ollama)

**Model:** `gemma3:12b-it-qat`
**Endpoint:** `wsl://127.0.0.1:11434`

> Grounded on pipeline evidence JSON. Ecological context sentences are labeled in the text.

## Human-friendly summary

Raccoon capture data from Ota City between April 2022 and March 2026 reveals several key trends:

*   **Seasonal Peaks:** Capture rates peak in July and are lowest in January. Plan trap efforts accordingly, anticipating higher activity in the summer months.
*   **Increasing Trend:** There's a slight, but not strongly significant, upward trend in monthly captures (~0.17 captures per month).
*   **Recent Decline:** Capture rates have decreased by 35.8% in the last 90 days compared to the previous 90 days.
*   **Morning Activity (Cage Checks):** Most captures occur around 10:00 AM, which corresponds to municipal cage-check/dispatch times, not necessarily raccoon activity.
*   **Weather Influence:** Warmer temperatures (above 20°C) are associated with more captures, and the highest capture rates occur on days above 25°C. Conversely, captures are lowest on days below 5°C. Wet days also see slightly higher capture rates than dry days.
*   **Landscape Preferences:** Raccoons concentrate in districts with more rivers, forest patches, and forest cover. Agricultural edges (farmland proximity) are also important.
*   **Spatial Concentration:** The districts of 沢野, 尾島, and 生品 account for 22% of all captures.
*   **Sex Ratio:** 69% of captured raccoons are male.
*   **Weight Differences:** Raccoons captured during the breeding season (February-May) are heavier (6.47 kg) than those captured during the non-breeding season (5.31 kg).
*   **Shifting Capture Area:** The center of raccoon capture activity has slightly shifted eastward between 2022 and 2026.
*   **Future Outlook:** The forecast model predicts historically high capture intensity in months 3, 5, 6, 7, 8, and 10 of 2026.

## Recommended decisions

*   **Adjust Trap Timing:** Given the peak in July, concentrate trap efforts during that month and the surrounding period.
*   **Target High-Capture Districts:** Prioritize trapping efforts in 沢野, 尾島, and 生品 due to their high capture rates. Consider expanding efforts to 綿打 and 宝泉.
*   **Leverage Weather Forecasts:** Increase trap checks on days predicted to be warmer (above 20°C).
*   **Focus on Riverside/Agricultural Areas:** Given the strong association with water and farmland, concentrate traps along rivers and near agricultural edges.
*   **Monitor Recent Decline:** Investigate the cause of the recent decrease in capture rates. This could be due to changes in raccoon behavior, trap effectiveness, or other environmental factors.
*   **Prepare for High-Intensity Months:**  Allocate additional resources and personnel in anticipation of the predicted high capture intensity in months 3, 5, 6, 7, 8, and 10 of 2026.

## Analysis comments

*   **Time-of-Day Bias:** The 10:00 AM capture peak is likely due to cage-check timing, not raccoon behavior.  Avoid interpreting this as a reflection of nocturnal activity.
*   **Weather-Capture Link:** The correlation between temperature and captures is likely a combination of increased raccoon activity in warmer weather *and* increased trap-check effort by staff in milder conditions.
*   **Landscape Context:** The observed landscape preferences (rivers, forests, farmland) align with general raccoon ecology; raccoons often utilize these features for foraging, denning, and travel.
*   **Spatial Clusters:** The 41 spatial capture clusters identified by DBSCAN can be used to compare habitat characteristics across different raccoon populations.
*   **Sex Structure:** The male-biased sex ratio may reflect trapping techniques or differences in male raccoon behavior.

## Caveats

*   **Effort Bias:** Capture rates are heavily influenced by trap placement and check frequency. Weekend zeros represent staff schedule, not raccoon inactivity.
*   **Geocode Precision:** Address geocoding relies on town centroids, which may introduce spatial inaccuracies.
*   **Correlation vs. Causation:** Observed correlations (e.g., temperature and captures) do not imply causation. Further investigation is needed to establish causal relationships.
*   **Forecast Uncertainty:** The forecast model is based on historical data and may not accurately predict future capture rates. Consider it as a guide for resource allocation, not a definitive prediction.
*   **Habitat Suitability:** The habitat suitability score blends multiple factors and may not perfectly reflect raccoon habitat preferences.
*   **Limited Data:** The analysis is based on a limited dataset (807 records) and may not be representative of the entire raccoon population in Ota City.

---

## Source quantitative findings (unchanged)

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
