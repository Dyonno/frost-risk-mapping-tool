"""Reproduction of the TERN daily-file HTTP Range workaround.

Install: python -m pip install numpy scipy h5py
Run:     python -m frost_workflows.himawari --help
If necessary obtain the day's HTTPServer link from the TERN catalog and pass
it as --url. --print-url resolves without reading the NetCDF.
Not NCSS or OPeNDAP. Never falls back to a complete file download.

Data: Terrestrial Ecosystem Research Network (TERN), enabled by the Australian
Government's NCRIS. HIM_SUR_LST v2024_0, https://doi.org/10.25901/1hww-x877
"""

import argparse
import io
import re
from collections import OrderedDict
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

import h5py
import numpy as np
from scipy.io import netcdf_file

BASE = "https://dap.tern.org.au/thredds"
PRODUCT = "landscapes/remote_sensing/himawari/v2024_0/HIM_SUR_LST"

# Bounds in degrees: west, south, east, north. Include only pixel centres inside.

BLOCK = 64 * 1024
TIMEOUT = 25
HEADERS = {"Accept-Encoding": "identity", "User-Agent": "Himawari-subset/1.0"}


def discover(day):
    directory = f"{PRODUCT}/{day:%Y/%m}"
    catalog = f"{BASE}/catalog/{directory}/catalog.xml"
    with urlopen(Request(catalog, headers=HEADERS), timeout=TIMEOUT) as response:
        xml = response.read(2_000_001)
    if len(xml) > 2_000_000:
        raise OSError("Unexpectedly large catalogue")
    root = ET.fromstring(xml)
    dates = (day.strftime("%Y%m%d"), day.isoformat(), day.strftime("%Y_%m_%d"))
    candidates = set()
    for element in root.iter():
        path = element.attrib.get("urlPath", "")
        filename = path.rsplit("/", 1)[-1]
        if re.search(r"\.nc(?:4)?$", filename, re.IGNORECASE) and any(
            d in filename for d in dates
        ):
            candidates.add(path)
    if len(candidates) != 1:
        raise OSError(
            f"Expected one daily NetCDF in {catalog}; found {sorted(candidates)}. "
            "Pass the daily HTTPServer URL explicitly with --url."
        )
    path = candidates.pop().lstrip("/")
    if "/" not in path:
        path = f"{directory}/{path}"
    return f"{BASE}/fileServer/{quote(path, safe='/')}"


class HTTPRangeFile(io.RawIOBase):
    """Seekable reader for h5py with bounded HTTP transfers and a block cache."""

    def __init__(self, url, cap):
        self.url, self.cap, self.size = url, cap, None
        self.pos = self.transferred = self.calls = 0
        self.cache = OrderedDict()
        self._get(0, 7)

    def _get(self, start, end):
        count = end - start + 1
        if self.transferred + count > self.cap:
            raise OSError("HTTP transfer cap reached; refusing further reads")
        headers = dict(HEADERS, Range=f"bytes={start}-{end}")
        with urlopen(Request(self.url, headers=headers), timeout=TIMEOUT) as response:
            spec = re.fullmatch(
                r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", "")
            )
            if response.status != 206 or not spec:
                raise OSError(
                    f"Server did not honour byte range (HTTP {response.status})"
                )
            first, last, size = map(int, spec.groups())
            if (first, last) != (start, end) or size <= last:
                raise OSError("Unexpected Content-Range")
            if self.size not in (None, size):
                raise OSError("Remote file size changed while reading")
            self.size = size
            if self.transferred + count >= size:
                raise OSError(
                    "Refusing to read as many bytes as the complete remote file"
                )
            data = response.read(count + 1)
        self.transferred += len(data)
        self.calls += 1
        if len(data) != count:
            raise OSError("Short or invalid HTTP range response")
        return data

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=io.SEEK_SET):
        pos = {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.size}[
            whence
        ] + offset
        if pos < 0:
            raise ValueError("Negative seek")
        self.pos = pos
        return pos

    def readinto(self, buf):
        dst = memoryview(buf).cast("B")
        count = min(len(dst), max(0, self.size - self.pos))
        written = 0
        while written < count:
            start = self.pos // BLOCK * BLOCK
            if start not in self.cache:
                self.cache[start] = self._get(start, min(start + BLOCK, self.size) - 1)
                if len(self.cache) > 128:
                    self.cache.popitem(last=False)
            self.cache.move_to_end(start)
            block = self.cache[start]
            offset = self.pos - start
            n = min(count - written, len(block) - offset)
            dst[written : written + n] = block[offset : offset + n]
            written += n
            self.pos += n
        return written


