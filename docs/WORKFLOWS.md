# Reproducing the frost workflows

Use the [index](../AGENTS.md) for individual commands, [project context](PROJECT_CONTEXT.md) for the historical decisions and [test cases](../tests/test_workflows.py) for synthetic inputs. Run the modules from this repository's root. Each skill is independently usable within this checkout.

## Set up and verify

Use Python 3.11 or newer in an isolated environment. Python 3.12 was used for the initial checks.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-skills.txt
python -m pytest -q
python -m frost_workflows.events --help
```

On Windows use `.venv\Scripts\Activate.ps1` in PowerShell for activation. The offline suite uses synthetic observations and mocked calls. Legacy tests write temporary demonstration outputs into the checkout. Review changes by file before staging.

Keep local work in an ignored `private/` directory or separate private storage. Use environment variables supplied by the local secret manager. DPIRD_API_KEY is required for WA API calls and EARTHDATA_TOKEN for authenticated ECOSTRESS downloads. Search, local processing and the tests need neither. Never copy secret values, credentials, signed URLs or returned authentication pages into a command example, report or commit.

If Python can reach the search service but GDAL cannot verify the certificate of an image, configure GDAL_CURL_CA_BUNDLE to point to the approved CA bundle before launching Python. Retain TLS verification. If the approved bundle is already configured for Requests on a POSIX host, use `export GDAL_CURL_CA_BUNDLE="$REQUESTS_CA_BUNDLE"` after confirming the variable points to a readable file.

## Data conventions

- Bounds are WGS84 west, south, east, north. Use the exact polygon for statistics. All coordinates, dates and codes in command examples are illustrations. Replace SCENE and station placeholders and use separate output directories per acquisition.
- Preserve UTC timestamps with offsets and local AWST alongside them. Use the local morning date as the event key. Check DPIRD's reporting interval and minimum timestamp. The daily minimum can fall outside the night of interest. Hourly rows are labelled by period end. Request padding days and inspect missing hours.
- Use single-band georeferenced rasters with explicit nodata. Outputs are floating point with NaN for missing data. Zero can be a valid measurement. Use the thermal grid for direct comparisons. Keep native resolution and target resolution in the run record. A 36 or 72 m management grid requires an explicit origin and cannot add detail to a coarser observation.
- A pass can include multiple granules. Keep the catalogue, selected processing version, orbit, tiles, acquisition times and rejection reasons. Select one independent observation per event before modelling.

## Run order and hand-offs

1. [Prepare the study area](../.agents/skills/farm-geospatial-preparation/SKILL.md). Inspect layer names and polygon order. Keep a separate complete buffered metric DEM. Save the intended thermal template and an independently masked 10 m UTM grid for Sentinel-2. A template's finite values define the study mask for Sentinel processing. Use an elevation surface for this purpose so cloud gaps in one scene do not become permanent exclusions.
2. [Screen station data](../.agents/skills/dpird-weather/SKILL.md). Save daily.csv and check hourly.csv around candidate minima. Preserve all reporting stations and count nights with inadequate evidence. Build the regional candidate list before looking at satellite results.
3. [Search ECOSTRESS](../.agents/skills/ecostress-acquisition/SKILL.md) and [match local nights](../.agents/skills/satellite-event-matching/SKILL.md). Search a padded UTC window. Use the search CSV for matching and its assets JSON for fetch. Verify each matched pass's orbit and tile coverage. Retain unmatched mornings. Fetch and screen selected scenes. Use a consistent annual crop mask and report both whole-area and crop-only coverage.
4. [Prepare vegetation context](../.agents/skills/sentinel2-imagery/SKILL.md). Document the lag and usable area for each chosen date. Save unadjusted targets before adding the NDVI requirement. Use the same observed pixels to compare adjusted and unadjusted correlations. Keep a wider sample separately to quantify selection effects.
5. [Derive terrain predictors](../.agents/skills/terrain-analysis/SKILL.md) before clipping the DEM. Compare alignments visually and numerically. Apply the identical template, crop mask and exclusions to each feature. The example below assumes a single-property polygon file and a thermal grid covering the full site.
6. [Compare models](../.agents/skills/spatial-model-validation/SKILL.md) using the event table and predeclared features. [Himawari](../.agents/skills/himawari-acquisition/SKILL.md) is optional regional context. Its night summary uses the preceding evening date.

### Example preparation for one event

```sh
python -m frost_workflows.terrain private/dem_buffered.tif private/terrain --radius 1000
python -m frost_workflows.geo private/terrain/Elevation_m.tif private/crop.gpkg private/elev.tif --like private/thermal_grid.tif --method average
python -m frost_workflows.geo private/terrain/Slope_pct.tif private/crop.gpkg private/slope.tif --like private/elev.tif --method average
python -m frost_workflows.geo private/screen/screened_C.tif private/crop.gpkg private/lst_a.tif --like private/elev.tif --method nearest
python -m frost_workflows.sentinel aggregate private/s2 private/elev.tif private/ndvi_a.tif --min-valid 0.8
```

Repeat event-specific processing for each morning. A grid supplied with --like determines alignment only in the geo module. Apply the correct polygon for each season. If the thermal template spans less than the study area, use a covering mosaic or explicitly report absent cells. A valid fraction calculated only on the overlapping portion can overstate coverage.

### Event table and output

Create a private events.csv with paths relative to the repository root or absolute local paths. Use unique morning labels. Omit the ndvi column for an unadjusted analysis. Never mix adjusted and unadjusted nights in one model.

```csv
event,target,ndvi
2024-09-10,private/lst_a.tif,private/ndvi_a.tif
2024-09-14,private/lst_b.tif,private/ndvi_b.tif
```

```sh
python -m frost_workflows.validate private/events.csv private/scores.csv --feature elev=private/elev.tif --feature slope=private/slope.tif --alpha 0.1
```

Use elev_rho in the same output as the single-feature reference. This ensures it uses the same cells as held_out_r. A separately fitted elevation-only run may retain extra cells. The historical seven features were Elevation_m, HAND_25ha_m, Valley_depth_m, Upslope_ha, Slope_pct, Enclosure_pct and Pooling_index. Replace the two-feature example with those seven aligned layers to reproduce the feature set. HAND at 10 and 50 ha provided sensitivity checks.

| Output | Interpretation |
|---|---|
| available | All matched cells for each event |
| common | Intersection of matched cells across all events in this run. Run the pre-dawn subset separately to recompute its intersection |
| n, eligible, coverage | Matched count, finite predictor count and their ratio. This differs from initial polygon coverage |
| NAME_rho | Spearman association after optional within-event linear residualisation of ranked target and ranked predictor against ranked NDVI |
| NAME_gap | Raw median target in lower minus upper predictor quartiles. Includes ties and stays blank for coincident cuts |
| held_out_r | Correlation against the omitted event using a model trained on the other events, weighted equally by event |

A common-mask warning leaves available rows only. Report that limitation. The minimum of two events is a computational check. It cannot establish reliability. Review sign reversals, pre-dawn performance and per-night differences, and repeat on unseen years and locations. Site selection, tile mosaicking, cloud-edge review, annual crop classification and field validation require separate decisions.

## Private run record

Copy [the run template](RUN_TEMPLATE.md) into the private run directory. Save the exact command options without credentials, the Git revision, environment versions and input checksums. Keep raw inputs unchanged. Record why any date was dropped, including outages and collection gaps. Summarise only non-identifying decisions in the project context.
