# Private frost analysis run

Copy into private storage before filling this in. Keep completed records out of Git.

| Item | Record |
|---|---|
| Decision and comparison planned before inspection | |
| Run date, revision, environment, commands and input checksums | |
| Polygon version, cropped area and land-cover year | |
| Source DEM, units, buffer and evidence of routing issues | |
| Grid CRS, origin, transform, dimensions, nodata and methods | |
| Station selection, heights, local periods, missing intervals and threshold | |
| Solar window, morning key, UTC conversion and pre-dawn rule | |
| Product versions, QC masks, error review and coverage cut | |
| NDVI date window, lag, confidence and crop-stage evidence | |
| Baseline, predetermined features, held-out groups and success criterion | |

## Event ledger

Keep one row per candidate and pass, including unmatched mornings. Count unique morning keys separately.

| Morning | Stations reporting and minimum | UTC pass and orbit | Hours to dawn | Clear area | Paired crop area | NDVI lag | Decision and justification |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## Results and decision

- Report the full sequence of counts from requested dates to independent analysed nights. Separate unobserved, excluded and measured events.
- Compare available and common coverage by elevation band. Report effects of stricter quality checks and changes to the station mix.
- Record per-event baseline and held-out results, uncertainty, competing explanations and evidence that would change the decision.
- Distinguish surface cooling, observed exposure and confirmed injury. Specify what the result can support and the next check.
