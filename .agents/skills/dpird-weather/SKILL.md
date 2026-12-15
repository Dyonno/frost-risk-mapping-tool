---
name: dpird-weather
description: "Find representative WA weather stations and retrieve daily or hourly summaries for cold-night screening or weather context."
---

# DPIRD station weather

1. Supply DPIRD_API_KEY through the execution environment. Replace A,B with active station codes. Review dates, bearing, distance, altitude and probe height before choosing stations. Preserve the rationale for exclusions.
2. Count records and non-null temperatures per station. Investigate short histories, gaps, duplicate timestamps, unit changes and poor availability. A zero minimum is a measurement. A blank remains missing.
3. Keep the provider's daily date and minimum timestamp. Check the observation period against the actual night using hourly summaries around the minimum. Count each local morning once even if several stations qualify.
4. Report the coldest reading alongside station agreement, time and coverage. Compare wind at the same height and interval. Missing cloud observations stay unknown. Pass daily.csv to satellite-event-matching.

On HTTP errors check credentials and date restrictions privately. Never put a key into a URL or test fixture.

## Example from the repository root

```sh
python -m frost_workflows.dpird stations --near 116 -33 --out private/stations.csv
python -m frost_workflows.dpird daily --codes A,B --start 2024-09-01 --end 2024-09-30 --out private/daily.csv
python -m frost_workflows.dpird hourly --codes A,B --start 2024-09-19 --end 2024-09-22 --out private/hourly.csv
```

Use the [runbook](../../../docs/WORKFLOWS.md) for setup and data conventions. See the [implementation](../../../frost_workflows/dpird.py), [offline tests](../../../tests/test_workflows.py) and [WA weather stations API](https://api.agric.wa.gov.au/v2/weather/stations.json).
