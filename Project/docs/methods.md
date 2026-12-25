# Methods and audit trail

## What the archive contains

The first release includes 54 city-summers, the four reference acquisitions from the [Lab 10 brief](../../Labs/Lab10/PRODUCT.md) and one deliberately retained low-coverage attempt. The lock lists collection, item ID, date, city, tile cloud estimate, role and seven SHA-256 subset hashes per scene. Inventory selection is separate from replay of this fixed list.

The input is modified Copernicus Sentinel-2 data (2020–2025) accessed via [Earth Search](https://earth-search.aws.element84.com/v1). The locator uses the simplified Poland outline from [Natural Earth 1:50m country boundaries](https://www.naturalearthdata.com/downloads/50m-cultural-vectors/50m-admin-0-countries-2/). The app needs no remote map tiles.

## Selection

Before processing a summer, search for items whose footprint contains the complete rectangle. Confirm the full native window fits on every required asset. If the primary collection has no covering scene, search the legacy collection. For the initial release this was necessary in all nine cities in 2022.

Discovery screened 1,874 full-footprint SCL windows. Day zero is 1 June. For every possible start from 0 to 46, consider dates through start + 45 inclusive. Within each city-year choose the highest clear fraction at or above 0.80, breaking ties by earlier date and then lexicographic item ID. Maximize the number of eligible city-years, then the sum of clear fractions, then prefer the earliest window. Offset 8 won. The four reference cases are assessed separately. The original Kraków and Rzeszów 2020 acquisitions were 52 days apart, which fails the seasonal comparison rule even though both scenes are clear.

The first selection uses the **SCL estimate**. During discovery and updates, if the full checks reject a scene or flag it for review, the pipeline tries the next eligible scene for that city and summer. It keeps the same seasonal window and ranking rules, stopping at the first accepted scene or when candidates run out. The QC centre retains the unsuccessful attempts. Technical failures still block publication. A pinned rebuild uses only the locked scenes.

## Reusing the labs

- Lab 08 supplies the optical contract. The extension receives calibrated arrays and the validity mask. The clear layer serves as the primary output so a zero denominator in one index does not erase another index. The course code provides the normalized difference function, array validation, grid warping, polygon transformation, subset planner and range cache.
- The Lab 09 approach freezes the execution environment in a digest-pinned Python image, fixes dependencies and verifies raster checksums. The repository root is the build context with a Dockerfile-specific allowlist. The shared course package remains untouched.
- The project owns the multi-date inventory and SQLite catalogue. This supports a fixed target across UTM zones and a separate legacy adapter without relabelling legacy scenes as Collection 1. Lab 11 and the Lake Erie example inform the expected-observation table, attempt evidence, periodic SQL and replay.

## Calibration and masks

Each native crop retains its data type, nodata and effective calibration. Collection 1 requires agreement between STAC and COG scale and offset. For legacy data require the explicit `earthsearch:boa_offset_applied=true` flag. Apply scale 0.0001 and zero additional offset. Record the original declaration, effective values and COG header. An identity header is allowed on the legacy route. Ambiguous metadata leads to review. The [provider issue about offsets](https://github.com/Element84/earth-search/issues/71) explains why reapplying a declared offset can distort an entire time series. Legacy calibration still depends on the accuracy of source metadata.

Reproject SCL by nearest neighbour. Keep vegetation (4), nonvegetated ground (5) and water (6). Mask native invalid inputs before area-averaging reflectance. Require at least 0.999 source coverage in each band and a clear target class. Use pixel centres inside the box as the denominator. The area represented by a 20 m projected grid cell is 400 m². A single projected grid simplifies pixel matching, with some additional distortion in western Poland.

The validity mask describes six-band availability. Each index can lose further pixels at near-zero denominators. The out-of-range denominator is the finite count of that index. Values outside ±1 remain in the measurements. The visual colour scale saturates at ±1 for indices and ±0.4 for differences. Standard deviation is the population standard deviation. Change distributions use bins of width 0.025 and collect the tails in the end bins. Each preview retains one original sample per 3 × 3 block. Differences use matched sample positions. All reported statistics, counts and histograms use full resolution.

## Satellite display products

Each published observation includes a ZIP with two WebP composites and three indexed PNGs. The composites use verified red, green, blue and near-infrared subsets from the same acquisition as the indices. They share the edges of the EPSG:32634 grid with two 10 m cells along each 20 m edge. The RGB and near-infrared views keep visible cloud context. The spectral indices retain the scientific validity mask. Grey denotes missing pixels. Overview and Change initially show a centre crop. Expand reveals the whole study area.

A fixed reflectance stretch uses 0.012–0.285 for visible bands and 0.01–0.50 for near-infrared, clipped for display and raised to the power 0.70. WebP quality is 85. PNG export decodes these composites. Colourized indices use 81 steps from −1 to +1. The separate pixel inspector still samples every third row and column of the original floating-point array. Archive hashes are checked before serving. Only accepted, selected observations are eligible for scene downloads.

The offline interface bundles Source Serif 4 and Source Sans 3 from Fontsource Variable 5.3.2. The font licence files are included alongside the Latin and Latin Extended subsets in `dashboard/assets/fonts/`.

## Reproduction checks

From the repository's Project directory, build the image and run `docker compose run --rm pipeline rebuild`. Compare the release named by the workspace's `published/current.json` against the [bundled evidence](../snapshot/report.json). Compare input hashes, raster hashes, statistics, paired counts and QC decisions. Run IDs and creation timestamps are generated at publication.

The tested Linux amd64 environment reproduced identical input and output hashes on a fresh acquisition and agreed exactly on all 135 sets of paired statistics. A network-disabled cached rebuild reproduced the same results. The four original reference cases reproduced coverage within 0.005 percentage points and means within 0.0005, the precision of the published Lab 10 table.

The missing-observation replay leaves Kraków 2025 empty, reports 53 accepted observations, keeps the previous accepted date and removes the five affected pairs. It does not update the current pointer. The separate 2026 update test produced 63 accepted city-summers and 189 pairs. The release in Git remains 2020–2025.

## Operator checks

Use the QC centre to inspect the attempt ID. The following query returns the decision, thresholds and private measurement record for one attempt in the workspace catalogue.

```sql
SELECT a.run, a.state, a.reason, a.policy, m.execution, m.result
FROM assessments AS a JOIN measurements AS m USING (attempt)
WHERE a.attempt = :attempt
ORDER BY a.run DESC;
```

Weekly reports look back through the last day of the selected week. Monthly reports count attempts by assessment and reason. Quarterly reports count distinct accepted dates per city. Yearly reports show completeness against expected city-summers. Date intervals are UTC, inclusive at the start and exclusive at the end. Report generation runs after processing and can be requested separately. No background scheduler or outbound notifications are installed.
