"""Experimental terrain susceptibility index; not a temperature or probability model."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import uniform_filter
import rasterio

RADII = (100, 300, 700)
WEIGHTS = (0.25, 0.35, 0.40)

def terrain_index(dem, resolution, radii=RADII, weights=WEIGHTS):
    """Low relative elevation at multiple physical scales. Scores 0–100.
    Neutral=50; coefficients/scales are hypotheses, not calibrated.
    Strict full neighbourhood support excludes edges and missing terrain.
    """
    z = np.asarray(dem, dtype=float)
    if z.ndim != 2 or not np.isfinite(resolution) or resolution <= 0:
        raise ValueError("Expected 2D DEM and positive metre resolution")
    if len(radii) != len(weights) or not len(radii) or any(r <= 0 for r in radii) or any(w < 0 for w in weights) or not np.isclose(sum(weights), 1):
        raise ValueError("Positive radii and nonnegative weights summing to one required")
    valid = np.isfinite(z)
    total = np.zeros_like(z)
    support = valid.copy()
    features = {}
    for radius, weight in zip(radii, weights):
        n = max(1, int(np.ceil(radius / resolution)))
        size = 2*n+1
        fraction = uniform_filter(valid.astype(float), size=size, mode="constant", cval=0)
        safe = np.where(valid, z, 0)
        mean = uniform_filter(safe, size=size, mode="constant", cval=0) / np.maximum(fraction, 1e-12)
        sq = uniform_filter(safe**2, size=size, mode="constant", cval=0) / np.maximum(fraction, 1e-12)
        sd = np.sqrt(np.maximum(sq-mean**2, 0))
        rel = z-mean
        good = valid & (fraction >= 1-1e-9)
        support &= good
        # Fixed 2 m stabiliser prevents tiny DEM noise dominating flat terrain.
        score = 50 - 50*np.tanh(rel/np.maximum(sd, 2.0))
        total += weight*np.where(good, score, 0)
        features[f"relative_elevation_{radius}m"] = np.where(good, rel, np.nan)
        features[f"elevation_sd_{radius}m"] = np.where(good, sd, np.nan)
    return np.where(support, total, np.nan), features

def run(dem_path, output_dir):
    with rasterio.open(dem_path) as src:
        if src.crs is None or not src.crs.is_projected or src.crs.linear_units.lower() not in ("metre", "meter", "m"):
            raise ValueError("Supply a projected DEM with metre units, e.g. EPSG:7850")
        t = src.transform
        if t.b != 0 or t.d != 0 or t.a <= 0 or t.e >= 0 or not np.isclose(t.a, -t.e):
            raise ValueError("Supply north-up square metre pixels")
        if src.count != 1:
            raise ValueError("DEM must have one band")
        z = src.read(1, masked=True).astype(float).filled(np.nan)
        profile = src.profile.copy()
    score, features = terrain_index(z, t.a)
    if not np.isfinite(score).any():
        raise ValueError("No fully supported cells; provide a larger buffered DEM")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    profile.update(driver="GTiff", count=1, dtype="float32", nodata=-9999., compress="deflate")
    layers = {"susceptibility": score, **features}
    for name, layer in layers.items():
        with rasterio.open(out/(name+".tif"), "w", **profile) as dst:
            dst.write(np.where(np.isfinite(layer), layer, -9999).astype("float32"), 1)
            dst.update_tags(model="experimental_terrain_v0.1", interpretation="relative terrain index; not frost probability")
    manifest = {"model":"experimental_terrain_v0.1", "dem":str(dem_path), "pixel_size_m":t.a,
                "neighbourhood_half_width_m":RADII, "weights":WEIGHTS, "stabiliser_m":2,
                "valid_fraction":float(np.isfinite(score).mean()), "confidence":"uncalibrated",
                "limitations":["relative elevation proxy only; no drainage connectivity or weather",
                               "square neighbourhoods; edges and missing neighbourhoods masked",
                               "DEM vertical units assumed metres; user must verify"]}
    (out/"terrain_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dem", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.dem, args.output_dir), indent=2))
