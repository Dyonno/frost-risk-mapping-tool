"""Retrieve Himawari LST via OPeNDAP and verify against a local NCSS sample.

Install: python -m pip install xarray netCDF4 numpy
Run: python himawari_opendap.py --reference PATH_TO_SAMPLE --output comparison.nc
For another day: python himawari_opendap.py --bbox WEST SOUTH EAST NORTH --date YYYY-MM-DD --output day.nc
Coordinates and reference files stay local. Dates are UTC.
"""
import argparse
from pathlib import Path
import numpy as np
import xarray as xr

URL = ("https://dap.tern.org.au/thredds/dodsC/landscapes/remote_sensing/"
       "himawari/v2024_0/HIM_SUR_LST/HIM_SUR_LST_2km_10min.ncml")

def acquire(bbox, start, end, reference=None):
    west, south, east, north = bbox
    with xr.open_dataset(URL, engine="netcdf4") as ds:
        if reference is not None:
            # Exact sample coordinates, not nearest-neighbour interpolation.
            selected = ds.lst.sel(time=reference.time.values,
                                  latitude=reference.latitude.values,
                                  longitude=reference.longitude.values)
        else:
            indexers = {}
            for name, lo, hi in (("latitude", south, north),
                                 ("longitude", west, east)):
                coord = ds[name].values
                indices = np.flatnonzero((coord >= lo) & (coord <= hi))
                if not len(indices):
                    raise ValueError(f"No {name} cells in requested bounds")
                indexers[name] = slice(indices[0], indices[-1]+1)
            selected = ds.lst.isel(**indexers).sel(time=slice(start, end))
        result = selected.transpose("time", "latitude", "longitude").load()
    expected = np.arange(np.datetime64(start, "m"),
                         np.datetime64(end, "m")+np.timedelta64(1,"m"),
                         np.timedelta64(10,"m"))
    if not np.array_equal(result.time.values, expected):
        raise ValueError("Missing or unexpected timestamps")
    if result.attrs.get("units") != "K":
        raise ValueError("Unexpected temperature units")
    if not np.isfinite(result.values).any():
        raise ValueError("No valid temperature observations")
    return result

def compare(remote, local):
    remote, local = xr.align(remote, local, join="exact")
    a, b = remote.values, local.transpose(*remote.dims).values
    valid = np.isfinite(a) & np.isfinite(b)
    mask_match = np.array_equal(np.isfinite(a), np.isfinite(b))
    maximum = float(np.max(np.abs(a[valid]-b[valid]))) if valid.any() else float("nan")
    print(f"Shape: {a.shape}; shared valid observations: {valid.sum()}")
    print(f"Missing-data masks match: {mask_match}; maximum difference: {maximum:.8g} K")
    return bool(mask_match and valid.any() and maximum <= 0.001)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path)
    p.add_argument("--bbox", nargs=4, type=float)
    p.add_argument("--date")
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    local = None
    if args.reference:
        with xr.open_dataset(args.reference, engine="netcdf4") as ds:
            local = ds.lst.load()
        start, end = local.time.values[[0,-1]]
        bbox = (float(local.longitude.min()), float(local.latitude.min()),
                float(local.longitude.max()), float(local.latitude.max()))
    elif args.bbox and args.date:
        start, end = args.date+"T00:00", args.date+"T23:50"
        bbox = args.bbox
    else:
        p.error("Provide --reference or both --bbox and --date")
    remote = acquire(bbox, start, end, local)
    if local is not None and not compare(remote, local):
        raise SystemExit("Reference comparison FAILED; no output saved")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.output.with_name(args.output.name+".part")
    remote.to_dataset(name="lst").to_netcdf(tmp, engine="netcdf4")
    tmp.replace(args.output)
    print(f"Saved {args.output}")

if __name__ == "__main__":
    main()
