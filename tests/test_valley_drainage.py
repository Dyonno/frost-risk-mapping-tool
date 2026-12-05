import numpy as np
import pytest
from valley_drainage import escape_depth, drainage_classes

def test_basin():
    z=np.full((9,9),10.); z[2:7,2:7]=2
    d,u=escape_depth(z)
    assert d[4,4]==8 and not u.any()

def test_open_valley():
    z=np.full((9,9),10.); z[:,4]=np.arange(9)
    d,u=escape_depth(z)
    assert np.all(d[:,4]==0)

def test_flat():
    d,u=escape_depth(np.ones((9,9)))
    assert np.all(d==0)

def test_saddle():
    z=np.full((9,9),10.); z[2:7,2:7]=2; z[:3,4]=5
    d,u=escape_depth(z)
    assert d[4,4]==3

def test_missing_outlet():
    z=np.full((9,9),10.); z[2:7,2:7]=2; z[4,4]=np.nan
    d,u=escape_depth(z)
    assert u[3,4] and np.isnan(d[3,4]) and np.isnan(d[4,4])

def test_classes():
    np.testing.assert_equal(drainage_classes([0,1,2,2,2],[0,0,0,3,np.nan],1),[0,1,2,3,np.nan])

def test_invalid():
    with pytest.raises(ValueError): escape_depth(np.full((3,3),np.nan))
