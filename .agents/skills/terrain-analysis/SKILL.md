---
name: terrain-analysis
description: "Derive terrain predictors from a buffered elevation model to test drainage, relative elevation or potential cold-air pooling."
---

# Terrain and drainage diagnostics

1. Require a continuous north-up rectangular metre DEM with elevation in metres. Check source smoothing, interpolation, sinks and artificial drainage. Start with a buffer beyond the largest neighbourhood plus four cells. Expand the domain to test catchment sensitivity.
2. Retain raw elevation. Derivatives use one-cell Gaussian smoothing, priority-flood depression filling and steepest D8 routing with flood parents for flats. Check fill depth, flow crossings and upslope area against known drainage.
3. Compare height above drainage at 10, 25 and 50 ha, local depth below the maximum within a ±750 m square, eight-direction enclosure and a log area-to-slope proxy. HAND uses the filled surface. Edge masking limits neighbourhood artefacts but cannot restore upstream area beyond the DEM.
4. Prepare outputs on one fixed grid after derivation. Aspect is clockwise from north. Transform it to sine and cosine before averaging or modelling. Inspect suspect flats and compare with elevation alone on identical samples. Water flow is only a hypothesis for cold-air movement.

## Example from the repository root

```sh
python -m frost_workflows.terrain private/dem_buffered.tif private/terrain --radius 1000
```

Use the [runbook](../../../docs/WORKFLOWS.md) for setup and data conventions. See the [implementation](../../../frost_workflows/terrain.py), [offline tests](../../../tests/test_workflows.py) and [Geoscience Australia elevation portal](https://elevation.fsdf.org.au/).
