"""Synthetic checks for the eight research workflows. No network or farm files."""

import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import h5py
import numpy as np
import pytest
import rasterio as rio
import yaml

from frost_workflows import (
    common,
    dpird,
    ecostress,
    events,
    geo,
    himawari,
    sentinel,
    terrain,
    validate,
)


def test_station_pages_and_time():
    s = Mock()

    def page(offset, nxt):
        payload = {
            "metadata": {
                "collection": {"offset": offset, "limit": 1, "links": {"next": nxt}}
            },
            "collection": [offset],
        }
        return SimpleNamespace(status_code=200, json=lambda: payload)

    s.get.side_effect = [page(0, {"href": "next"}), page(1, None)]
    assert list(dpird.pages(s, "", "mock")) == [0, 1]
    assert s.get.call_args.kwargs["params"]["offset"] == 1
    assert not s.get.call_args.kwargs["allow_redirects"]
    a = {
        "period": {"year": 2024, "month": 9, "day": 2, "to": "2024-09-02T01:00:00Z"},
        "airTemperature": {"minTime": "2024-09-01T22:00:00Z", "min": 0},
    }
    row = dpird.parse({"stationCode": "A"}, a, "daily")
    assert row["min_c"] == 0 and row["min_time_awst"] == "2024-09-02T06:00:00+08:00"
    assert row["wind_3m_kmh"] is None


def test_winter_evening_and_dawn():
    wx = [
        {"interval": "daily", "date": f"2024-06-{n}", "min_c": t, "station": "A"}
        for n, t in [(21, 0), (22, 2), (23, 4), (24, None)]
    ]
    scenes = [
        {"utc": t, "scene": str(i)}
        for i, t in enumerate(
            ["2024-06-20T09:50:00Z", "2024-06-20T22:00:00Z", "2024-06-21T04:00:00Z"]
        )
    ]
    rows = list(events.match(wx, scenes, -33, 116))
    assert [r["scene"] for r in rows] == ["0", "1", ""]
    assert rows[0]["morning"] == date(2024, 6, 21)
    assert 0 < rows[1]["hours_to_sunrise"] < 3
    assert rows[-1]["status"] == "no pass"
    with pytest.raises(ValueError):
        common.utc("2024-06-21T08:00")


@pytest.fixture
def g():
    return {
        "height": 4,
        "width": 4,
        "crs": "EPSG:32750",
        "transform": rio.Affine(10, 0, 500000, 0, -10, 6400000),
    }


def test_geometry_and_grid(tmp_path, g):
    p = tmp_path / "shape.kml"
    p.write_text(
        "<kml><Polygon><outerBoundaryIs><LinearRing><coordinates>116,-33 116,-32 117,-32 117,-33 116,-33</coordinates></LinearRing></outerBoundaryIs><innerBoundaryIs><LinearRing><coordinates>116.1,-32.9 116.1,-32.8 116.2,-32.8 116.2,-32.9 116.1,-32.9</coordinates></LinearRing></innerBoundaryIs></Polygon></kml>"
    )
    poly = geo.boundary(p, g["crs"])
    assert len(poly.interiors) == 1
    assert geo.template(poly, g["crs"], 72, (0, 0))["transform"].c % 72 == 0
    f = tmp_path / "r.tif"
    geo.write(f, np.ones((4, 4)), g)
    with pytest.raises(ValueError, match="mismatch"):
        geo.raster(f, {**g, "transform": g["transform"] * rio.Affine.translation(1, 0)})


def test_qc(tmp_path, g):
    paths = [tmp_path / (name + ".tif") for name in ecostress.LAYERS]
    for path, row in zip(paths, [[273.15] * 4, [0, 1, 2, 0], [0, 0, 0, 1], [1] * 4]):
        geo.write(path, np.tile(row, (4, 1)), g)
    assert ecostress.screen(paths, tmp_path / "screen").sum() == 8
    assert ecostress.screen(paths, tmp_path / "screen", True).sum() == 4
    c = geo.raster(tmp_path / "screen" / "screened_C.tif", g)
    assert abs(c[0, 0]) < 0.001 and np.isnan(c[0, 1:]).all()


