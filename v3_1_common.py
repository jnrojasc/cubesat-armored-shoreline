import sys
sys.dont_write_bytecode = True
"""v3_1_common.py — Shared multi-sensor grids, CoastSat 20-feature/PCA parity, polyline densification & hardened RTK blind guard.
Refs: docs/specs/DESIGN_multisensor_direct_waterline_v3_1.md (INV-00..INV-05, MIN-01..MIN-04).
"""
import contextlib
import json
import math
import os
import shutil
import uuid
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from affine import Affine
from rasterio import features
from rasterio.warp import Resampling, reproject
from scipy.ndimage import binary_dilation, uniform_filter
from shapely.geometry import Polygon
from sklearn.decomposition import PCA as SklearnPCA
from skimage.filters import threshold_otsu
from skimage.measure import find_contours
from skimage.morphology import disk, remove_small_objects

import config_v3 as C
import geom_v3 as G

PUBLIC_CACHE = C.SCRATCH_BASE / "v3_1_public_cache"
COASTSAT_MODELS_DIR = C.SCRATCH_BASE / "tools" / "CoastSat" / "classification" / "models"
SHA256_NN_S2 = "092cafa924e67474880d2c8a55afcfb14a323996bcea12b2adf94704410e7704"
SHA256_NN_L8 = "d778e4e5e63fc85e6412c4904c8ac5d8207e3be4b2ff9963eda7e656fb53f498"

Z_MLLW = -0.058
Z_MSL = 0.774
Z_MHW = 1.344
Z_MHHW = 1.566
PRIOR_SLOPE = 0.042
GRAV = 9.80665
SEASON_MONTHS = 213.0 / 30.4375  # Deterministic Oct 1, 2023 .. Apr 30, 2024 UTC (MIN-04)

RTK_PROFILES_PARQUET = C.OUT["gold"] / "oceanside_rtk_profiles_v3_1.parquet"

FORBIDDEN_RTK_SUBSTRINGS = (
    "OceansideWheelie",
    "oceanside_rtk_profiles",
    "oceanside_survey_mhw_positions",
    "RTK_FILE",
    "ground_truth_sandiego",
)

_RTK_GUARD_V31_ACTIVE = False
_HOOK_V31_INSTALLED = False


def _hook_v31(event, args):
    if _RTK_GUARD_V31_ACTIVE and event in ("open", "os.listdir", "os.scandir", "pathlib.Path.open") and args:
        target = str(args[0])
        for tok in FORBIDDEN_RTK_SUBSTRINGS:
            if tok in target:
                raise PermissionError(f"RTK access forbidden in blind step ({event}: {tok})")


@contextlib.contextmanager
def rtk_guard_v3_1():
    global _RTK_GUARD_V31_ACTIVE, _HOOK_V31_INSTALLED
    if not _HOOK_V31_INSTALLED:
        sys.addaudithook(_hook_v31)
        _HOOK_V31_INSTALLED = True
    prev, _RTK_GUARD_V31_ACTIVE = _RTK_GUARD_V31_ACTIVE, True
    try:
        yield
    finally:
        _RTK_GUARD_V31_ACTIVE = prev


def unlink_stale_rtk_profiles():
    """Close C++ pyarrow/duckdb audit-hook bypass before running any blind step (INV-01)."""
    RTK_PROFILES_PARQUET.unlink(missing_ok=True)


def assert_no_rtk_static_v3_1(files):
    for f in files:
        txt = Path(f).read_text(encoding="utf-8")
        for tok in FORBIDDEN_RTK_SUBSTRINGS:
            assert tok not in txt, f"Forbidden RTK token '{tok}' found in {f}"


def assert_no_tif_v3_1():
    """Verify zero .tif/.tiff or symlinks inside V3_ROOT and gist250-geoportal (MIN-03)."""
    roots = [C.V3_ROOT, C.REPO_ROOT / "gist250-geoportal"]
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if p.is_symlink() or p.suffix.lower() in {".tif", ".tiff"} or p.resolve().suffix.lower() in {".tif", ".tiff"}:
                raise PermissionError(f"Forbidden raster/symlink in synced folder: {p}")


