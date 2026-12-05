"""Lundquist-inspired CAP terrain features, experimental WA adaptation.
Reference: https://doi.org/10.1029/2008JD009879
Not a reproduction: rank/slope boundary not verified; user must supply
candidate thresholds. Valley TAF diagnostic is not an automatic correction.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import rasterio
from scipy.ndimage import minimum_filter

def features(dem, resolution, radius):
    z = np.asarray(dem, dtype=float)
    if z.ndim != 2 or min(z.shape) < 3 or not np.isfinite(resolution) or resolution <= 0 or not np.isfinite(radius) or radius <= 0:
        raise ValueError("Expected 2D DEM and positive metric resolution/radius")
    n = max(1, round(radius / resolution))
    if min(z.shape) <= 2*n:
        raise ValueError("DEM too small for radius; supply buffered terrain")
    h,w = z.shape
    valid = np.isfinite(z)
    support = minimum_filter(valid.astype(np.uint8), size=2*n+1, mode="constant", cval=0).astype(bool)
    gy,gx = np.gradient(z,resolution)
    slope = np.degrees(np.arctan(np.hypot(gx,gy)))
    core = z[n:h-n,n:w-n]
    count = np.zeros(core.shape, dtype=np.int64)
    # Exact strict lower-neighbour rank, square neighbourhood as in paper.
    # O(radius_pixels² * raster cells); tile large areas externally with halo.
    for dy in range(-n,n+1):
        for dx in range(-n,n+1):
            if dx or dy:
                count += z[n+dy:h-n+dy,n+dx:w-n+dx] < core
    rank = np.full(z.shape,np.nan)
    rank[n:h-n,n:w-n] = count / ((2*n+1)**2-1)
    # Signed multi-scale curvature proxy: negative in concavities.
    # Equal directional weighting, not claimed to reproduce Liston/Elder equation.
    curv = np.full(z.shape,np.nan)
    acc = np.zeros(core.shape)
    for dy,dx in ((0,-n),(0,n),(-n,0),(n,0),(-n,-n),(-n,n),(n,-n),(n,n)):
        acc += (core-z[n+dy:h-n+dy,n+dx:w-n+dx])/(resolution*np.hypot(dx,dy))
    curv[n:h-n,n:w-n] = acc/8
    return {k:np.where(support,a,np.nan) for k,a in
            {"slope_deg":slope,"elevation_rank":rank,"curvature_proxy":curv}.items()}

def classify(f, rank_limit, slope_limit):
    """Candidate rules only; thresholds are explicit user choices.
    0 = terrain not favouring CAP, 1 = indeterminate, 2 = potential CAP.
    No claim that class 0 is frost-free.
    """
    if not 0 < rank_limit <= 1 or not 0 < slope_limit <= 90:
        raise ValueError("Invalid candidate thresholds")
    s,r,c = (f[k] for k in ("slope_deg","elevation_rank","curvature_proxy"))
    valid = np.isfinite(s)&np.isfinite(r)&np.isfinite(c)
    result = np.full(s.shape,np.nan)
    result[valid] = 1
    result[valid & ((s>30)|(c>0))] = 0
    result[valid & (s<=min(slope_limit,30)) & (r<rank_limit) & (c<0)] = 2
    return result

def valley_taf(width_m, depth_m, area_m2):
    """Cross-section TAF = width * depth / enclosed area.
    Requires independently delineated cross-sections; no routing implied.
    """
    vals=np.asarray([width_m,depth_m,area_m2],dtype=float)
    if not np.isfinite(vals).all() or np.any(vals<=0) or area_m2>width_m*depth_m:
        raise ValueError("Invalid valley cross-section geometry")
    return float(width_m*depth_m/area_m2)

def run(dem_path, output_dir, radius, rank_limit, slope_limit):
    with rasterio.open(dem_path) as src:
        t=src.transform
        if src.count!=1 or src.crs is None or not src.crs.is_projected or src.crs.linear_units.lower() not in ("metre","meter","m"):
            raise ValueError("Supply single-band projected DEM in metres")
        if t.b or t.d or t.a<=0 or t.e>=0 or not np.isclose(t.a,-t.e):
            raise ValueError("North-up square metric cells required")
        dem=src.read(1,masked=True).astype(float).filled(np.nan)
        profile=src.profile.copy()
    f=features(dem,t.a,radius)
    f["cap_candidate"]=classify(f,rank_limit,slope_limit)
    if not np.isfinite(f["cap_candidate"]).any():
        raise ValueError("No valid supported cells")
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    profile.update(driver="GTiff",dtype="float32",count=1,nodata=-9999.,compress="deflate")
    for key,a in f.items():
        with rasterio.open(out/(key+".tif"),"w",**profile) as dst:
            dst.write(np.where(np.isfinite(a),a,-9999).astype("float32"),1)
            dst.update_tags(model="CAP_candidate_v0.1",status="experimental")
    manifest={"source":str(dem_path),"radius_requested_m":radius,"radius_effective_m":max(1,round(radius/t.a))*t.a,"rank_limit":rank_limit,"slope_limit_deg":slope_limit,"pixel_size_m":t.a,"valid_fraction":float(np.isfinite(f["cap_candidate"]).mean()),"classes":{"0":"not favoured","1":"indeterminate","2":"potential CAP"},"limitations":["not validated","curvature proxy and candidate rules not exact published equations","no automatic valley TAF correction","no frost probability","DEM vertical units assumed metres","native grid only; 36/72 m aggregation pending"]}
    (out/"cap_manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dem",required=True)
    p.add_argument("--output-dir",required=True)
    p.add_argument("--radius-m",required=True,type=float,help="Estimate half local ridge-to-ridge spacing; test sensitivity")
    p.add_argument("--rank-limit",required=True,type=float)
    p.add_argument("--slope-limit",required=True,type=float)
    a=p.parse_args()
    print(json.dumps(run(a.dem,a.output_dir,a.radius_m,a.rank_limit,a.slope_limit),indent=2))
