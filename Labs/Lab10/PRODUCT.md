# Urban Surface Spectral Profile (Kraków & Rzeszów)

## Question and user

How do vegetation cover (NDVI), candidate built-up surfaces (NDBI), and open water (MNDWI) compare between large Polish cities (>100k inhabitants), and how did their summer surface profiles shift between 2020 and 2025? I want an urban planning or environmental analyst to see the latest clear-summer snapshot for each city, inspect the 2020–2025 change on pixels valid in both years, and check multi-year band reflectance before treating index differences as land-cover change.

## Inputs and calculation

I compare standardized 0.08° × 0.06° (~5.7 × 6.7 km) urban-core bounding boxes for Kraków (`[19.90, 50.03, 19.98, 50.09]`) and Rzeszów (`[21.96, 50.01, 22.04, 50.07]`) using one clear summer (June–August) Sentinel-2 L2A scene per year from 2020 to 2025. For 2020 vs. 2025 I use `sentinel-2-c1-l2a` scenes `S2A_T34UDA_20200701T095501_L2A` (2020-07-01) and `S2C_T34UDA_20250702T094650_L2A` (2025-07-02) for Kraków, and `S2B_T34UEA_20200822T094034_L2A` (2020-08-22) and `S2A_T34UEA_20250813T094043_L2A` (2025-08-13) for Rzeszów. Because `sentinel-2-c1-l2a` lacks summer 2022 coverage there, 2022 uses `sentinel-2-l2a` (`scale=0.0001`, `offset=0.0` per `earthsearch:boa_offset_applied=True`).

Six bands (`blue`, `green`, `red`, `nir`, `swir16`, `swir22`) are calibrated to surface reflectance, screened with `scl` (excluding classes 0, 1, 2, 3, 7–11), and aligned to a 20 m `EPSG:32634` grid to compute `NDVI = (NIR - Red) / (NIR + Red)`, `NDBI = (SWIR1 - NIR) / (SWIR1 + NIR)`, and `MNDWI = (Green - SWIR1) / (Green + SWIR1)`. Masked pixels and near-zero denominators (`|denom| <= 1e-6`) are `NaN`, and `2025 - 2020` change maps use only pixels valid in both years.

## Output

I publish two 2020 vs. 2025 spatial comparison figures (dimensionless indices on shared color scales, coordinates in km in `EPSG:32634`, masked pixels in grey) and one multi-year line plot of mean calibrated surface reflectance across all six bands:

![Kraków 2020 vs 2025 NDVI, NDBI, and MNDWI comparison](figures/fig1_krakow_indices_2020_2025.png)

![Rzeszów 2020 vs 2025 NDVI, NDBI, and MNDWI comparison](figures/fig2_rzeszow_indices_2020_2025.png)

![Mean Sentinel-2 band surface reflectance across 2020-2025 for Kraków and Rzeszów](figures/fig3_band_reflectance_trends_2020_2025.png)

| City | Date | Valid AOI | Mean NDVI | Mean NDBI | Mean MNDWI |
|---|---|---:|---:|---:|---:|
| Kraków | 2020-07-01 | 99.07% | +0.462 | -0.124 | -0.367 |
| Kraków | 2025-07-02 | 99.49% | +0.452 | -0.104 | -0.381 |
| Rzeszów | 2020-08-22 | 99.51% | +0.480 | -0.081 | -0.422 |
| Rzeszów | 2025-08-13 | 99.61% | +0.521 | -0.152 | -0.394 |

## Update rule

A city updates once per summer when a Sentinel-2 L2A acquisition between June 1 and August 31 covers the full bounding box, passes calibration checks, aligns to the 20 m grid, and passes QC. If a target collection has no summer scene for a year (as happened with `sentinel-2-c1-l2a` in 2022), I mark the gap explicitly and label any fallback source (`*` on Figure 3 for `sentinel-2-l2a`). When a new summer has no passing scene yet, I keep the last accepted summer result visible with its acquisition date and age.

## Quality rule

Comparing cities or years from cloudy, cloud-shadowed, or phenologically mismatched dates mixes atmospheric or seasonal variation with real urban change. I measure `valid_fraction` (clear `scl`-screened pixels over total AOI pixels) and `outside_nominal_range` (fraction of valid pixels outside `[-1, 1]`) for every attempt.

I reject a scene if `valid_fraction < 0.80` or if cloud screening is disabled, and flag it for review if more than 2% of valid pixels fall outside `[-1, 1]` or if compared summer dates are more than 45 days apart. Flagged scenes are held back from cross-city ranking and trend lines while I inspect the validity mask and `scl` class counts and pick a cleaner summer candidate.
