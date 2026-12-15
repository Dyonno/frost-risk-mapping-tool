# Australian frost mapping research

**Decision as of 15 December 2026** — continue field validation and retrospective crop checks. Pause additional satellite model tuning. Use terrain to choose where to inspect and measure. Current evidence cannot support a paddock prescription, a frost probability or a yield-loss estimate.

## Question and evidence

The practical question is whether particular parts of a paddock repeatedly experience damaging cold during vulnerable crop stages. Four separate observations matter.

| Evidence | What it can establish | What remains unknown |
|---|---|---|
| Regional screen temperature | A candidate night and timing | Temperature within a crop |
| Satellite land surface temperature (LST) | Relative surface warmth at acquisition | Overnight minimum and exposure duration |
| Terrain and vegetation | Where to test a mechanism and possible confounding | Crop damage and cause |
| Crop-height records, inspections and harvest maps | A way to test exposure and economic relevance together | Other causes of low yield still need controls |

## Research history and decisions

These are aggregate results from the private project review. Raw observations remain private. They are historical checkpoints, never expected values for a different property or a revised sample.

1. **Terrain screening.** The early drainage outline grew substantially with a 50 m buffer. Its area depended on that choice. Keep it as a field sampling hypothesis. The later terrain comparison tested continuous features and did not validate that outline. Preserve the original fork for comparison. Its south-facing warming assumption is inappropriate for WA winter sun, and a fixed lapse rate can miss inversions.
2. **Imagery.** A small Himawari subset demonstrated frequent regional sampling. ECOSTRESS supplied finer snapshots. Earlier September 2024 trials used a wider extent. One pass recurs in the historical set and counts once. Keep the three October 2026 version 003 scenes separate from version 002. They missed the priority October events. Their mixed correlations cannot validate damage on those nights.
3. **Historical screen.** Across April–November 2020–25, at least one station reached 2 °C or less on 236 candidate nights. There were 48 matched passes, ten with at least 70% usable coverage, four within three hours before sunrise. Only one of those four had a subzero station minimum. Changing station availability and a previous 18:00 local rollover affect selection. Rebuild nights using hourly data and solar times before estimating frequency. Updated counts may differ.
4. **Wind and cloud.** Both negative whole-area historical correlations occurred on the two cloudiest passes. Two observations cannot establish a cause. Station wind is a weak proxy for wind within a crop. Subzero pixels on one suspect pass disappeared with stricter quality screening. Check cloud edges and coverage before interpreting extremes.
5. **Land cover.** Adjusting for NDVI changed paired cropland rank correlations by less than 0.04. Imagery was up to 13 days apart. The static 2021 cropland mask disproportionately removed low ground. On four pre-dawn passes the median adjusted elevation association dropped from about +0.40 to +0.26 when restricted to the same 1,419 cells. Lower terrain was cooler on average across each of those passes, yet the lowest retained pre-dawn crop surface reading was +2.33 °C. Relative cooling alone cannot identify a freezing event.
6. **Terrain comparison.** On ten nights the mean adjusted elevation rank correlation was +0.1833. The seven-feature model averaged +0.1835 when each night was held out in turn and lost to elevation on three of four pre-dawn passes. The 759 cells common to all ten nights answer a different question from the four-night comparison. Preserve both masks and check how much low ground each loses. The current model has shown no useful added predictive value over elevation.

## Next evidence to collect, in order

1. Check cleaned 2026 yield and crop records for 12 and 24–25 October. Confirm susceptibility by crop, variety, sowing date and growth stage. Compare matched areas within a paddock and against seasons without similar exposure. Check waterlogging, soil constraints, management, harvest artefacts and baseline productivity. Record uncertain attribution.
2. Replace the static land-cover mask with annual cropped polygons. Reconstruct station nights, show agreement and gaps, and separate calm radiative conditions from windy events where evidence permits. Keep days with no imagery in the denominator.
3. Place paired, time-synchronised loggers across ridges, slopes, hollows, drainage outlets and suspected exceptions. Record height, shielding and calibration. Include a reference and independent locations. Inspect crops after suspected events and retain negative observations.
4. Reopen modelling when independent observations can test minima, time below a specified threshold and observed damage. Predefine a meaningful improvement for management. Hold out locations and seasons as well as nights. Retain the simplest adequate model if a more complex one cannot improve on it.

## Updating this record

For each material decision add the date, question, data versions, exclusions, independent sample size, baseline, outcome, uncertainty and next decision here. Keep detailed run records in private storage. The [runbook](WORKFLOWS.md) covers reproduction and the [skill index](../AGENTS.md) links the individual procedures.