def publish_v3_1(files: dict, step_tag: str):
    """Non-destructive v3.1 atomic publisher preserving v3.0 checkpoints (MIN-03)."""
    stage = C.V3_ROOT / f".staging_v31_{uuid.uuid4().hex}"
    try:
        stage.mkdir(parents=True)
        staged = {}
        for idx, (src, dst) in enumerate(files.items()):
            s = stage / f"{idx:03d}_{Path(dst).name}"
            shutil.copy2(src, s)
            assert C.sha256(s) == C.sha256(src), f"SHA-256 mismatch staging {src}"
            staged[s] = Path(dst)
        for s, dst in staged.items():
            dst.parent.mkdir(parents=True, exist_ok=True)
            for attempt in range(5):
                try:
                    os.replace(s, dst)
                    break
                except OSError:
                    if attempt == 4:
                        raise
                    import time
                    time.sleep(1.0)
        assert_no_tif_v3_1()
        C.CKPT.mkdir(parents=True, exist_ok=True)
        (C.CKPT / f"OK_step_v3_1_{step_tag}").write_text("ok", encoding="utf-8")
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def sanitize_json_obj(obj):
    """Convert non-finite floats to None for strict RFC 8259 JSON compliance (MIN-02)."""
    if isinstance(obj, dict):
        return {str(k): sanitize_json_obj(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json_obj(v) for v in obj]
    if isinstance(obj, (np.integer, int)) and not isinstance(obj, bool):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        val = float(obj)
        return val if math.isfinite(val) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    return obj


def dump_strict_json(obj, path: Path):
    clean = sanitize_json_obj(obj)
    txt = json.dumps(clean, indent=2, allow_nan=False)
    Path(path).write_text(txt, encoding="utf-8")


# ---------- Nested Multi-Scale Grids & Transect Zones (INV-00, INV-02) ----------

def grid_spec_px(px_m: float, pad_m: float = 30.0, snap_m: float = 30.0) -> dict:
    """Nested EPSG:26911 grid snapped to 30.0 m multiples so 30/15/10/3 m share exact corners."""
    poly, _ = G.load_roi_26911()
    b0, b1, b2, b3 = poly.bounds
    xmin = math.floor((b0 - pad_m) / snap_m) * snap_m
    ymin = math.floor((b1 - pad_m) / snap_m) * snap_m
    xmax = math.ceil((b2 + pad_m) / snap_m) * snap_m
    ymax = math.ceil((b3 + pad_m) / snap_m) * snap_m
    W = int(round((xmax - xmin) / px_m))
    H = int(round((ymax - ymin) / px_m))
    assert abs(xmin + W * px_m - xmax) < 1e-6 and abs(ymax - H * px_m - ymin) < 1e-6
    return dict(
        xmin=float(xmin), ymin=float(ymin), xmax=float(xmax), ymax=float(ymax),
        W=W, H=H, px_m=float(px_m),
        transform=Affine(float(px_m), 0.0, float(xmin), 0.0, -float(px_m), float(ymax)),
    )


def pixel_centers_px(g: dict):
    """Resolution-aware pixel center coordinates reading step from g['transform'] (MAJ-01)."""
    px_x = float(g["transform"].a)
    px_y = float(-g["transform"].e)
    assert px_x > 0 and px_y > 0
    cols = g["xmin"] + (np.arange(g["W"]) + 0.5) * px_x
    rows = g["ymax"] - (np.arange(g["H"]) + 0.5) * px_y
    return np.meshgrid(cols, rows)


def roi_mask_px(g: dict) -> np.ndarray:
    poly, _ = G.load_roi_26911()
    return features.rasterize(
        [(poly, 1)], out_shape=(g["H"], g["W"]), transform=g["transform"],
        fill=0, dtype="uint8", all_touched=False,
    ).astype(bool)


def load_transects_v3_1() -> pd.DataFrame:
    """Load 53 N-to-S transects with 1-based rank and NORTH_SANDY (1..26) vs SOUTH_ARMORED (27..53) (INV-02)."""
    tr = G.load_transects().copy()
    tr["transect_idx_n2s"] = np.arange(1, len(tr) + 1, dtype=int)
    tr["reach_zone"] = np.where(tr["transect_idx_n2s"] <= 26, "NORTH_SANDY", "SOUTH_ARMORED")
    y_north = float(tr.loc[tr["reach_zone"] == "NORTH_SANDY", "origin_y"].mean())
    y_south = float(tr.loc[tr["reach_zone"] == "SOUTH_ARMORED", "origin_y"].mean())
    assert y_north > y_south, f"N-to-S zone inversion: {y_north} <= {y_south}"
    assert tr.iloc[0]["transect_id"] == "CA_S019_T006"
    assert tr.iloc[25]["transect_id"] == "CA_S017_T060"
    assert tr.iloc[26]["transect_id"] == "CA_S017_T059"
    assert tr.iloc[52]["transect_id"] == "CA_S017_T033"
    return tr


def expected_waterline_pos(tr: pd.DataFrame, z_tide_m: float) -> np.ndarray:
    """Exact Modelo v3 step_p3.py tide-centered corridor center x_expected_i(t)."""
    return np.clip(
        tr["usgs_beach_width_m"].to_numpy(float) - (float(z_tide_m) - Z_MHW) / PRIOR_SLOPE,
        0.0,
        tr["transect_length_m"].to_numpy(float),
    )


def build_corridor_2d_px(g: dict, tr: pd.DataFrame, x_expected: np.ndarray, half_width_m: float = 50.0) -> np.ndarray:
    """Outward 30 m-extrapolated & -9 m landward-padded 2D ribbon rasterized on g (INV-02)."""
    ox = tr["origin_x"].to_numpy(float)
    oy = tr["origin_y"].to_numpy(float)
    ux = tr["ux"].to_numpy(float)
    uy = tr["uy"].to_numpy(float)
    tx = tr["tx"].to_numpy(float)
    ty = tr["ty"].to_numpy(float)
    L = tr["transect_length_m"].to_numpy(float)
    ox = np.r_[ox[0] - 30.0 * tx[0], ox, ox[-1] + 30.0 * tx[-1]]
    oy = np.r_[oy[0] - 30.0 * ty[0], oy, oy[-1] + 30.0 * ty[-1]]
    ux = np.r_[ux[0], ux, ux[-1]]
    uy = np.r_[uy[0], uy, uy[-1]]
    L = np.r_[L[0], L, L[-1]]
    xe = np.r_[x_expected[0], x_expected, x_expected[-1]]
    assert oy[0] > oy[1] > oy[-2] > oy[-1]
    lo = np.clip(xe - float(half_width_m), -9.0, L)
    hi = np.clip(xe + float(half_width_m), 0.0, L)
    land = np.c_[ox + lo * ux, oy + lo * uy]
    sea = np.c_[ox + hi * ux, oy + hi * uy][::-1]
    poly = Polygon(np.vstack([land, sea])).buffer(0)
    return features.rasterize(
        [(poly, 1)], out_shape=(g["H"], g["W"]), transform=g["transform"],
        fill=0, dtype="uint8", all_touched=True,
    ).astype(bool)


# ---------- Exact CoastSat 20-Feature, PCA Pansharpen & Classifier Contracts (INV-00) ----------

def load_verified_coastsat_clf(model_filename: str, expected_sha256: str):
    path = COASTSAT_MODELS_DIR / model_filename
    assert path.exists(), f"Missing CoastSat classifier: {path}"
    actual = C.sha256(path)
    assert actual == expected_sha256, f"SHA-256 mismatch on {model_filename}: {actual} != {expected_sha256}"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        clf = joblib.load(path)
    assert hasattr(clf, "coefs_") and clf.coefs_[0].shape == (20, 100)
    return clf


def nd_index_coastsat(im1: np.ndarray, im2: np.ndarray, cloud_mask: np.ndarray) -> np.ndarray:
    """Exact SDS_tools.nd_index((im1 - im2)/(im1 + im2), NaN on cloud_mask)."""
    out = np.full(im1.shape, np.nan, dtype=np.float64)
    valid = (~cloud_mask) & np.isfinite(im1) & np.isfinite(im2)
    denom = im1.astype(np.float64) + im2.astype(np.float64)
    ok = valid & (np.abs(denom) > 1e-12)
    out[ok] = (im1.astype(np.float64)[ok] - im2.astype(np.float64)[ok]) / denom[ok]
    return out


def std3_coastsat(image: np.ndarray) -> np.ndarray:
    """Exact NumPy/SciPy replica of SDS_tools.image_std(image, radius=1) without astropy."""
    arr = image.astype(np.float64)
    pad = np.pad(arr, 1, mode="reflect")
    fin = np.isfinite(pad)
    vals = np.where(fin, pad, 0.0)
    w = uniform_filter(fin.astype(np.float64), size=3, mode="nearest")
    s1 = uniform_filter(vals, size=3, mode="nearest")
    s2 = uniform_filter(vals * vals, size=3, mode="nearest")
    with np.errstate(invalid="ignore", divide="ignore"):
        m1 = np.where(w > 0, s1 / w, np.nan)
        m2 = np.where(w > 0, s2 / w, np.nan)
        var = np.maximum(0.0, m2 - m1 * m1)
        std = np.sqrt(var)
    std[~fin] = np.nan
    return std[1:-1, 1:-1]


def coastsat_20_features(im_ms5: np.ndarray, cloud_mask: np.ndarray) -> np.ndarray:
    """Exact 20 ordered features [0..19] matching SDS_shoreline.calculate_features."""
    assert im_ms5.ndim == 3 and im_ms5.shape[2] == 5
    B, G_, R, NIR, SWIR1 = [im_ms5[:, :, k].astype(np.float64) for k in range(5)]
    nir_g = nd_index_coastsat(NIR, G_, cloud_mask)
    swir_g = nd_index_coastsat(SWIR1, G_, cloud_mask)
    nir_r = nd_index_coastsat(NIR, R, cloud_mask)
    swir_nir = nd_index_coastsat(SWIR1, NIR, cloud_mask)
    b_r = nd_index_coastsat(B, R, cloud_mask)
    chans = [
        B, G_, R, NIR, SWIR1,
        nir_g, swir_g, nir_r, swir_nir, b_r,
        std3_coastsat(B), std3_coastsat(G_), std3_coastsat(R), std3_coastsat(NIR), std3_coastsat(SWIR1),
        std3_coastsat(nir_g), std3_coastsat(swir_g), std3_coastsat(nir_r), std3_coastsat(swir_nir), std3_coastsat(b_r),
    ]
    return np.stack(chans, axis=-1)


def classify_coastsat_nn(im_ms5: np.ndarray, cloud_mask: np.ndarray, clf, min_beach_px: int = 50) -> np.ndarray:
    """Returns uint8 class map: 1=Sand, 2=Whitewater, 3=Water, 0=Other, 255=Cloud/Invalid."""
    feat = coastsat_20_features(im_ms5, cloud_mask)
    H, W, _ = feat.shape
    flat = feat.reshape(H * W, 20)
    flat[np.isnan(flat)] = 1e-9
    cm = cloud_mask.reshape(H * W) | np.any(~np.isfinite(flat), axis=1)
    cls = np.full(H * W, 255, dtype=np.uint8)
    if int((~cm).sum()) > 0:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            pred = clf.predict(flat[~cm]).astype(np.uint8)
        cls[~cm] = pred
    im_cls = cls.reshape(H, W)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sand = remove_small_objects(im_cls == 1, min_size=int(min_beach_px), connectivity=2)
        water = remove_small_objects(im_cls == 3, min_size=int(min_beach_px), connectivity=2)
    im_cls[(im_cls == 1) & (~sand)] = 0
    im_cls[(im_cls == 3) & (~water)] = 0
    return im_cls


def hist_match_1d(source: np.ndarray, template: np.ndarray) -> np.ndarray:
    s_values, bin_idx, s_counts = np.unique(source, return_inverse=True, return_counts=True)
    t_values, t_counts = np.unique(template, return_counts=True)
    s_q = np.cumsum(s_counts).astype(np.float64)
    s_q /= s_q[-1]
    t_q = np.cumsum(t_counts).astype(np.float64)
    t_q /= t_q[-1]
    return np.interp(s_q, t_q, t_values)[bin_idx]


def upsample_masked_30_to_15(ms30: np.ndarray, valid30: np.ndarray, g30: dict, g15: dict) -> tuple[np.ndarray, np.ndarray]:
    """Corner-aligned normalized bilinear upsampling from 30.0 m to nested 15.0 m grid (CRIT-01, MIN-01)."""
    nb = ms30.shape[2]
    out = np.full((g15["H"], g15["W"], nb), np.nan, dtype=np.float64)
    w_src = valid30.astype(np.float32)
    w_dst = np.zeros((g15["H"], g15["W"]), dtype=np.float32)
    reproject(
        source=w_src, destination=w_dst,
        src_transform=g30["transform"], src_crs=f"EPSG:{C.EPSG}",
        dst_transform=g15["transform"], dst_crs=f"EPSG:{C.EPSG}",
        resampling=Resampling.bilinear,
    )
    valid15 = w_dst >= 0.50
    for b in range(nb):
        num_src = np.where(valid30, ms30[:, :, b], 0.0).astype(np.float32)
        num_dst = np.zeros((g15["H"], g15["W"]), dtype=np.float32)
        reproject(
            source=num_src, destination=num_dst,
            src_transform=g30["transform"], src_crs=f"EPSG:{C.EPSG}",
            dst_transform=g15["transform"], dst_crs=f"EPSG:{C.EPSG}",
            resampling=Resampling.bilinear,
        )
        out[:, :, b] = np.where(valid15 & (w_dst > 1e-5), num_dst / np.maximum(w_dst, 1e-5), np.nan)
    return out, valid15


def pca_pansharpen_landsat(ms15: np.ndarray, pan15: np.ndarray, cloud_mask15: np.ndarray) -> np.ndarray:
    """Exact SDS_preprocess.pansharpen on [B2, B3, B4] + 15 m bilinear [B5, B6]."""
    valid = (~cloud_mask15) & np.isfinite(pan15) & np.all(np.isfinite(ms15), axis=2)
    if int(valid.sum()) < 50:
        return ms15.copy()
    rgb = ms15[:, :, :3]
    vec = rgb[valid]
    pca = SklearnPCA()
    pcs = pca.fit_transform(vec)
    pcs[:, 0] = hist_match_1d(pan15[valid], pcs[:, 0])
    rgb_sharp = pca.inverse_transform(pcs)
    out = ms15.copy()
    out_rgb = np.full_like(rgb, np.nan)
    out_rgb[valid] = np.clip(rgb_sharp, 0.0, 1.5)
    out[:, :, :3] = out_rgb
    return out


# ---------- 2D Contouring, Polyline Densification & Scale-Aware QC (INV-02) ----------

def min_pts_for_scale(along_dist_m: float, px_m: float, densified: bool = False) -> int:
    """Exact INV-02 formula: 6 at 3m AD25 & densified 15/30m AD25; 3 at 3m AD12; 4 at 10m AD25."""
    eff_px = 3.0 if densified else float(px_m)
    return min(int(along_dist_m // 4.0), max(2, int(2.0 * along_dist_m // eff_px) - 1))


def qc_bounds_for_scale(along_dist_m: float, px_m: float, densified: bool = False) -> tuple[int, float, float]:
    m_pts = min_pts_for_scale(along_dist_m, px_m, densified=densified)
    max_std = max(10.0, 0.75 * float(px_m))
    max_rng = max(25.0, 1.50 * float(px_m))
    return m_pts, max_std, max_rng


def densify_polyline(seg_xy: np.ndarray, max_step_m: float = 3.0) -> np.ndarray:
    """Linearly densify polyline segments to <= max_step_m spacing (MAJ-02 / INV-02)."""
    if len(seg_xy) < 2:
        return seg_xy
    pieces = [seg_xy[0:1]]
    for i in range(len(seg_xy) - 1):
        p0, p1 = seg_xy[i], seg_xy[i + 1]
        d = float(np.hypot(p1[0] - p0[0], p1[1] - p0[1]))
        if d <= 1e-9:
            continue
        n_sub = max(1, int(math.ceil(d / float(max_step_m))))
        t = np.linspace(0.0, 1.0, n_sub + 1)[1:, None]
        pieces.append(p0[None, :] + t * (p1 - p0)[None, :])
    return np.vstack(pieces)


def extract_mndwi_contours_2d(
    im_ms5: np.ndarray,
    im_cls: np.ndarray,
    cloud_mask: np.ndarray,
    corridor_mask: np.ndarray,
    g: dict,
    min_length_sl: float = 30.0,
) -> tuple[list[np.ndarray], float]:
    """CoastSat find_wl_contours2: MNDWI=(SWIR1-G)/(SWIR1+G) (sand-positive), 1:1 Sand/Water Otsu."""
    mndwi = nd_index_coastsat(im_ms5[:, :, 4], im_ms5[:, :, 1], cloud_mask)
    buf_ext = binary_dilation(corridor_mask, disk(5)) & (~cloud_mask) & np.isfinite(mndwi)
    vec_sand = mndwi[buf_ext & (im_cls == 1)]
    vec_water = mndwi[buf_ext & (im_cls == 3)]
    rng = np.random.default_rng(42)
    t_mwi = np.nan
    if len(vec_sand) >= 15 and len(vec_water) >= 15:
        n_bal = min(len(vec_sand), len(vec_water))
        s_sub = rng.choice(vec_sand, n_bal, replace=False) if len(vec_sand) > n_bal else vec_sand
        w_sub = rng.choice(vec_water, n_bal, replace=False) if len(vec_water) > n_bal else vec_water
        joint = np.concatenate([w_sub, s_sub])
        if float(np.ptp(joint)) > 1e-5:
            t_mwi = float(threshold_otsu(joint))
    if not np.isfinite(t_mwi):
        generic = mndwi[corridor_mask & (~cloud_mask) & (im_cls != 2) & (im_cls != 255) & np.isfinite(mndwi)]
        if len(generic) >= 20 and float(np.ptp(generic)) > 1e-5:
            t_mwi = float(threshold_otsu(generic))
    if not np.isfinite(t_mwi):
        return [], np.nan

    # Verbatim CoastSat SDS_shoreline.py:505-510: im_cls==2 (Whitewater) is excluded from Otsu threshold estimation
    # above, NOT punched as NaN holes into the 10-30 m SWIR1 MNDWI contour surface.
    surf = mndwi.copy()
    surf[(~corridor_mask) | cloud_mask | (im_cls == 255)] = np.nan
    px_x = float(g["transform"].a)
    px_y = float(-g["transform"].e)
    densify = px_x >= 10.0
    segs = []
    for raw_c in find_contours(surf, t_mwi):
        fin = np.isfinite(raw_c).all(axis=1)
        idx = np.flatnonzero(fin)
        if len(idx) < 2:
            continue
        for chunk in np.split(idx, np.flatnonzero(np.diff(idx) != 1) + 1):
            if len(chunk) < 2:
                continue
            pts = raw_c[chunk]
            xy = np.c_[g["xmin"] + (pts[:, 1] + 0.5) * px_x, g["ymax"] - (pts[:, 0] + 0.5) * px_y]
            arc_len = float(np.hypot(np.diff(xy[:, 0]), np.diff(xy[:, 1])).sum())
            if arc_len >= min_length_sl:
                segs.append(densify_polyline(xy, max_step_m=3.0) if densify else xy)
    return segs, t_mwi


def intersect_contours_v3_1(
    segs: list[np.ndarray],
    t_wi: float,
    tr: pd.DataFrame,
    x_expected: np.ndarray,
    along_dist_m: float,
    px_m: float,
    corridor_half_m: float = 50.0,
) -> list[dict]:
    densified = float(px_m) >= 10.0
    m_pts, max_std, max_rng = qc_bounds_for_scale(along_dist_m, px_m, densified=densified)
    P = np.vstack(segs) if segs else np.empty((0, 2), dtype=np.float64)
    rows = []
    for i, r in tr.iterrows():
        if not np.isfinite(t_wi):
            rows.append(dict(transect_id=r.transect_id, transect_idx_n2s=int(r.transect_idx_n2s),
                             reach_zone=r.reach_zone, x_expected_m=float(x_expected[i]),
                             x_raw_m=np.nan, n_pts_window=0, std_pts_m=np.nan, range_pts_m=np.nan,
                             qc_status="FAILED_THRESH"))
            continue
        if len(P) == 0:
            rows.append(dict(transect_id=r.transect_id, transect_idx_n2s=int(r.transect_idx_n2s),
                             reach_zone=r.reach_zone, x_expected_m=float(x_expected[i]),
                             x_raw_m=np.nan, n_pts_window=0, std_pts_m=np.nan, range_pts_m=np.nan,
                             qc_status="NO_CONTOUR"))
            continue
        dx, dy = P[:, 0] - r.origin_x, P[:, 1] - r.origin_y
        xc = dx * r.ux + dy * r.uy
        ya = dx * r.tx + dy * r.ty
        sel = (
            (np.abs(ya) <= float(along_dist_m))
            & (xc >= 0.0)
            & (xc <= float(r.transect_length_m))
            & (np.abs(xc - float(x_expected[i])) <= float(corridor_half_m))
        )
        xs = xc[sel]
        n = int(len(xs))
        if n == 0:
            st, x_med, sd, rg = "NO_CONTOUR", np.nan, np.nan, np.nan
        else:
            sd, rg = float(np.std(xs, ddof=0)), float(np.ptp(xs))
            if n < m_pts:
                st, x_med = "LOW_PTS", np.nan
            elif rg > max_rng:
                st, x_med = "HIGH_RANGE", np.nan
            elif sd > max_std:
                st, x_med = "HIGH_STD", np.nan
            else:
                st, x_med = "OK", float(np.median(xs))
        rows.append(dict(transect_id=r.transect_id, transect_idx_n2s=int(r.transect_idx_n2s),
                         reach_zone=r.reach_zone, x_expected_m=float(x_expected[i]),
                         x_raw_m=x_med, n_pts_window=n, std_pts_m=sd, range_pts_m=rg,
                         qc_status=st))
    return rows
