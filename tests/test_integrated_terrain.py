import numpy as np
from rasterio.transform import from_origin
from rasterio.crs import CRS
from integrated_terrain import aggregate

def test_aligned_fractions():
    z=np.array([[2,2,3,3],[2,2,3,3],[0,0,1,1],[0,0,1,1]],float)
    t,c,f=aggregate(z,from_origin(0,72,18,18),CRS.from_epsg(7850),36,0,0)
    assert c.shape==(2,2)
    np.testing.assert_allclose(c,1)
    np.testing.assert_allclose(f.sum(axis=0),1)
    assert f[2,0,0]==1 and f[3,0,1]==1
    _,c,f=aggregate(z,from_origin(0,72,18,18),CRS.from_epsg(7850),72,0,0)
    np.testing.assert_allclose(f[:,0,0],.25)

def test_missing_and_partial():
    z=np.array([[3,np.nan],[3,3]],float)
    _,c,f=aggregate(z,from_origin(0,36,18,18),CRS.from_epsg(7850),72,0,0)
    np.testing.assert_allclose(c,3/16)
    assert f[3,0,0]==1