def test_download_rejects_redirect(monkeypatch, tmp_path):
    monkeypatch.setenv("EARTHDATA_TOKEN", "mock")
    s = Mock()
    from contextlib import nullcontext

    s.get.return_value = nullcontext(
        SimpleNamespace(
            is_redirect=True, headers={"Location": "https://example.org/file"}
        )
    )
    monkeypatch.setattr(ecostress, "session", lambda: nullcontext(s))
    row = {
        "scene": "ECOv002_L2T_LSTE_X",
        "LST": "https://data.lpdaac.earthdatacloud.nasa.gov/ECOv002_L2T_LSTE_X_LST.tif",
    }
    with pytest.raises(RuntimeError):
        ecostress.download(row, tmp_path)
    assert s.get.call_count == 1


def test_scl_and_aggregation(tmp_path, g, monkeypatch):
    a = np.ones((4, 4))
    scl = a * 4
    scl[0, 0] = 9
    z = sentinel.ndvi(a, 3 * a, scl, 0)
    assert np.isnan(z[0, 0]) and z[1, 1] == 0.5
    assert np.isfinite(sentinel.ndvi(a, 3 * a, scl, 1)).sum() == 4
    geo.write(tmp_path / "ndvi.tif", z, g)
    geo.write(tmp_path / "valid.tif", np.isfinite(z), g)
    coarse = {
        **g,
        "width": 2,
        "height": 2,
        "transform": g["transform"] * rio.Affine.scale(2),
    }
    f = tmp_path / "template.tif"
    out = tmp_path / "out.tif"
    geo.write(f, a[:2, :2], coarse)
    monkeypatch.setattr(
        sys, "argv", ["sentinel", "aggregate", str(tmp_path), str(f), str(out)]
    )
    sentinel.main()
    assert np.isnan(geo.raster(out, coarse)[0, 0])
    assert geo.raster(out, coarse)[0, 1] == 0.5


def test_terrain_gradient_and_buffer():
    z = np.tile(np.arange(100, dtype=float), (100, 1))
    result = terrain.derive(z, 30, 30)
    assert result["Aspect_deg"][50, 50] == pytest.approx(270)
    assert result["Slope_pct"][50, 50] == pytest.approx(100 / 30)
    assert np.isnan(result["Elevation_m"][0, 0])
    assert np.nanmin(result["HAND_10ha_m"]) >= 0
    z[40, 40] = np.nan
    with pytest.raises(ValueError):
        terrain.derive(z, 30, 30)


def test_validation_and_sign():
    x = np.arange(30.0).reshape(5, 6)
    y = x.copy()
    y[0] = np.nan
    pairs = [("a", y, None), ("b", x, None)]
    assert [i["n"] for i in validate.score({"x": x}, pairs)] == [24, 30]
    shared = validate.score({"x": x}, pairs, common=True)
    assert all(
        i["held_out_r"] == pytest.approx(1) and i["x_gap"] < 0 and i["n"] == 24
        for i in shared
    )
    with pytest.raises(ValueError):
        validate.score({"x": x}, pairs * 2)
    adjusted = validate.score({"x": x}, [(i, v, x % 4) for i, v, _ in pairs])
    assert adjusted[0]["x_rho"] == pytest.approx(1)


def test_himawari_decode(tmp_path):
    with h5py.File(tmp_path / "test.h5", "w") as f:
        f["latitude"] = [-32, -33]
        f["longitude"] = [116, 117]
        f["time"] = np.arange(144) * 10
        f["time"].attrs["units"] = "minutes since 2015-01-01 00:00:00"
        f["lst"] = np.full((144, 2, 2), 2800)
        f["lst"].attrs.update({"units": "K", "scale_factor": 0.1, "_FillValue": 0})
        f["lst"][0, 1, 0] = 0
        box = (115.9, -33.1, 116.1, -32.9)
        z = himawari.subset(f, date(2015, 1, 1), box)[3]
        assert z.shape == (144, 1, 1) and np.isnan(z[0, 0, 0]) and z[1, 0, 0] == 280
        with pytest.raises(ValueError):
            himawari.subset(f, date(2015, 1, 2), box)


def test_skill_index():
    root = Path(__file__).resolve().parents[1]
    index = (root / "AGENTS.md").read_text()
    for name in (
        "dpird-weather",
        "farm-geospatial-preparation",
        "satellite-event-matching",
        "sentinel2-imagery",
        "ecostress-acquisition",
        "terrain-analysis",
        "spatial-model-validation",
        "himawari-acquisition",
    ):
        path = Path(".agents/skills") / name / "SKILL.md"
        assert path.as_posix() in index
        _, header, body = (root / path).read_text().split("---", 2)
        meta = yaml.safe_load(header)
        assert (
            meta["name"] == name
            and meta["description"]
            and "python -m frost_workflows." in body
        )
