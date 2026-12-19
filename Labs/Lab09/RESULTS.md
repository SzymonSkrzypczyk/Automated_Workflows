# Lab 09 | Kraków, 15 June 2025

I ran EO Processing 1.4.0 twice on `S2C_T34UDA_20250615T095047_L2A` using the supplied Kraków subset (`[19.91, 50.04, 19.94, 50.06]`). I used Python 3.13.13 on Windows and 3.12.16 in the Linux container. Both had Rasterio 1.5.2 and GDAL 3.12.2.

At a threshold of 0, both runs picked up 586 candidate water pixels. I got the same validity and water masks, and the largest absolute difference in MNDWI was 0 across all 11,830 usable pixels. Both passed QC. The [comparison](comparison.json) lists the native attempt first.

## Moving the project

I copied the working directory to `Krakow moved` and renamed the first one to `Krakow-original`. With the old path gone, `status` still reported **`attempt-b0237de3415b4a1784ef3d14b04b7e7c`** as complete. In `container/batch.json`, `project_root` is `..`, so the catalogue resolves to `Krakow moved/container.sqlite`.

SQLite returned `ok` with no foreign key violations. I checked the three raster links and the log in both the copied and regenerated HTML reports. All four opened from the moved directory. I also reran the comparison there, which checked the raster hashes against the original receipts.

## Changing the threshold

I reused the registered inputs in the moved `native.sqlite`. The query returned both attempts as `succeeded` with QC `accepted`.

| MNDWI threshold | Native attempt | Usable pixels | Water pixels | Candidate water area |
|---:|---|---:|---:|---:|
| 0.00 | `attempt-dc09cb96b3f14563bf1d49686a178dea` | 11,830 | 586 | 234,400 m² |
| 0.15 | `attempt-aaa7c2b680334ff0b4b5cdfb20384e6d` | 11,830 | 463 | 185,200 m² |

I compared the two native rasters pixel by pixel. The MNDWI values and validity masks stayed identical. The same 11,830 of 11,926 pixels inside the AOI (99.20%) passed the SCL and denominator checks.

The threshold only comes in after calculating `(green - SWIR1) / (green + SWIR1)`. The 123 pixels with `0 < MNDWI <= 0.15` still have observations, but they no longer count as water. At 20 × 20 m per pixel that accounts for the whole 49,200 m² difference. Both masks come from the same scene, so this tells me how sensitive the estimate is to the cutoff.

## Group handoff | Urban Surface Spectral Profile

I picked the Kraków 2020 vs. 2025 comparison. I copied `PRODUCT.md` and `figures/` from revision `62f3275` into `Urban profile/` and opened all three PNGs through the relative paths in the copied Markdown. They matched the originals byte for byte. A partner still needs to open the copy on another machine and check Figure 1 against the table (mean MNDWI of −0.367 in 2020 and −0.381 in 2025).

For a rerun I'd also take the following files. The published figures and write-up alone don't include the processing environment or catalogue.

- The exact processing scripts at the revision used to make the figures, any custom index plugins and their registration files, and the Python environment lock with NumPy, Rasterio, GDAL, PROJ and Matplotlib versions.
- The closed catalogue with scene IDs, input checksums, batch manifests, attempts and QC results. I'd keep the configs for the Kraków box (`[19.90, 50.03, 19.98, 50.09]`), 20 m EPSG:32634 grid, reflectance calibration, SCL exclusions and shared valid mask.
- The STAC metadata and green, red, NIR, SWIR1 and SCL subsets for `S2A_T34UDA_20200701T095501_L2A` and `S2C_T34UDA_20250702T094650_L2A`. These cover the three indices in Figure 1. I'd keep the index GeoTIFFs, masks and change layers alongside the plots so someone can check individual pixels.

For a large InSAR project I'd keep the georeferenced phase or displacement layers, coherence, validity mask, pair dates, reference point, units and QC report together for viewing. To repeat processing I'd also need the original SLC pairs, orbit files, DEM, any correction grids, processing graph, plugins and matching software versions.
