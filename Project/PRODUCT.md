# Urban surface spectral profile · Poland

## Question and user

How do vegetation, built-up and open-water signals differ across nine Polish urban cores, and how did each core change between the summers of 2020 and 2025? An urban planner can check the evidence behind a difference before commissioning a detailed land-cover study.

## Inputs and calculation

Each [city centre](config/cities.json) defines a fixed 0.08° × 0.06° WGS84 box. Samples describe the urban cores only. Their physical areas vary with latitude. Use one full-coverage Sentinel-2 L2A scene per city and summer. The shared window selected from the 2020–2025 inventories runs from **9 June through 24 July**. Kraków's comparison uses [28 June 2020](https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/S2A_T34UDA_20200628T094036_L2A) and [12 June 2025](https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/S2C_T34UDA_20250612T094050_L2A).

Calibrate blue, green, red, NIR, SWIR1 and SWIR2 once. Screen the native observations with SCL and align them to a city-specific 20 m EPSG:32634 grid. Calculate unitless normalized differences for each valid pixel.

| Index | Formula | Interpretation |
| --- | --- | --- |
| NDVI | (NIR − red) / (NIR + red) | Vegetation signal |
| NDBI | (SWIR1 − NIR) / (SWIR1 + NIR) | Candidate built-up signal, also sensitive to bare soil |
| MNDWI | (green − SWIR1) / (green + SWIR1) | Open-water signal |

Exclude denominators with absolute value ≤ 0.000001. Treat missing values as unknown. Compare years only where both index rasters are finite on the same grid.

## First result

The table gives 2025 means and the mean of pixelwise NDVI differences between 2025 and 2020. A paired difference can differ from subtracting two whole-scene means.

| Urban core | 2025 date | Valid | NDVI | NDBI | MNDWI | Δ NDVI | Paired pixels |
|---|---|---:|---:|---:|---:|---:|---:|
| Warszawa | Jul 02 | 99.75% | 0.404 | −0.088 | −0.340 | +0.012 | 90,913 |
| Kraków | Jun 12 | 99.61% | 0.492 | −0.164 | −0.345 | +0.035 | 94,916 |
| Wrocław | Jun 30 | 98.77% | 0.437 | −0.113 | −0.356 | +0.025 | 91,924 |
| Łódź | Jun 15 | 99.77% | 0.452 | −0.117 | −0.359 | −0.004 | 91,828 |
| Poznań | Jun 13 | 97.47% | 0.485 | −0.158 | −0.346 | +0.019 | 88,423 |
| Gdańsk | Jun 13 | 99.77% | 0.480 | −0.169 | −0.332 | −0.012 | 86,448 |
| Szczecin | Jul 01 | 99.24% | 0.434 | −0.088 | −0.376 | +0.018 | 88,146 |
| Lublin | Jul 01 | 99.73% | 0.532 | −0.169 | −0.396 | −0.008 | 92,826 |
| Rzeszów | Jul 07 | 99.86% | 0.478 | −0.114 | −0.394 | +0.006 | 93,909 |

[Full results and pixel denominators](snapshot/observations.csv) · [QC evidence](snapshot/report.html) · [Run instructions](README.md)

Kraków's matched-date NDVI increased by 0.035. The original Lab 10 scenes showed a decrease in their separate means. This sensitivity to acquisition date is a reason to check spectral profiles and local conditions before attributing differences to development. No index here measures a land-cover percentage.

## Update and quality rules

The operator runs the summer update for June–August acquisitions. Publish a new annual value after coverage, calibration, grid and scientific checks pass. An unavailable update leaves the last accepted date and age visible. The 2022 legacy source is explicitly marked.

Reject disabled screening and coverage below 80%. Hold an index assessment for review when over 2% of its finite values are outside ±1 or it has no finite observations. Hold comparisons that exceed 45 days of seasonal separation. Inspect SCL classes, masks and calibration, then select a cleaner candidate. For Wrocław on 1 June 2022, 74,643 of 93,589 AOI pixels passed the SCL class test. Only 71,897 (76.82%) passed the complete input check. The dashboard withholds this attempt from rankings and trends.
