---
name: sentinel2-imagery
description: "Find Sentinel-2 L2A imagery, mask cloud and shadow, compute NDVI and aggregate valid observations onto the thermal grid."
---

# Sentinel-2 vegetation context

1. Select by actual polygon coverage. Replace SCENE with an Earth Search ID and use a separate directory per date. The finite cells of the 10 m north-up template define the study area in the scene UTM CRS. Mosaic split tiles separately if necessary.
2. Read red, near infrared and SCL. Inspect scale and whether the provider has already applied the reflectance offset. Stop on ambiguity. Retain SCL vegetation and bare ground (4, 5), erode four 10 m cells by default and inspect valid.tif. Tile cloud percentage alone can mislead.
3. For the historical comparison, rank scenes within 17 days by increasing absolute day gap plus 40 times the missing area fraction. Record acquisition date, direction and coverage. For predictive work restrict to earlier imagery to avoid leaking later crop responses.
4. Aggregate NDVI and the coverage mask separately. The default requires 80% valid within the contributing footprint. Inspect boundary cells and differences in land cover. Use prior cropping records for crop-only analysis. NDVI alone cannot diagnose frost.

## Example from the repository root

```sh
python -m frost_workflows.sentinel search --bbox 116 -34 117 -33 --start 2024-09-01T00:00:00Z --end 2024-10-08T00:00:00Z --out private/s2.csv
python -m frost_workflows.sentinel ndvi private/s2.assets.json SCENE private/utm10.tif private/s2 --margin 4
python -m frost_workflows.sentinel aggregate private/s2 private/elev.tif private/ndvi.tif --min-valid 0.8
```

Use the [runbook](../../../docs/WORKFLOWS.md) for setup and data conventions. See the [implementation](../../../frost_workflows/sentinel.py), [offline tests](../../../tests/test_workflows.py) and [Earth Search catalogue](https://earth-search.aws.element84.com/v1/).
