---
name: ecostress-acquisition
description: "Search NASA CMR for ECOSTRESS tiled land surface temperature, retrieve selected assets and apply version-aware quality checks."
---

# ECOSTRESS thermal imagery

1. Search ECO_L2T_LSTE by version. Check 002 and 003 separately for archive coverage. Retain time, orbit, tile and selected revision. Avoid double-counting reprocessed scenes. Match local nights before downloading.
2. Replace SCENE with one exact ID in both commands. Supply EARTHDATA_TOKEN via the environment for fetch only. For cached files skip fetch and use a shared prefix ending immediately before _LST.tif. Keep each scene's output directory distinct.
3. Require aligned LST, QC, cloud and LST_err. Confirm units and QC definitions for the collection. The default requires clear cloud, low two QC bits 0 or 1 and plausible Kelvin. Repeat with --strict for bits 0. The error raster is retained separately. Review high uncertainty, water, mixed pixels and cloud edges before analysis.
4. Clip screened_C.tif to the polygon on a common grid. Record the valid fraction inside that polygon, not the whole tile. Compare permissive and strict masks. A blank scene is a coverage failure. LST describes the surface at pass time.

## Example from the repository root

```sh
python -m frost_workflows.ecostress search --version 002 --bbox 116 -34 117 -33 --start 2024-09-19T00:00:00Z --end 2024-09-22T00:00:00Z --out private/ec.csv
python -m frost_workflows.ecostress fetch private/ec.assets.json SCENE private/raw
python -m frost_workflows.ecostress screen private/raw/SCENE private/screen
```

Use the [runbook](../../../docs/WORKFLOWS.md) for setup and data conventions. See the [implementation](../../../frost_workflows/ecostress.py), [offline tests](../../../tests/test_workflows.py) and [ECOSTRESS products](https://ecostress.jpl.nasa.gov/data/products).
