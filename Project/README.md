# Urban Atlas · Sentinel-2 over nine Polish cities

Explore 54 accepted urban-core observations from 2020–2025. Compare NDVI, NDBI and MNDWI, inspect reflectance and cloud masks, or review the evidence for a specific acquisition.

## Run locally

Use Docker Desktop with Linux containers (tested on Windows, Linux amd64). Keep this repository intact. The build copies the unchanged EO Processing 1.4.0 package from the sibling Labs directory. No local Python, API token, external database or map service is required.

```powershell
Set-Location Project
docker compose up --build -d
```

Open [localhost:8050](http://localhost:8050). The first build needs internet access to install the pinned environment. The bundled snapshot works offline after that. Stop with `docker compose down`.

**Storage.** The default workspace is `D:/Automated_Workflows`. Docker image layers use Docker's configured storage. To change the workspace, define an absolute `URBAN_DATA` in a local `.env` before starting Compose. On Linux or macOS use a native path such as `URBAN_DATA=/home/user/urban-data`. The app reads that mount in read-only mode. Processing writes to it. Run one pipeline command at a time.

## Satellite viewer and downloads

Choose a city in **Overview** or a summer in **Maps**. Drag the divider to compare the acquisition with NDVI, NDBI or MNDWI. Select the image labels to isolate a layer. **Split** restores the divider and **Expand** reveals the full extent. Keyboard users can focus the divider and use arrows, Home and End. Escape closes the expanded view. **Infrared** maps near-infrared, red and green to the display channels, so healthy vegetation often appears red. **Change** also compares two acquisition dates directly.

The bundled release includes all 54 accepted city-years. No extra satellite downloads, API keys or tile services are required for browsing or PNG export.

| Download | Contents | Availability |
| --- | --- | --- |
| Download scene | Natural colour and infrared PNGs on the 10 m grid, plus the active colourized index PNG on the 20 m grid | Offline snapshot and local releases |
| GeoTIFF | Five georeferenced layers with full precision, including three indices, SCL and the validity mask | After a local rebuild, with a matching verified raster and receipt |
| Compare CSV | Selected cities in the displayed order, scene IDs, coverage, index means, medians, standard deviations, counts and six reflectance means | Offline snapshot and local releases |
| QC centre | HTML report, JSON evidence and the full observation CSV | Offline snapshot and local releases |

PNG files are display products. Use the GeoTIFF for spatial calculations. The browser controls where exported files are saved. To keep them on D:, select a D: folder in browser download preferences. The processing workspace configuration applies separately.

## Reproduce, check and update

Run these commands from this directory. The web service reads one verified release at startup. Restart it after publishing to see a new release.

| Command | Result |
| --- | --- |
| `docker compose run --rm pipeline test` | Run the automated suite, including reference scenes and offline Dash views |
| `docker compose run --rm pipeline rebuild` | Reproduce the pinned 59 attempts and 135 paired comparisons from the public archive or verified cache |
| `docker compose run --rm pipeline qc --date 2025-08-31` | Regenerate weekly, monthly, quarterly and annual QC for the periods containing this UTC date |
| `docker compose run --rm pipeline replay --city Kraków --year 2025` | Withhold one observation in a separate report without changing the displayed release |
| `docker compose run --rm pipeline update --year 2026` | Search an additional summer in the existing seasonal window. A first update also restores the baseline rasters if needed |
| `docker compose run --rm pipeline discover` | Re-select the 2020–2025 baseline from the summer inventories. A fresh workspace downloads all candidate classification windows |
| `docker compose restart web` | Load the most recent published revision |

A baseline rebuild or discovery sets the active release back to 2020–2025. Earlier releases remain in the workspace. Use an empty workspace for an independent reproduction. Rerun a failed command to reuse completed, verified windows. A technical failure exits with a nonzero status and retains the previous release. A rejected scientific observation is a valid pipeline outcome.

## Files and evidence

- [Scientific brief and measured results](PRODUCT.md) and [implementation notes](docs/methods.md)
- [Pinned scenes and input checksums](config/scenes.lock.json), [QC thresholds](config/qc.json) and [city centres](config/cities.json)
- [Observation table](snapshot/observations.csv), [QC report](snapshot/report.html) and [machine-readable evidence](snapshot/report.json)

The workspace contains STAC items in `stac/`, small native windows and receipts in `inputs/`, intermediate inventories in `cache/`, and the SQLite history in `catalogue/urban.sqlite`. Each directory under `rasters/` contains a full-resolution five-layer GeoTIFF and measurement receipt. The band order is NDVI, NDBI, MNDWI, SCL, validity. Each `published/<run>/` contains the JSON, HTML, CSV, preview arrays, per-scene image archives and SHA-256 manifest. The active pointer is `published/current.json`. Summary reports and failure notices are in `reports/`. Before the first rebuild, offline QC and replay write standalone reports under `reports/snapshot-qc` and `reports/snapshot-replay`.

To change QC thresholds, edit the configuration, rebuild the image with `docker compose build web`, run `pipeline qc` through Compose and recreate the web service with `docker compose up -d`. Reassessment uses stored measurements. A policy change requires an initial local rebuild. Changing the seasonal window also warrants a fresh discovery to optimize the chosen dates.

## Scientific conclusions

In 2025 I found the highest mean NDVI in Lublin (0.532) and the lowest in Warszawa (0.404). The images were taken just one day apart. The SCL mask classified 63% of pixels in Lublin as vegetation, compared with 42% in Warszawa. This helps explain the difference.

Szczecin and Warszawa had the highest mean NDBI in 2025 (both about −0.088). Built-up surfaces and bare soil can both contribute to this signal.

Gdańsk had a higher mean MNDWI than Lublin (−0.332 vs −0.396). Open water may partly explain this, as the mask identified water in 3.5% of pixels in Gdańsk and only 0.1% in Lublin.

On pixels valid in both summers, mean NDVI rose in six of the nine urban cores from 2020 to 2025. Kraków had the largest increase (+0.035). Two summer images alone cannot confirm permanent land-cover change.

## Limitations and uncertainty

In Lab 10, I used July scenes for Kraków and saw a slight drop in NDVI over the same period. The June scenes here gave the opposite result. With one image per summer, rainfall and the stage of plant growth can affect the comparison.

The 0.08° × 0.06° boxes cover only the city centres. A large park or river can influence the average, and a single 20 m pixel can mix trees, roads and roofs.

All nine 2022 scenes came from the fallback collection `sentinel-2-l2a` and passed QC. I relied on the provider’s metadata stating that the reflectance offset was already applied, so I would treat jumps seen only in 2022 with caution.

## Open-house walkthrough

1. On **Overview**, switch among the three indices. Open **Inspect** beside a city to trace a value to the exact scene, grid, SCL counts and calibration.
2. On **Compare**, choose a summer and cities, rank by coverage or index and download the filtered CSV. **Maps** lets you inspect individual sampled pixels with an SCL or validity overlay.
3. On **Trends**, check whether a shift coincides with a band reflectance shift or a legacy collection marker. On **Change**, compare two years on common valid pixels.
4. In **QC centre**, find Wrocław on 1 June 2022. Decide whether to publish it. Compare the masks, inspect the original 52-day pair and expand the missing-observation replay. The evidence explains why an observation may be withheld even when the code ran successfully.

Optional browser regression tests use Node with Playwright available on the module path. Set `CHROME` to an installed Chrome executable and `TEST_OUTPUT` to a writable directory on D:, then run `node tests/browser.cjs` with the baseline dashboard running. The application and Python tests run entirely in Docker.

Run `node tests/indices.cjs` to compare the live charts, rankings and CSV exports with the bundled 2020–2025 results. After a baseline rebuild, `docker compose run --rm --entrypoint python pipeline -m pytest -q -p no:cacheprovider tests/verify_indices.py` also checks the three formulas against the cached bands, maps and paired changes. Both checks expect the baseline release to be active.
