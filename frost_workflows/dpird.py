"""List WA stations or retrieve daily and hourly summaries with explicit time labels."""

import argparse
import os
from datetime import UTC, date, datetime, timedelta, timezone

from pyproj import Geod

from .common import session, table, utc

BASE = "https://api.agric.wa.gov.au/v2/weather/stations"
WA = timezone(timedelta(hours=8))


def pages(s, endpoint, key, **params):
    offset = 0
    while True:
        resp = s.get(
            BASE + endpoint + ".json",
            params=dict(params, limit=1000, offset=offset),
            headers={"api_key": key},
            allow_redirects=False,
            timeout=45,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"DPIRD HTTP {resp.status_code} at offset {offset}")
        payload = resp.json()
        meta = payload["metadata"]["collection"]
        if meta["offset"] != offset:
            raise ValueError("Offset mismatch")
        yield from payload["collection"]
        if not (meta["links"].get("next") or {}).get("href"):
            break
        if not meta["limit"] or not payload["collection"]:
            raise ValueError("Pagination stalled")
        offset += meta["limit"]


def stations(records, lon, lat):
    g = Geod(ellps="WGS84")
    out = []
    for s in records:
        az, _, dist = g.inv(lon, lat, s["longitude"], s["latitude"])
        out.append(
            {
                **{
                    k: s.get(k)
                    for k in (
                        "stationCode",
                        "stationName",
                        "latitude",
                        "longitude",
                        "altitude",
                        "probeHeight",
                        "startDate",
                        "endDate",
                    )
                },
                "km": round(dist / 1000, 2),
                "bearing_deg": round(az % 360, 2),
            }
        )
    return sorted(out, key=lambda x: x["km"])


def parse(s, a, mode):
    period = a["period"]
    end = utc(period["to"]).astimezone(WA)
    label = (
        date(period["year"], period["month"], period["day"])
        if mode == "daily"
        else end.date()
    )
    temp = a.get("airTemperature") or {}
    wind = next(
        (w.get("avg") or {} for w in a.get("wind") or [] if w["height"] == 3), {}
    )
    low = temp.get("minTime")
    return {
        "station": s["stationCode"],
        "date": label.isoformat(),
        "interval": mode,
        "period_end_awst": end.isoformat(),
        "min_c": temp.get("min"),
        "min_time_awst": utc(low).astimezone(WA).isoformat() if low else "",
        "avg_c": temp.get("avg"),
        "rh_pct": (a.get("relativeHumidity") or {}).get("avg"),
        "wind_3m_kmh": wind.get("speed"),
        "rain_mm": a.get("rainfall"),
        "availability_pct": a.get("stationAvailability"),
    }


def summaries(s, key, mode, codes, start, end):
    if end < start:
        raise ValueError("Reversed dates")
    seen = {}
    day = start
    while day <= end:
        last = min(end, day + timedelta(days=30 if mode == "daily" else 4))
        if mode == "daily":
            params = {"startDate": str(day), "endDate": str(last)}
        else:

            def stamp(d):
                return (
                    datetime.combine(d, datetime.min.time(), WA)
                    .astimezone(UTC)
                    .strftime("%Y-%m-%dT%H:%M:%SZ")
                )

            params = {
                "startDateTime": stamp(day),
                "endDateTime": stamp(last + timedelta(days=1)),
            }
        for st in pages(s, "/summaries/" + mode, key, stationCode=codes, **params):
            for a in st["summaries"]:
                row = parse(st, a, mode)
                local = date.fromisoformat(row["date"])
                if not start <= local <= end:
                    continue
                k = (
                    row["station"],
                    row["date"] if mode == "daily" else row["period_end_awst"],
                )
                if k in seen and seen[k] != row:
                    raise ValueError(f"Conflicting observation {k}")
                seen[k] = row
        day = last + timedelta(days=1)
    for code in codes.split(","):
        count = sum(k[0] == code for k in seen)
        expected = ((end - start).days + 1) * (24 if mode == "hourly" else 1)
        print(f"{code}: {count}/{expected} rows, including nulls")
    return [seen[k] for k in sorted(seen)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["stations", "daily", "hourly"])
    p.add_argument("--near", type=float, nargs=2, metavar=("LON", "LAT"))
    p.add_argument("--codes")
    for name in ["start", "end"]:
        p.add_argument("--" + name, type=date.fromisoformat)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    key = os.environ.get("DPIRD_API_KEY")
    if not key:
        p.error("Set DPIRD_API_KEY outside the repository")
    with session() as s:
        if a.mode == "stations":
            if not a.near:
                p.error("Provide --near LON LAT")
            rows = stations(pages(s, "", key), *a.near)
        else:
            if not (a.codes and a.start and a.end):
                p.error("Supply --codes --start --end")
            rows = summaries(s, key, a.mode, a.codes, a.start, a.end)
    table(a.out, rows)


if __name__ == "__main__":
    main()
