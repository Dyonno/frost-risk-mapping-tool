"""Search NASA CMR, fetch one granule or screen local ECOSTRESS 002/003 GeoTIFFs."""

import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import numpy as np

from .common import bounds, session, table, utc
from .geo import grid, raster, write

CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
LAYERS = ["LST", "QC", "cloud", "LST_err"]


def search(s, box, start, end, version):
    if utc(start) > utc(end):
        raise ValueError("Invalid time range")
    found = {}
    page = 1
    while True:
        r = s.get(
            CMR,
            params={
                "short_name": "ECO_L2T_LSTE",
                "version": version,
                "bounding_box": bounds(box),
                "temporal": start + "," + end,
                "page_size": 500,
                "page_num": page,
            },
            timeout=60,
        )
        r.raise_for_status()
        rows = r.json()["feed"]["entry"]
        for row in rows:
            name = row["producer_granule_id"]
            if not re.fullmatch(r"ECOv" + version + r"_L2T_LSTE_[A-Za-z0-9_]+", name):
                raise ValueError("Unexpected product")
            orbit, scene, tile = name.split("_")[3:6]
            key = (orbit, scene, tile)
            links = {}
            for l in row["links"]:
                for band in LAYERS:
                    url = l.get("href", "")
                    if url.startswith(
                        "https://data.lpdaac.earthdatacloud.nasa.gov/"
                    ) and url.endswith("/" + name + "_" + band + ".tif"):
                        links[band] = url
            if key not in found or found[key]["scene"] < name:
                found[key] = dict(
                    scene=name, utc=row["time_start"], orbit=orbit, tile=tile, **links
                )
        if len(rows) < 500:
            break
        page += 1
    return sorted(found.values(), key=lambda x: x["utc"])


def download(row, folder):
    token = os.environ.get("EARTHDATA_TOKEN")
    if not token:
        raise ValueError("Set EARTHDATA_TOKEN outside the repository")
    name = row["scene"]
    if not re.fullmatch("ECOv00[23]_L2T_LSTE_[A-Za-z0-9_]+", name):
        raise ValueError("Invalid scene")
    folder.mkdir(parents=True, exist_ok=True)
    with session() as s:
        for band in LAYERS:
            u = row[band]
            if not u.startswith(
                "https://data.lpdaac.earthdatacloud.nasa.gov/"
            ) or not u.endswith("/" + name + "_" + band + ".tif"):
                raise ValueError("Invalid asset")
            target = folder / (name + "_" + band + ".tif")
            tmp = target.with_suffix(".part")
            try:
                for _ in range(8):
                    host = urlsplit(u).hostname or ""
                    auth = host in (
                        "data.lpdaac.earthdatacloud.nasa.gov",
                        "urs.earthdata.nasa.gov",
                    )
                    if urlsplit(u).scheme != "https" or not (
                        auth or host.endswith((".amazonaws.com", ".cloudfront.net"))
                    ):
                        raise ValueError("Unexpected redirect")
                    headers = {"Authorization": "Bearer " + token} if auth else {}
                    with s.get(
                        u,
                        headers=headers,
                        stream=True,
                        allow_redirects=False,
                        timeout=90,
                    ) as resp:
                        if resp.is_redirect:
                            u = urljoin(u, resp.headers["Location"])
                            continue
                        if resp.status_code != 200:
                            raise RuntimeError(f"NASA HTTP {resp.status_code}")
                        with tmp.open("wb") as f:
                            for buf in resp.iter_content(65536):
                                f.write(buf)
                        grid(tmp)
                        tmp.replace(target)
                        break
                else:
                    raise ValueError("Redirect limit")
            except (OSError, ValueError, RuntimeError, KeyError):
                raise RuntimeError(
                    f"Could not retrieve {band}. Check NASA access and catalogue links."
                ) from None
            finally:
                tmp.unlink(missing_ok=True)


def screen(paths, out, strict=False):
    g = grid(paths[0])
    temp, q, cloud, err = [raster(f, g) for f in paths]
    good = (
        (cloud == 0) & (q >= 0) & ((q % 4) < (1 if strict else 2)) & np.isfinite(temp)
    )
    if good.any() and not (150 < np.median(temp[good]) < 400):
        raise ValueError("Expected Kelvin LST")
    valid = good & (temp > 150) & (temp < 400)
    for k, v in [
        ("QC", q),
        ("cloud", cloud),
        ("error_K", err),
        ("screened_C", np.where(valid, temp - 273.15, np.nan)),
    ]:
        write(out / (k + ".tif"), v, g)
    print(f"{valid.sum()} of {temp.size} grid cells retained before AOI clipping")
    return valid


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    x = sub.add_parser("search")
    x.add_argument("--bbox", type=float, nargs=4, required=True)
    x.add_argument("--version", choices=["002", "003"], required=True)
    for k in ["start", "end", "out"]:
        x.add_argument("--" + k, required=True)
    x = sub.add_parser("fetch")
    x.add_argument("catalog")
    x.add_argument("scene")
    x.add_argument("out", type=Path)
    x = sub.add_parser("screen")
    x.add_argument("prefix")
    x.add_argument("out", type=Path)
    x.add_argument("--strict", action="store_true")
    a = p.parse_args()
    if a.action == "search":
        with session() as s:
            rows = search(s, a.bbox, a.start, a.end, a.version)
        table(a.out, rows, ["scene", "utc", "orbit", "tile", *LAYERS])
        Path(a.out).with_suffix(".assets.json").write_text(json.dumps(rows, indent=2))
    elif a.action == "fetch":
        rows = [
            i for i in json.loads(Path(a.catalog).read_text()) if i["scene"] == a.scene
        ]
        if len(rows) != 1:
            p.error("Select one catalogue scene")
        download(rows[0], a.out)
    else:
        screen([a.prefix + "_" + b + ".tif" for b in LAYERS], a.out, a.strict)


if __name__ == "__main__":
    main()
