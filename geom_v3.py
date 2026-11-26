import sys
sys.dont_write_bytecode = True
"""geom_v3.py — grid, transects, s_grid/w_grid, ROI mask (INV-02)."""
import math
import numpy as np
import pandas as pd
import geopandas as gpd
from affine import Affine
from rasterio import features
from shapely.geometry import Point
import config_v3 as C


def load_roi_26911():
    r = gpd.read_file(C.REPO_ROOT / C.P_ROI)
    r = r[r.beach == "Oceanside"].to_crs(C.EPSG)
    assert len(r) == 1
    return r.geometry.iloc[0], float(r.geometry.iloc[0].area) / 1e6


def grid_spec():
    poly, _ = load_roi_26911()
    b0, b1, b2, b3 = poly.bounds
    xmin = math.floor((b0 - C.PAD_M) / 3) * 3
    ymin = math.floor((b1 - C.PAD_M) / 3) * 3
    xmax = math.ceil((b2 + C.PAD_M) / 3) * 3
    ymax = math.ceil((b3 + C.PAD_M) / 3) * 3
    W, H = int((xmax - xmin) / 3), int((ymax - ymin) / 3)
    return dict(xmin=float(xmin), ymin=float(ymin), xmax=float(xmax), ymax=float(ymax), W=W, H=H,
                transform=Affine(3.0, 0.0, xmin, 0.0, -3.0, ymax))


def pixel_centers(g):
    cols = g["xmin"] + (np.arange(g["W"]) + 0.5) * 3.0
    rows = g["ymax"] - (np.arange(g["H"]) + 0.5) * 3.0
    return np.meshgrid(cols, rows)  # X[H,W], Y[H,W]


def roi_mask(g):
    poly, _ = load_roi_26911()
    return features.rasterize([(poly, 1)], out_shape=(g["H"], g["W"]), transform=g["transform"],
                              fill=0, dtype="uint8", all_touched=False).astype(bool)


def load_transects():
    """53 Oceanside transects, ordered north->south (INV-02). Returns DataFrame with ux,uy,tx,ty."""
    t = pd.read_parquet(C.REPO_ROOT / C.P_TRANSECTS)
    poly, _ = load_roi_26911()
    pts = gpd.GeoSeries([Point(x, y) for x, y in zip(t.origin_x, t.origin_y)], crs=C.EPSG)
    sel = t[pts.within(poly).values & t.qa_origin_ok.astype(bool).values].copy()
    assert len(sel) == 53, f"expected 53 Oceanside transects, got {len(sel)}"
    req = ["origin_x", "origin_y", "azimuth_deg", "usgs_beach_width_m", "transect_length_m"]
    assert np.isfinite(sel[req].to_numpy(float)).all()
    az = np.deg2rad(sel.azimuth_deg.to_numpy(float))
    ux, uy = np.sin(az), np.cos(az)
    um = np.array([ux.mean(), uy.mean()]); um /= np.linalg.norm(um)
    if (-um[1], um[0]) @ np.array([0.0, -1.0]) > 0:
        tx, ty = -uy, ux; tm = np.array([-um[1], um[0]])
    else:
        tx, ty = uy, -ux; tm = np.array([um[1], -um[0]])
    sel["ux"], sel["uy"], sel["tx"], sel["ty"] = ux, uy, tx, ty
    sel["along_south"] = sel.origin_x.to_numpy() * tm[0] + sel.origin_y.to_numpy() * tm[1]
    sel = sel.sort_values(["along_south", "transect_id"], kind="mergesort").reset_index(drop=True)
    assert sel.origin_y.iloc[0] > sel.origin_y.iloc[52], "transect ordering not north->south"
    return sel[["transect_id", "origin_x", "origin_y", "azimuth_deg", "usgs_beach_width_m",
                "transect_length_m", "ux", "uy", "tx", "ty"]]


def s_w_grid(g, tr):
    """s_grid (m seaward of toe of nearest bounded segment) and w_grid (usgs_beach_width of that transect)."""
    X, Y = pixel_centers(g)
    H, W = X.shape
    best = np.full((H, W), np.inf)
    s = np.zeros((H, W)); w = np.zeros((H, W))
    for i, r in tr.iterrows():
        dx, dy = X - r.origin_x, Y - r.origin_y
        cross = dx * r.ux + dy * r.uy
        a_lo, a_hi = -250.0, r.transect_length_m + 450.0
        tt = np.clip(cross, a_lo, a_hi)
        d = np.hypot(dx - tt * r.ux, dy - tt * r.uy)
        m = d < best  # strict < => smallest i wins ties
        best[m] = d[m]; s[m] = cross[m]; w[m] = r.usgs_beach_width_m
    return s, w


def inland_urban_zone(in_roi, s):
    return in_roi & (s <= -5.0)
