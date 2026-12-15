"""Join regional weather screens to actual local nights, including winter evenings."""

import argparse
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from astral import Observer
from astral.sun import sunrise, sunset

from .common import read, table, utc


def match(weather, scenes, lat, lon, threshold=2, tail=30, zone="Australia/Perth"):
    tz = ZoneInfo(zone)
    site = Observer(lat, lon)
    by_date = {}
    for x in weather:
        if x["interval"] != "daily":
            raise ValueError("Expected daily summaries")
        if x["min_c"] not in ("", None):
            by_date.setdefault(date.fromisoformat(x["date"]), []).append(x)
    by_pass = {}
    for row in scenes:
        t = utc(row["utc"]).astimezone(tz)
        k = t.date() if t.hour < 12 else t.date() + timedelta(days=1)
        dawn = sunrise(site, k, tzinfo=tz)
        if (
            sunset(site, k - timedelta(days=1), tzinfo=tz)
            <= t
            <= dawn + timedelta(minutes=tail)
        ):
            by_pass.setdefault(k, []).append((t, row))
    for k, obs in sorted(by_date.items()):
        cold = min(obs, key=lambda a: float(a["min_c"]))
        if float(cold["min_c"]) > threshold:
            continue
        dawn = sunrise(site, k, tzinfo=tz)
        for t, row in sorted(by_pass.get(k, [(None, {})]), key=lambda x: x[0]):
            yield {
                "morning": k,
                "stations": len({a["station"] for a in obs}),
                "coldest": cold["station"],
                "min_c": cold["min_c"],
                "min_time": cold.get("min_time_awst", ""),
                "scene": row.get("scene", ""),
                "utc": row.get("utc", ""),
                "local": t.isoformat() if t else "",
                "hours_to_sunrise": round((dawn - t).total_seconds() / 3600, 3)
                if t
                else "",
                "status": "candidate" if t else "no pass",
            }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["weather", "scenes", "out"]:
        p.add_argument("--" + name, required=True)
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True)
    p.add_argument("--threshold", type=float, default=2)
    p.add_argument("--tail", type=int, default=30)
    a = p.parse_args()
    table(
        a.out,
        match(read(a.weather), read(a.scenes), a.lat, a.lon, a.threshold, a.tail),
        [
            "morning",
            "stations",
            "coldest",
            "min_c",
            "min_time",
            "scene",
            "utc",
            "local",
            "hours_to_sunrise",
            "status",
        ],
    )


if __name__ == "__main__":
    main()
