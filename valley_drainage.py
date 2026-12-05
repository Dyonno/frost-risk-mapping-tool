"""Priority-flood terrain escape-depth diagnostic (not an airflow model)."""
import heapq
import numpy as np

def escape_depth(dem):
    """Minimum uphill barrier to a raster boundary, using 8-neighbour paths.
    Missing cells are conservatively treated as possible outlets; return an
    uncertainty mask where results depend on that assumption.
    """
    z=np.asarray(dem,dtype=float)
    if z.ndim!=2 or min(z.shape)<3:
        raise ValueError("Expected 2D DEM at least 3x3")
    valid=np.isfinite(z)
    if not valid.any():
        raise ValueError("No valid elevation")
    h,w=z.shape
    def flood(open_missing):
        level=np.full(z.shape,np.inf)
        heap=[]
        for y,x in np.argwhere(valid):
            edge=y==0 or x==0 or y==h-1 or x==w-1
            if open_missing:
                edge=edge or not valid[max(0,y-1):y+2,max(0,x-1):x+2].all()
            if edge:
                level[y,x]=z[y,x]
                heapq.heappush(heap,(z[y,x],int(y),int(x)))
        while heap:
            cost,y,x=heapq.heappop(heap)
            if cost!=level[y,x]:
                continue
            for dy in (-1,0,1):
                for dx in (-1,0,1):
                    a,b=y+dy,x+dx
                    if (dy or dx) and 0<=a<h and 0<=b<w and valid[a,b]:
                        q=max(cost,z[a,b])
                        if q<level[a,b]:
                            level[a,b]=q
                            heapq.heappush(heap,(q,a,b))
        return level
    lo,hi=flood(True),flood(False)
    uncertain=valid & (~np.isfinite(hi) | (hi>lo+1e-8))
    depth=np.full(z.shape,np.nan)
    good=valid & ~uncertain & np.isfinite(lo)
    depth[good]=np.maximum(0,lo[good]-z[good])
    return depth,uncertain

def drainage_classes(cap,depth,tolerance_m):
    """0 not CAP candidate, 1 indeterminate, 2 open CAP candidate,
    3 enclosed CAP candidate. Tolerance is user-selected, not calibrated."""
    cap=np.asarray(cap,dtype=float); depth=np.asarray(depth,dtype=float)
    if cap.shape!=depth.shape or not np.isfinite(tolerance_m) or tolerance_m<0:
        raise ValueError("Invalid shapes or tolerance")
    out=np.full(cap.shape,np.nan)
    valid=np.isfinite(cap)&np.isfinite(depth)
    out[valid & (cap==0)]=0
    out[valid & (cap==1)]=1
    out[valid & (cap==2) & (depth<=tolerance_m)]=2
    out[valid & (cap==2) & (depth>tolerance_m)]=3
    return out
