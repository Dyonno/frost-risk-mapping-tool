---
name: himawari-acquisition
description: "Subset a daily TERN Himawari LST file with bounded HTTP range reads for regional cooling context when ordinary subsetting stalls."
---

# Himawari regional cooling, experimental

1. Start with one UTC day and a small bounding box. Use --print-url to inspect catalogue resolution. If auto-discovery fails, supply the exact daily HTTPS fileServer link with --url. Existing root tools cover NCSS and OPeNDAP.
2. Require HTTP 206 with consistent byte ranges, a stable size and a bounded transfer. Stop on ignored ranges or exhausted budget. Check the selected grid centres, 144 ten-minute samples, units, packed scale and missing values. Keep a date-by-date failure log.
3. The subset is NetCDF3 in Kelvin. Read it with scipy.io.netcdf_file. The companion night CSV uses 18:00 to 07:00 AWST inclusive, 79 expected samples and the evening date. Add one day to join morning-labelled events. Use the timestamps themselves for solar windows.
4. Review cloud gaps and time of the last observation before interpreting minima. This coarse regional series cannot resolve paddock variation. Retain TERN and NCRIS attribution and record dataset version and access date.

## Example from the repository root

```sh
python -m frost_workflows.himawari --date 2024-09-01 --bbox 116 -34 116.1 -33.9 --output private/day.nc --max-mib 64
```

Use the [runbook](../../../docs/WORKFLOWS.md) for setup and data conventions. See the [implementation](../../../frost_workflows/himawari.py), [offline tests](../../../tests/test_workflows.py) and [TERN HIM_SUR_LST](https://doi.org/10.25901/1hww-x877).
