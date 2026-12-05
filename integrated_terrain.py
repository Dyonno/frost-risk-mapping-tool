"""Integrated experimental terrain CAP mapping on aligned management grids."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from cap_terrain import features, classify
from valley_drainage import escape_depth, drainage_classes

def aggregate(classes, transform, crs, cell, origin_x, origin_y):
    """Area-weighted class fractions; missing and outside coverage not zero risk."""
    h,w=classes.shape
    left,top=transform.c,transform.f
    right,bottom=left+w*transform.a,top+h*transform.e
    x=origin_x+math.floor((left-origin_x)/cell)*cell
    y=origin_y+math.ceil((top-origin_y)/cell)*cell
    cols=math.ceil((right-x)/cell); rows=math.ceil((y-bottom)/cell)
    dst_transform=from_origin(x,y,cell,cell)
    # Pad source with zeros to cover full target footprint, so partial edge
    # coverage is measured against full destination area rather than overlap.
    pad=math.ceil(cell/transform.a)+2
    src_transform=transform*rasterio.Affine.translation(-pad,-pad)
    valid=np.isfinite(classes)
    def avg(a):
        dst=np.zeros((rows,cols),dtype=np.float32)
        reproject(np.pad(a.astype(np.float32),pad),dst,src_transform=src_transform,
                  src_crs=crs,dst_transform=dst_transform,dst_crs=crs,
                  resampling=Resampling.average)
        return dst
    coverage=avg(valid)
    fractions=[]
    for k in range(4):
        a=avg(valid&(classes==k))
        fractions.append(np.divide(a,coverage,out=np.full_like(a,np.nan),where=coverage>1e-6))
    return dst_transform, coverage, np.stack(fractions)

def run(dem_path, output_dir, radius, rank_limit, slope_limit, tolerance, origin_x, origin_y, grids=(36,72)):
    if not all(np.isfinite(v) for v in (origin_x,origin_y)) or any(not np.isfinite(g) or g<=0 for g in grids):
        raise ValueError("Invalid grid parameters")
    with rasterio.open(dem_path) as src:
        t=src.transform; crs=src.crs
        if src.count!=1 or crs is None or not crs.is_projected or crs.linear_units.lower() not in ("metre","meter","m"):
            raise ValueError("Projected single-band metric DEM required")
        if t.b or t.d or t.a<=0 or t.e>=0 or not np.isclose(t.a,-t.e):
            raise ValueError("North-up square metric cells required")
        z=src.read(1,masked=True).astype(float).filled(np.nan)
    f=features(z,t.a,radius)
    cap=classify(f,rank_limit,slope_limit)
    depth,uncertain=escape_depth(z)
    classes=drainage_classes(cap,depth,tolerance)
    if not np.isfinite(classes).any():
        raise ValueError("No supported terrain cells; supply buffered DEM")
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    def write(name,a,tf):
        if a.ndim==2: a=a[None,:,:]
        with rasterio.open(out/(name+".tif"),"w",driver="GTiff",width=a.shape[2],height=a.shape[1],count=a.shape[0],dtype="float32",crs=crs,transform=tf,nodata=-9999,compress="deflate") as dst:
            dst.write(np.where(np.isfinite(a),a,-9999).astype(np.float32))
            dst.update_tags(status="experimental",meaning="terrain proxy; not frost probability")
    for name,a in {**f,"escape_depth_m":depth,"outlet_uncertain":np.where(np.isfinite(z),uncertain.astype(float),np.nan),"cap_drainage_class":classes}.items():
        write(name,a,t)
    for g in grids:
        tf,coverage,frac=aggregate(classes,t,crs,g,origin_x,origin_y)
        suffix=f"{g:g}m"
        write("coverage_"+suffix,coverage,tf)
        for k,name in enumerate(("not_favoured","indeterminate","open_candidate","enclosed_candidate")):
            write(name+"_fraction_"+suffix,frac[k],tf)
    manifest={"status":"experimental","dem":str(dem_path),"crs":str(crs),"native_resolution_m":t.a,"grids_m":list(grids),"origin":[origin_x,origin_y],"radius_m":radius,"rank_limit":rank_limit,"slope_limit_deg":slope_limit,"escape_tolerance_m":tolerance,"valid_native_fraction":float(np.isfinite(classes).mean()),"fraction_denominator":"valid classified area; use coverage for full cell denominator","limitations":["terrain proxy only","user supplied uncalibrated thresholds","boundary outlets depend on DEM extent; buffer and sensitivity tests required","no paddock clipping or temperature modelling"]}
    (out/"integrated_manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dem",required=True);p.add_argument("--output-dir",required=True)
    for name in ("radius","rank-limit","slope-limit","tolerance","origin-x","origin-y"):
        p.add_argument("--"+name,required=True,type=float)
    p.add_argument("--grids",nargs="+",type=float,default=[36,72])
    a=p.parse_args()
    print(json.dumps(run(a.dem,a.output_dir,a.radius,a.rank_limit,a.slope_limit,a.tolerance,a.origin_x,a.origin_y,a.grids),indent=2))
