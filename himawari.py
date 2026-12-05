"""TERN Himawari daily LST acquisition and provisional AWST night summaries.

Install: python -m pip install numpy h5py
Example: python himawari.py --bbox WEST SOUTH EAST NORTH --start 2024-09-01 --end 2024-09-07
Dates are inclusive UTC dates. Raw files remain unchanged. Use a local output
directory outside the repository. LST is not screen-level air temperature.
"""
import argparse
import csv
import hashlib
import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen, Request

import h5py
import numpy as np

URL = ("https://dap.tern.org.au/thredds/ncss/grid/landscapes/remote_sensing/"
       "himawari/v2024_0/HIM_SUR_LST/HIM_SUR_LST_2km_10min.ncml")
EPOCH = datetime(2015, 1, 1, tzinfo=timezone.utc)
AWST = timezone(timedelta(hours=8))


def attr(ds, key):
    value = np.asarray(ds.attrs[key]).reshape(-1)[0]
    return value.decode() if isinstance(value, bytes) else str(value)


def read_day(path, day, bbox):
    """Validate the exact daily time axis and spatial coverage before reuse."""
    west, south, east, north = bbox
    with h5py.File(path, "r") as f:
        lat, lon, t = (f[k][:] for k in ("latitude", "longitude", "time"))
        v = f["lst"]
        if attr(v, "units") != "K":
            raise ValueError("Unexpected temperature units")
        if attr(f["time"], "units") != "minutes since 2015-01-01 00:00:00":
            raise ValueError("Unexpected time encoding")
        start = int((datetime.combine(day, datetime.min.time(), timezone.utc)
                     - EPOCH).total_seconds() / 60)
        if not np.array_equal(t, start + np.arange(144) * 10):
            raise ValueError("Incomplete or incorrect UTC day")
        for axis, lo, hi in ((lat, south, north), (lon, west, east)):
            if (axis.ndim != 1 or not axis.size or not np.isfinite(axis).all()
                    or abs(axis.min() - lo) > .021 or abs(axis.max() - hi) > .021
                    or (axis.size > 1 and not np.allclose(
                        np.abs(np.diff(axis)), .02, atol=.0001))):
                raise ValueError("Unexpected spatial grid")
        if v.shape != (144, len(lat), len(lon)):
            raise ValueError("Unexpected LST shape")
        if any(k in v.attrs for k in ("scale_factor", "add_offset")):
            raise ValueError("Unexpected packed temperatures")
        a = v[:].astype(float)
        for key in ("_FillValue", "missing_value"):
            if key in v.attrs:
                for fill in np.asarray(v.attrs[key]).ravel():
                    a[a == fill] = np.nan
        a[(a < 150) | (a > 400) | ~np.isfinite(a)] = np.nan
    return lat, lon, a - 273.15


def acquire(day, bbox, folder, attempts=3):
    path = folder / (day.isoformat() + ".nc4")
    if path.exists():
        try:
            return read_day(path, day, bbox)
        except (OSError, ValueError, KeyError) as exc:
            logging.warning("Invalid cache %s: %s", path, exc)
    west, south, east, north = bbox
    query = urlencode(dict(var="lst", north=north, south=south, west=west,
                           east=east, horizStride=1, timeStride=1, vertStride=1,
                           time_start=f"{day}T00:00:00Z",
                           time_end=f"{day}T23:50:00Z", accept="netcdf4ext"))
    tmp = path.with_suffix(".part")
    for attempt in range(attempts):
        try:
            with urlopen(Request(URL + "?" + query,
                                 headers={"User-Agent": "FrostRiskMapping/0.1"}),
                         timeout=120) as response, tmp.open("wb") as out:
                total = 0
                while chunk := response.read(65536):
                    total += len(chunk)
                    if total > 100_000_000:
                        raise ValueError("Response exceeds 100 MB")
                    out.write(chunk)
            data = read_day(tmp, day, bbox)
            tmp.replace(path)
            return data
        except (OSError, ValueError, KeyError) as exc:
            tmp.unlink(missing_ok=True)
            logging.warning("%s attempt %d: %s", day, attempt + 1, exc)
            if attempt + 1 < attempts:
                time.sleep(10 * 2**attempt)
    raise RuntimeError(f"Download failed for {day}")


def summarize(day, data, folder):
    """Fixed 18:00–07:00 AWST window, labelled by evening date.
    Provisional until astronomical sunset/sunrise and QC are implemented.
    Cooling rate is net change per hour between first and last valid samples.
    """
    lat, lon, a = data
    # UTC 10:00 through 23:00 inclusive = local 18:00 through next 07:00.
    night = a[60:139]
    path = folder / f"{day}.night.csv"
    with path.with_suffix(".tmp").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["evening_date_awst", "latitude", "longitude",
                         "valid_samples", "expected_samples", "coverage",
                         "observed_min_lst_c", "min_time_awst",
                         "net_change_c_per_hour"])
        for i, y in enumerate(lat):
            for j, x in enumerate(lon):
                values = night[:, i, j]
                good = np.flatnonzero(np.isfinite(values))
                minimum = stamp = rate = ""
                if good.size:
                    k = good[np.argmin(values[good])]
                    minimum = float(values[k])
                    stamp = (datetime.combine(day, datetime.min.time(), timezone.utc)
                             + timedelta(minutes=int(60 + k) * 10)).astimezone(AWST).isoformat()
                if good.size > 1:
                    first, last = good[[0, -1]]
                    rate = float((values[last] - values[first]) * 6 / (last - first))
                writer.writerow([day, y, x, good.size, len(values),
                                 good.size / len(values), minimum, stamp, rate])
    path.with_suffix(".tmp").replace(path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bbox", nargs=4, type=float, required=True,
                   metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    p.add_argument("--start", type=date.fromisoformat, required=True)
    p.add_argument("--end", type=date.fromisoformat, required=True)
    p.add_argument("--output", type=Path, default=Path.home() / "himawari-cache")
    p.add_argument("--sample", type=Path, help="Validate a local file for --start without network")
    args = p.parse_args()
    w, s, e, n = args.bbox
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        p.error("Invalid bounding box")
    if args.end < args.start or args.start < date(2015, 7, 1):
        p.error("Invalid date range")
    if args.sample and args.start != args.end:
        p.error("--sample requires a single day")
    key = hashlib.sha256(json.dumps(args.bbox).encode()).hexdigest()[:16]
    folder = args.output / key
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    failures = []
    day = args.start
    while day <= args.end:
        try:
            data = (read_day(args.sample, day, args.bbox) if args.sample
                    else acquire(day, args.bbox, folder))
            summarize(day, data, folder)
            logging.info("%s validated; valid observations %.1f%%", day,
                         100 * np.isfinite(data[2]).mean())
        except (RuntimeError, OSError, ValueError, KeyError) as exc:
            logging.error("%s: %s", day, exc)
            failures.append(str(day))
        day += timedelta(days=1)
    if failures:
        raise SystemExit("Failed dates (rerun to retry): " + ", ".join(failures))


if __name__ == "__main__":
    main()
