"""Prepare masked, single-band grids with an explicit alignment contract."""

import argparse
import math
from pathlib import Path
from xml.etree import ElementTree as ET

import fiona
import numpy as np
import rasterio as rio
from pyproj import CRS, Transformer
from rasterio.features import geometry_mask
from rasterio.warp import Resampling, reproject
from shapely.geometry import Polygon, shape
from shapely.ops import transform, unary_union


def boundary(path, crs, index=None, layer=None):
    if Path(path).suffix.lower() == ".kml":

        def ring(r):
            return [
                tuple(map(float, t.split(",")[:2]))
                for t in r.find(".//{*}coordinates").text.split()
            ]

        parts = [
            Polygon(
                ring(p.find("{*}outerBoundaryIs")),
                [ring(i) for i in p.findall("{*}innerBoundaryIs")],
            )
            for p in ET.parse(path).findall(".//{*}Polygon")
        ]
        src = "EPSG:4326"
    else:
        with fiona.open(path, layer=layer) as ds:
            src = ds.crs_wkt
            parts = [shape(f.geometry) for f in ds if f.geometry]
    if index is not None:
        parts = [parts[index]]
    if (
        not src
        or not parts
        or any(
            not p.is_valid
            or p.is_empty
            or p.geom_type not in ("Polygon", "MultiPolygon")
            for p in parts
        )
    ):
        raise ValueError("Need valid polygon(s) and defined CRS")
    return transform(
        Transformer.from_crs(src, crs, always_xy=True).transform, unary_union(parts)
    )


def template(poly, crs, res, origin):
    if (
        not CRS(crs).is_projected
        or CRS(crs).axis_info[0].unit_conversion_factor != 1
        or res <= 0
    ):
        raise ValueError("Use projected metres and positive resolution")
    x, y = origin
    w, s, e, n = poly.bounds
    left = math.floor((w - x) / res)
    bottom = math.floor((s - y) / res)
    return {
        "crs": crs,
        "transform": rio.Affine(
            res, 0, x + left * res, 0, -res, y + math.ceil((n - y) / res) * res
        ),
        "width": math.ceil((e - x) / res) - left,
        "height": math.ceil((n - y) / res) - bottom,
    }


def grid(path):
    with rio.open(path) as ds:
        if not ds.crs:
            raise ValueError("Missing CRS")
        return {k: getattr(ds, k) for k in ("crs", "transform", "height", "width")}


def raster(path, g):
    with rio.open(path) as ds:
        if ds.count != 1 or any(getattr(ds, k) != g[k] for k in g):
            raise ValueError(f"Grid or band mismatch: {path}")
        return ds.read(1, masked=True).astype(float).filled(np.nan)


def resample(src, g, method):
    with rio.open(src) as ds:
        if ds.count != 1 or not ds.crs:
            raise ValueError("Need georeferenced single band")
        dst = np.full((g["height"], g["width"]), np.nan)
        reproject(
            rio.band(ds, 1),
            dst,
            dst_crs=g["crs"],
            dst_transform=g["transform"],
            dst_nodata=np.nan,
            resampling=Resampling[method],
        )
        return dst


def write(path, data, g):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    if data.shape != (g["height"], g["width"]):
        raise ValueError("Wrong array size")
    with rio.open(
        path,
        "w",
        **g,
        count=1,
        driver="GTiff",
        dtype="float32",
        compress="deflate",
        nodata=np.nan,
    ) as ds:
        ds.write(data.astype("float32"), 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("src")
    p.add_argument("polygon")
    p.add_argument("out")
    p.add_argument("--index", type=int)
    p.add_argument("--layer")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--like")
    group.add_argument("--resolution", type=float)
    p.add_argument("--crs", default="EPSG:7850")
    p.add_argument("--origin", nargs=2, type=float, default=(0, 0))
    p.add_argument("--buffer", type=float, default=0)
    p.add_argument(
        "--method", choices=["average", "nearest", "bilinear"], required=True
    )
    a = p.parse_args()
    g = grid(a.like) if a.like else None
    crs = CRS(g["crs"] if g else a.crs)
    if (
        not crs.is_projected
        or crs.axis_info[0].unit_conversion_factor != 1
        or a.buffer < 0
    ):
        p.error("Use metric grid and nonnegative buffer")
    poly = boundary(a.polygon, crs, a.index, a.layer).buffer(a.buffer)
    g = g or template(poly, crs, a.resolution, a.origin)
    inside = geometry_mask(
        [poly], (g["height"], g["width"]), g["transform"], invert=True
    )
    data = resample(a.src, g, a.method)
    data[~inside] = np.nan
    n = np.isfinite(data).sum()
    if not n:
        raise ValueError("No valid overlap")
    print(
        f"{poly.area / 1e4:.2f} polygon ha; {n}/{inside.sum()} valid centre pixels within grid"
    )
    write(a.out, data, g)


if __name__ == "__main__":
    main()
