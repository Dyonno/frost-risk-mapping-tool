"""Find Earth Search Sentinel-2 L2A scenes and read an aligned AOI from COG windows."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import rasterio as rio
from rasterio.warp import Resampling, reproject
from rasterio.windows import Window, from_bounds
from scipy.ndimage import binary_erosion

from .common import bounds, session, table, utc
from .geo import grid, raster, resample, write

URL = "https://earth-search.aws.element84.com/v1/search"


def search(s, box, start, end):
    if utc(start) > utc(end):
        raise ValueError("Reversed dates")
    params = {
        "collections": "sentinel-2-l2a",
        "bbox": bounds(box),
        "datetime": start + "/" + end,
        "limit": 100,
    }
    url = URL
    seen = set()
    while url:
        if url.split("?")[0] != URL or url in seen:
            raise ValueError("Invalid or repeated STAC next link")
        seen.add(url)
        response = s.get(url, params=params, timeout=60)
        response.raise_for_status()
        result = response.json()
        yield from result["features"]
        url = next((l["href"] for l in result["links"] if l["rel"] == "next"), None)
        params = None


def ndvi(red, nir, scl, margin):
    if margin < 0:
        raise ValueError("Negative margin")
    ok = np.isin(scl, [4, 5])
    if margin:
        ok = binary_erosion(ok, iterations=margin)
    total = red + nir
    return np.divide(
        nir - red,
        total,
        out=np.full(total.shape, np.nan),
        where=ok & (total > 0) & (red >= 0) & (nir >= 0),
    )


def band(item, key, g):
    a = item["assets"][key]
    url = a["href"]
    if urlsplit(
        url
    ).hostname != "sentinel-cogs.s3.us-west-2.amazonaws.com" or not url.startswith(
        "https://"
    ):
        raise ValueError("Unexpected COG source")
    dest = np.full((g["height"], g["width"]), np.nan)
    with (
        rio.Env(
            GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
            GDAL_HTTP_TIMEOUT="60",
            GDAL_HTTP_MAX_RETRY="2",
        ),
        rio.open("/vsicurl/" + url) as ds,
    ):
        if ds.crs != g["crs"]:
            raise ValueError("Use an AOI grid in the scene UTM zone")
        win = from_bounds(
            *rio.transform.array_bounds(*dest.shape, g["transform"]), ds.transform
        )
        w = Window(
            np.floor(win.col_off) - 1,
            np.floor(win.row_off) - 1,
            np.ceil(win.width) + 3,
            np.ceil(win.height) + 3,
        )
        if w.width * w.height > 25_000_000:
            raise ValueError("Subdivide large AOIs")
        data = ds.read(1, window=w, boundless=True, fill_value=0).astype(float)
        data[data == 0] = np.nan
        if key != "scl":
            meta = a["raster:bands"][0]
            adjusted = item["properties"].get("earthsearch:boa_offset_applied")
            if adjusted is None and meta.get("offset"):
                raise ValueError("Ambiguous reflectance offset")
            data = data * meta["scale"] + (0 if adjusted else meta.get("offset", 0))
        reproject(
            data,
            dest,
            src_transform=ds.window_transform(w),
            src_crs=ds.crs,
            src_nodata=np.nan,
            dst_nodata=np.nan,
            dst_transform=g["transform"],
            dst_crs=g["crs"],
            resampling=Resampling.nearest,
        )
    return dest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(required=True, dest="action")
    q = sub.add_parser("search")
    q.add_argument("--bbox", nargs=4, type=float, required=True)
    for k in ["start", "end", "out"]:
        q.add_argument("--" + k, required=True)
    q = sub.add_parser("ndvi")
    q.add_argument("catalog")
    q.add_argument("scene")
    q.add_argument("template")
    q.add_argument("out", type=Path)
    q.add_argument("--margin", type=int, default=4)
    q = sub.add_parser("aggregate")
    q.add_argument("directory", type=Path)
    q.add_argument("template")
    q.add_argument("out")
    q.add_argument("--min-valid", type=float, default=0.8)
    a = p.parse_args()
    if a.action == "aggregate":
        if not 0 < a.min_valid <= 1:
            p.error("Expected valid fraction in (0,1]")
        g = grid(a.template)
        src = a.directory / "ndvi.tif"
        valid = a.directory / "valid.tif"
        if grid(src) != grid(valid):
            p.error("Different source grids")
        fraction = resample(valid, g, "average")
        z = resample(src, g, "average")
        keep = (fraction >= a.min_valid) & np.isfinite(raster(a.template, g))
        if not np.any(keep & np.isfinite(z)):
            p.error("No eligible cells")
        write(a.out, np.where(keep, z, np.nan), g)
        return
    if a.action == "search":
        with session() as s:
            items = list(search(s, a.bbox, a.start, a.end))
        table(
            a.out,
            [
                {
                    "scene": i["id"],
                    "utc": i["properties"]["datetime"],
                    "tile_cloud_pct": i["properties"].get("eo:cloud_cover"),
                }
                for i in items
            ],
            ["scene", "utc", "tile_cloud_pct"],
        )
        Path(a.out).with_suffix(".assets.json").write_text(json.dumps(items))
    else:
        (item,) = [
            i for i in json.loads(Path(a.catalog).read_text()) if i["id"] == a.scene
        ]
        g = grid(a.template)
        if not g["crs"].is_projected or not np.allclose(
            g["transform"][:5], [10, 0, g["transform"].c, 0, -10]
        ):
            p.error("Use 10 m north-up UTM template")
        mask = np.isfinite(raster(a.template, g))
        if not mask.any():
            p.error("Empty template")
        z = ndvi(*(band(item, k, g) for k in ("red", "nir", "scl")), a.margin)
        z[~mask] = np.nan
        write(
            a.out / "valid.tif", np.where(mask, np.isfinite(z).astype(float), np.nan), g
        )
        write(a.out / "ndvi.tif", z, g)
        print(f"Usable fraction: {np.isfinite(z).sum() / mask.sum():.4f}")


if __name__ == "__main__":
    main()
