"""Derive native-resolution terrain diagnostics from a buffered metric DEM."""

import argparse
import heapq
from pathlib import Path

import numpy as np
from pyproj import CRS
from scipy.ndimage import gaussian_filter, maximum_filter

from .geo import grid, raster, write


def derive(elev, dx, dy, radius=1000):
    if not np.isfinite(elev).all() or min(dx, dy) <= 0 or radius < np.hypot(dx, dy):
        raise ValueError(
            "Need complete buffered DEM and positive cell size with radius >= diagonal"
        )
    z = gaussian_filter(elev.astype(float), 1)
    H, W = z.shape
    D = [
        (i, j, np.hypot(i * dy, j * dx))
        for i in (-1, 0, 1)
        for j in (-1, 0, 1)
        if i or j
    ]
    edge = np.ones_like(z, bool)
    edge[1:-1, 1:-1] = False
    seen = edge.copy()
    heap = [(z[i, j], i, j) for i, j in zip(*np.where(edge))]
    heapq.heapify(heap)
    f = z.copy()
    parent = np.arange(z.size).reshape(z.shape)
    order = []
    while heap:
        h, i, j = heapq.heappop(heap)
        order.append(i * W + j)
        for di, dj, _ in D:
            u, v = i + di, j + dj
            if 0 <= u < H and 0 <= v < W and not seen[u, v]:
                seen[u, v] = 1
                parent[u, v] = i * W + j
                f[u, v] = max(h, z[u, v])
                heapq.heappush(heap, (f[u, v], u, v))
    best = np.zeros_like(z)
    idx = np.arange(z.size).reshape(z.shape)
    for i, j, d in D:
        g = (f - np.roll(f, (-i, -j), (0, 1))) / d
        m = (g > best) & ~edge
        parent[m] = idx[m] + i * W + j
        best[m] = g[m]
    p = parent.ravel()
    area = np.full(z.size, dx * dy / 1e4)
    for i in reversed(order):
        if p[i] != i:
            area[p[i]] += area[i]
    slope = np.hypot(*np.gradient(z, dy, dx))
    enc = np.zeros_like(z)
    for i, j, d in D:
        enc += (
            np.maximum.reduce(
                [
                    np.maximum(0, (np.roll(z, (-i * k, -j * k), (0, 1)) - z) / (k * d))
                    for k in range(1, int(radius / d) + 1)
                ]
            )
            / 8
        )

    def hand(th):
        ref = f.flatten()
        for i in order:
            if area[i] < th:
                ref[i] = ref[p[i]]
        return f - ref.reshape(z.shape)

    A = area.reshape(z.shape)
    pool = np.log(A * 10000 / np.sqrt(dx * dy) / np.maximum(slope, 0.001))
    # np.roll is only valid on the interior. Discard all unsupported margins.
    sy, sx = [int(np.ceil(max(750, radius) / res)) + 4 for res in (dy, dx)]
    if H <= 2 * sy or W <= 2 * sx:
        raise ValueError("Insufficient buffer for terrain neighbourhood")
    interior = np.zeros_like(edge)
    interior[sy:-sy, sx:-sx] = True
    gy, gx = np.gradient(z, dy, dx)
    aspect = np.where(slope > 1e-10, np.degrees(np.arctan2(-gx, gy)) % 360, np.nan)
    features = {
        "Elevation_m": elev,
        "Slope_pct": slope * 100,
        "Aspect_deg": aspect,
        "Upslope_ha": A,
        "Valley_depth_m": maximum_filter(
            z, size=(2 * int(750 / dy) + 1, 2 * int(750 / dx) + 1)
        )
        - z,
        "Enclosure_pct": enc * 100,
        "Pooling_index": pool,
        "Fill_depth_m": f - z,
    }
    for limit in (10, 25, 50):
        features[f"HAND_{limit}ha_m"] = hand(limit)
    return {k: np.where(interior, v, np.nan) for k, v in features.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dem")
    p.add_argument("directory", type=Path)
    p.add_argument("--radius", type=float, default=1000)
    a = p.parse_args()
    g = grid(a.dem)
    t = g["transform"]
    crs = CRS(g["crs"])
    if (
        not crs.is_projected
        or crs.axis_info[0].unit_conversion_factor != 1
        or t.b
        or t.d
    ):
        p.error("Require a north-up, projected metre grid")
    for k, v in derive(raster(a.dem, g), t.a, -t.e, a.radius).items():
        write(a.directory / (k + ".tif"), v, g)


if __name__ == "__main__":
    main()
