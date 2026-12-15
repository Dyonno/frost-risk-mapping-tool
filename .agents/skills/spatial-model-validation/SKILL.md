---
name: spatial-model-validation
description: "Compare aligned terrain predictors with independent event rasters using event-wise rank associations and leave-one-night-out validation."
---

# Validate terrain associations

1. Prepare event,target,ndvi as documented in the runbook. Use independent morning labels, one target raster per night and identical alignment. Freeze a joint finite mask before comparing models. Repeat without NDVI and with the same cells for all nights. Review lost terrain ranges.
2. Read each feature's rho as within-night rank association, adjusted for NDVI ranks if provided. The gap is raw median target in the lower feature quartile minus the upper. For elevation, a negative gap means colder low ground.
3. Each training night contributes equal weight to ridge fitting. held_out_r tests association in the omitted night. The held-out target participates in within-night ranks and optional adjustment, so this evaluates spatial ordering only. Never report absolute temperature accuracy from it.
4. Compare event-wise differences, signs, counts and missing scores against the baseline. Treat constant features or missing common support as limitations. Test across seasons and locations separately before deployment. Avoid pixel-level significance claims and post hoc tuning.

## Example from the repository root

```sh
python -m frost_workflows.validate private/events.csv private/baseline.csv --feature elev=private/elev.tif
python -m frost_workflows.validate private/events.csv private/model.csv --feature elev=private/elev.tif --feature slope=private/slope.tif --alpha 0.1
```

Use the [runbook](../../../docs/WORKFLOWS.md) for setup and data conventions. See the [implementation](../../../frost_workflows/validate.py), [offline tests](../../../tests/test_workflows.py) and [SciPy rank handling](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.rankdata.html).
