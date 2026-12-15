---
name: satellite-event-matching
description: "Join cold mornings and UTC satellite passes, preserve unmatched events and quantify timing relative to local sunrise."
---

# Match passes to local nights

1. Use daily DPIRD observations with station, date, interval and min_c. Obtain a catalogue with scene and utc including a timezone. Search beyond both date boundaries. Supply the site coordinates in degrees.
2. Define screening thresholds before inspecting the maps. The default selects mornings with at least one valid minimum at or below 2 °C. Review the minimum timestamp and conflicting stations. Record missing station-days separately.
3. The event is labelled by the AWST morning. Include the preceding sunset through sunrise plus the chosen tail in minutes. Positive hours_to_sunrise means earlier. Use 0 to 3 hours for a strict pre-dawn subset. Separate post-sunrise scenes.
4. Retain no-pass rows. Check farm coverage after screening. Group tiles from the same orbit, mosaic non-overlapping valid pixels, and select one pass per morning by a declared timing and coverage rule. Count distinct nights across every filter.

## Example from the repository root

```sh
python -m frost_workflows.events --weather private/daily.csv --scenes private/ec.csv --lat -33 --lon 116 --threshold 2 --tail 30 --out private/matches.csv
```

Use the [runbook](../../../docs/WORKFLOWS.md) for setup and data conventions. See the [implementation](../../../frost_workflows/events.py), [offline tests](../../../tests/test_workflows.py) and [Astral solar functions](https://astral.readthedocs.io/en/latest/package.html).