def axis_window(values, lo, hi):
    selected = np.flatnonzero((values >= lo) & (values <= hi))
    if not selected.size or not np.all(np.diff(selected) == 1):
        raise ValueError("Bounds do not select a contiguous grid window")
    return slice(int(selected[0]), int(selected[-1]) + 1)


def attr(ds, name, default=None):
    v = np.asarray(ds.attrs.get(name, default)).reshape(-1)[0]
    return v.decode() if isinstance(v, bytes) else v


def subset(f, day, bbox):
    w, s, e, n = bbox
    lat, lon, t = (f[k][:] for k in ("latitude", "longitude", "time"))
    y, x = axis_window(lat, s, n), axis_window(lon, w, e)
    v = f["lst"]
    if v.shape != (len(t), len(lat), len(lon)):
        raise ValueError("Unexpected LST grid order/shape")
    if (
        attr(v, "units") != "K"
        or attr(f["time"], "units") != "minutes since 2015-01-01 00:00:00"
    ):
        raise ValueError("Unexpected time or temperature unit")
    first = (day - date(2015, 1, 1)).days * 1440
    if not np.array_equal(t, first + 10 * np.arange(144)):
        raise ValueError("Expected one full UTC day at 10-minute intervals")
    raw = v[:, y, x]
    z = raw.astype(np.float64)
    for key in ("_FillValue", "missing_value"):
        if key in v.attrs:
            for missing in np.asarray(v.attrs[key]).flat:
                z[raw == missing] = np.nan
    z = z * float(attr(v, "scale_factor", 1)) + float(attr(v, "add_offset", 0))
    z[~np.isfinite(z) | (z < 150) | (z > 400)] = np.nan
    return t.astype("i4"), lat[y], lon[x], z.astype("f4")


def write_nc(out, day, url, data):
    time, lat, lon, z = data
    tmp = out.with_name(out.name + ".part")
    try:
        with netcdf_file(tmp, "w", version=2) as f:
            f.Conventions = "CF-1.8"
            f.title = "Himawari-8/9 land surface temperature subset"
            f.source = (
                f"TERN HIM_SUR_LST, {day.isoformat()} UTC, DOI:10.25901/1hww-x877"
            )
            f.source_url = url
            f.license = "CC BY 4.0"
            for name, vals, dtype, units, standard_name in (
                ("time", time, "i", "minutes since 2015-01-01 00:00:00", "time"),
                ("latitude", lat, "d", "degrees_north", "latitude"),
                ("longitude", lon, "d", "degrees_east", "longitude"),
            ):
                f.createDimension(name, len(vals))
                v = f.createVariable(name, dtype, (name,))
                v[:] = vals
                v.units, v.standard_name = units, standard_name
                if name == "time":
                    v.calendar = "gregorian"
            v = f.createVariable("lst", "f", ("time", "latitude", "longitude"))
            v._FillValue = np.float32(np.nan)
            v.units, v.standard_name, v.long_name = (
                "K",
                "surface_skin_temperature",
                "Land Surface Temperature",
            )
            v[:] = z
        tmp.replace(out)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--date", type=date.fromisoformat, required=True, help="UTC date")
    p.add_argument(
        "--bbox", nargs=4, type=float, required=True, metavar=("W", "S", "E", "N")
    )
    p.add_argument("--url", help="direct daily NetCDF HTTPServer URL")
    p.add_argument("--output", type=Path)
    p.add_argument("--print-url", action="store_true")
    p.add_argument(
        "--max-mib",
        type=int,
        default=64,
        help="strict ceiling on bytes read (default 64 MiB)",
    )
    args = p.parse_args()
    w, s, e, n = args.bbox
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90) or args.max_mib < 1:
        p.error("Invalid bounds or byte budget")
    url = args.url or discover(args.date)
    if urlsplit(url).scheme not in ("https", "http"):
        p.error("--url must be HTTP(S)")
    if (
        urlsplit(url).hostname != "dap.tern.org.au"
        or urlsplit(url).scheme != "https"
        or urlsplit(url).query
    ):
        p.error("Expected direct TERN HTTPS file URL without query")
    print(url, flush=True)
    if args.print_url:
        return
    out = args.output or Path(f"Himawari_{args.date}_UTC.nc")
    out.parent.mkdir(parents=True, exist_ok=True)
    with HTTPRangeFile(url, args.max_mib * 1024**2) as remote:
        with h5py.File(remote, "r") as f:
            data = subset(f, args.date, args.bbox)
        print(
            f"{remote.calls} range requests: {remote.transferred:,} of {remote.size:,} bytes"
        )
    write_nc(out, args.date, url, data)
    from himawari import summarize

    summarize(args.date, (data[1], data[2], data[3].astype(float) - 273.15), out.parent)
    print(f"{out}: time/latitude/longitude shape {data[-1].shape}")


if __name__ == "__main__":
    main()
