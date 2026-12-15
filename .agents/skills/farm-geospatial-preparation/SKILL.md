---
name: farm-geospatial-preparation
description: "Prepare a polygon mask, projected analysis grid or matching raster stack for farm-scale spatial work."
---

# Farm boundaries and raster alignment

1. Identify the property and layer explicitly. A search rectangle only identifies candidate imagery. Inspect features before using the union default. For a single KML polygon use --index with its zero-based position. Preserve holes and reject invalid geometry.
2. Confirm source CRS, vertical units, nodata and intended origin. Use projected metres. EPSG:7850 and 72 m are examples for WA. For satellite comparison keep the original thermal grid with --like. Use a separate, complete buffered rectangle for terrain derivation.
3. Use nearest for categorical labels, average for continuous aggregation and bilinear only when interpolating a continuous surface. Screen quality flags first. Averaging honours finite source cells, so quantify coverage separately.
4. Compare polygon hectares, centre-cell counts and finite cells. Check CRS, affine transform and dimensions with geo.raster. Investigate slivers, holes, origin shifts and unexpected coverage losses before combining layers.

## Example from the repository root

```sh
python -m frost_workflows.geo private/dem.tif private/fields.gpkg private/elev.tif --layer paddocks --resolution 72 --crs EPSG:7850 --origin 0 0 --method average
python -m frost_workflows.geo private/classes.tif private/fields.gpkg private/classes_grid.tif --layer paddocks --like private/elev.tif --method nearest
```

Use the [runbook](../../../docs/WORKFLOWS.md) for setup and data conventions. See the [implementation](../../../frost_workflows/geo.py), [offline tests](../../../tests/test_workflows.py) and [Rasterio reprojection](https://rasterio.readthedocs.io/en/stable/topics/reproject.html).
