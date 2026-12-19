# Lab 9. Water detection in Kraków

I processed the same Sentinel-2 scene from 15 June 2025 twice, first on Windows and then in Docker. I used the supplied green, SWIR1 and SCL bands from `S2C_T34UDA_20250615T095047_L2A` for the area `[19.91, 50.04, 19.94, 50.06]`.

In PowerShell I set `$env:PYTHONPATH` to the supplied `eo-processing` folder so I could run `python -m eo_processing` directly from `Lab09`. I created `native.sqlite`, registered the input files and used `native.json` to generate the batch manifest. I then ran the batch, checked the results with `assess` and generated the HTML report.

I built the Linux image from the EO Processing 1.4.0 starter and ran it offline with the input folder mounted read-only. Windows used Python 3.13.13 and the container used Python 3.12.16. Both had Rasterio 1.5.2 and GDAL 3.12.2.

I repeated the same steps in Docker using `container.sqlite` and `container.json` so the two runs had separate catalogues and output folders. I ran `compare_runs.py` on both folders and saved the output to [comparison.json](comparison.json). With the threshold set to 0, both runs passed QC and classified 586 pixels as water. The validity and water masks matched exactly, and the largest difference in MNDWI across the 11,830 usable pixels was zero.

## Moving the project

I used `Copy-Item -Recurse` to copy the whole project to `Krakow moved`, including both databases and the output folders. Then I used `Rename-Item` to rename the original folder to `Krakow-original` so I could spot any links that still depended on the old path.

From the copy, `status` still showed the same completed Docker attempt, `attempt-b0237de3415b4a1784ef3d14b04b7e7c`. The path in `container/batch.json` explains why. The project root is `..`, one directory above the manifest, so the program now reads `Krakow moved/container.sqlite`.

The database passed the integrity check with no foreign key violations. I regenerated the HTML report and checked the links in both versions. I could open all three GeoTIFFs and the attempt log from either report. I also reran `compare_runs.py` in the copy to verify the raster checksums.

## Raising the MNDWI threshold to 0.15

I used the inputs already registered in the copied `native.sqlite` and saved the new output in `threshold/`. I queried that database for both runs. Each had status `succeeded` and QC outcome `accepted`.

| MNDWI threshold | Native attempt | Usable pixels | Water pixels | Candidate water area |
|---:|---|---:|---:|---:|
| 0.00 | `attempt-dc09cb96b3f14563bf1d49686a178dea` | 11,830 | 586 | 234,400 m² |
| 0.15 | `attempt-aaa7c2b680334ff0b4b5cdfb20384e6d` | 11,830 | 463 | 185,200 m² |

Raising the threshold removed 123 pixels from the water mask. Each pixel covers 20 × 20 m, so the estimated water area dropped by 49,200 m² (4.92 ha).

I checked the index and validity rasters pixel by pixel. Both stayed the same, with 11,830 usable pixels out of 11,926 in the study area (99.20%). The program calculates MNDWI as `(green - SWIR1) / (green + SWIR1)` before applying the cutoff. Pixels with `0 < MNDWI <= 0.15` therefore still have a valid measurement, but only the first run counts them as water.

## Group project

For our Kraków comparison between 2020 and 2025, I copied `PRODUCT.md` and `figures/` into a separate folder called `Urban profile/`. I followed the relative links in the copied file and opened all three figures. Each PNG matched the original byte for byte. I tested this locally. The partner check is still pending.

The copy is enough to read the results. To reproduce Figure 1, I'd also pack the following with it.

- The scripts used to generate the figure, any custom index plugins and their registration files, and the environment file with the exact Python, NumPy, Rasterio, GDAL, PROJ and Matplotlib versions.
- The SQLite catalogue, batch manifests, input checksums, attempt logs and QC reports. The configs need to preserve the Kraków extent (`[19.90, 50.03, 19.98, 50.09]`), 20 m grid in EPSG:32634, reflectance calibration and SCL exclusions.
- The STAC metadata and green, red, NIR, SWIR1 and SCL subsets for `S2A_T34UDA_20200701T095501_L2A` and `S2C_T34UDA_20250702T094650_L2A`. I'd include the index GeoTIFFs, the mask of pixels valid in both years and the change maps so we can check individual values behind the plots.

For a large InSAR archive, I'd keep the georeferenced phase or displacement maps, coherence layer, validity mask and QC report together with the acquisition dates, units and reference point. To rerun the processing I'd also need the original SLC pairs, orbit files, DEM, correction grids, processing graph, plugins and software versions.
