import sys
sys.dont_write_bytecode = True
"""Step P3 — 2D ribbon, shared-bin threshold (SAND_WATER_1TO1 -> THIN_BEACH_GENERIC), true-NaN contours, 6-state QC (INV-05)."""
import numpy as np, pandas as pd, rasterio
from scipy.ndimage import minimum_filter, binary_dilation, gaussian_filter1d
from skimage.measure import find_contours
from skimage.morphology import disk
from skimage.filters import threshold_otsu
from shapely.geometry import Polygon
from rasterio import features
import config_v3 as C
import geom_v3 as G

ARMS = ["NMB_PF07", "NEG_NDWI_PF07"]
ALONG = {25.0: 6, 12.0: 3}


def im_wi_for(arm, sr4):
    B, Gr, N = sr4[0].astype(np.float64), sr4[1].astype(np.float64), sr4[3].astype(np.float64)
    if arm == "NMB_PF07":
        return N - B
    s = N + Gr
    return np.where(s >= 1e-6, (N - Gr) / np.where(s >= 1e-6, s, 1.0), np.nan)


def corridor(g, tr, xe):
    L = tr.transect_length_m.to_numpy(float)
    o = np.c_[tr.origin_x, tr.origin_y]; u = np.c_[tr.ux, tr.uy]; t = np.c_[tr.tx, tr.ty]
    o = np.vstack([o[0] - 30.0 * t[0], o, o[-1] + 30.0 * t[-1]])
    u = np.vstack([u[0], u, u[-1]]); Lg = np.r_[L[0], L, L[-1]]; xg = np.r_[xe[0], xe, xe[-1]]
    assert o[0, 1] > o[1, 1] > o[-2, 1] > o[-1, 1]
    land = [o[k] + np.clip(xg[k] - 50.0, -9.0, Lg[k]) * u[k] for k in range(len(o))]
    sea = [o[k] + np.clip(xg[k] + 50.0, 0.0, Lg[k]) * u[k] for k in range(len(o) - 1, -1, -1)]
    poly = Polygon(land + sea).buffer(0)
    return features.rasterize([(poly, 1)], out_shape=(g["H"], g["W"]), transform=g["transform"], fill=0, dtype="uint8").astype(bool)


def modes(vw, vs, lo, hi):
    bins = np.linspace(lo, hi, 151)
    hw, _ = np.histogram(vw, bins=bins); hs, _ = np.histogram(vs, bins=bins)
    ctr = 0.5 * (bins[:-1] + bins[1:])
    return hw, hs, ctr[np.argmax(gaussian_filter1d(hw.astype(float), 1.5))], ctr[np.argmax(gaussian_filter1d(hs.astype(float), 1.5))]


def threshold(wi, cls, fvp, corr):
    base = fvp & corr & np.isfinite(wi)
    buf = base & binary_dilation(cls == 1, structure=disk(15))
    vsand, vwater = wi[buf & (cls == 1)], wi[buf & (cls == 3)]
    ns, nw = len(vsand), len(vwater)
    if ns >= 100 and nw >= 100:
        rng = np.random.default_rng(42); n = min(ns, nw)
        sb = rng.choice(vsand, n, replace=False); wb = rng.choice(vwater, n, replace=False)
        joint = np.concatenate([wb, sb]); p1, p99 = np.percentile(joint, [1, 99])
        if p99 > p1 + 1e-5:
            hw, hs, W, S = modes(wb, sb, p1, p99)
            if hw.sum() >= 50 and hs.sum() >= 50 and S > W + 0.01:
                return W + 0.70 * (S - W), "SAND_WATER_1TO1", ns, nw
    vec = wi[base & (cls != 2) & (cls != 255)]
    if len(vec) >= 100 and np.percentile(vec, 99) - np.percentile(vec, 1) > 1e-5:
        to = threshold_otsu(vec); vw, vs = vec[vec < to], vec[vec >= to]
        if len(vw) >= 20 and len(vs) >= 20:
            lo = min(np.percentile(vw, 1), np.percentile(vs, 1)); hi = max(np.percentile(vw, 99), np.percentile(vs, 99))
            if hi > lo + 1e-5:
                hw, hs, W, S = modes(vw, vs, lo, hi)
                if hw.sum() >= 18 and hs.sum() >= 18 and S > W + 0.01:
                    return W + 0.70 * (S - W), "THIN_BEACH_GENERIC", ns, nw
    return np.nan, "FAILED", ns, nw


def contour_points(wi, mask_bad, t, g):
    arr = np.where(mask_bad, np.nan, wi)
    fin = np.isfinite(arr)
    segs = find_contours(np.where(fin, arr, 0.0), t, mask=fin)
    xs, ys = [], []
    for c in segs:
        if len(c) < 2: continue
        d = np.hypot(np.diff(c[:, 0]), np.diff(c[:, 1])).sum() * 3.0
        if d >= 30.0:
            xs.append(g["xmin"] + (c[:, 1] + 0.5) * 3.0); ys.append(g["ymax"] - (c[:, 0] + 0.5) * 3.0)
    if not xs: return np.empty(0), np.empty(0)
    return np.concatenate(xs), np.concatenate(ys)


def main():
    with C.v3_lock(), C.rtk_guard():
        C.begin_step(3)
        C.assert_no_rtk_static([__file__])
        C.verify_bronze(False)
        g = G.grid_spec(); in_roi = G.roi_mask(g); tr = G.load_transects()
        qa = pd.read_parquet(C.OUT["silver_models"] / "strip_qa_v3.parquet")
        us = qa[qa.usable].sort_values(["t_strip_utc", "strip_id"])
        assert len(us) >= 20
        rows = []
        for k, r in enumerate(us.itertuples()):
            with rasterio.open(C.STRIP_DIR / f"{r.strip_id}_sr4b.tif") as s: sr4 = s.read()
            with rasterio.open(C.STRIP_DIR / f"{r.strip_id}_mask.tif") as s: vc = s.read(2).astype(bool)
            with rasterio.open(C.STRIP_DIR / f"{r.strip_id}_class_oof.tif") as s: cls = s.read(1)
            fvp = minimum_filter(vc.astype(np.uint8), size=5, mode="constant", cval=0) == 1
            z = r.z_tide_navd88_m
            xe = np.clip(tr.usgs_beach_width_m.to_numpy(float) - (z - C.Z_MHW) / C.PRIOR_SLOPE, 0.0, tr.transect_length_m.to_numpy(float))
            corr = corridor(g, tr, xe)
            for arm in ARMS:
                wi = im_wi_for(arm, sr4)
                t, mode, ns, nw = threshold(wi, cls, fvp, corr)
                if np.isfinite(t):
                    bad = (~fvp) | (~corr) | (cls == 2) | (cls == 255)
                    px, py = contour_points(wi, bad, t, g)
                else:
                    px = py = np.empty(0)
                for ad, minp in ALONG.items():
                    for i, tt in tr.iterrows():
                        n_pts, std_p, rng_p, xr, qc = 0, np.nan, np.nan, np.nan, None
                        if not np.isfinite(t):
                            qc = "FAILED_THRESH"
                        else:
                            dx, dy = px - tt.origin_x, py - tt.origin_y
                            xc = dx * tt.ux + dy * tt.uy; ya = dx * tt.tx + dy * tt.ty
                            m = (np.abs(ya) <= ad) & (xc >= -9.0) & (xc <= tt.transect_length_m) & (np.abs(xc - xe[i]) <= 50.0)
                            xs = xc[m]; n_pts = int(m.sum())
                            if n_pts >= 1:
                                std_p, rng_p = float(np.std(xs)), float(np.ptp(xs))
                            if n_pts == 0: qc = "NO_CONTOUR"
                            elif n_pts < minp: qc = "LOW_PTS"
                            elif rng_p > 25.0: qc = "HIGH_RANGE"
                            elif std_p > 10.0: qc = "HIGH_STD"
                            else: qc, xr = "OK", float(np.median(xs))
                        rows.append(dict(strip_id=r.strip_id, utc_date=r.utc_date, t_strip_utc=r.t_strip_utc, index_arm=arm,
                                         along_dist_m=ad, transect_id=tt.transect_id, z_tide_navd88_m=z, x_expected_m=float(xe[i]),
                                         t_wi=None if not np.isfinite(t) else float(t), thresh_mode=mode, n_sand_strip=ns, n_water_strip=nw,
                                         n_pts_window=n_pts, std_pts_m=None if np.isnan(std_p) else std_p,
                                         range_pts_m=None if np.isnan(rng_p) else rng_p, x_raw_m=None if np.isnan(xr) else xr, qc_status=qc))
            ok = sum(1 for x in rows[-212:] if x["qc_status"] == "OK")
            C.log(f"[P3] {k+1}/{len(us)} {r.strip_id} OK={ok}/212 modes={ {a: m for a, m in [(arm, 0) for arm in ARMS]} if False else ''}")
        df = pd.DataFrame(rows)
        df["t_strip_utc"] = pd.to_datetime(df.t_strip_utc, utc=True).astype("datetime64[us, UTC]")
        can = df[(df.index_arm == "NMB_PF07") & (df.along_dist_m == 25.0)]
        yld = float((can.qc_status == "OK").mean())
        C.log(f"[P3] canonical yield={yld:.3f}; thresh_mode={df.drop_duplicates(['strip_id','index_arm']).groupby(['index_arm','thresh_mode']).size().to_dict()}; qc={can.qc_status.value_counts().to_dict()}")
        assert yld >= 0.55, f"P3 yield gate {yld:.3f} < 0.55"
        rd = C.run_dir("p3")
        try:
            df.to_parquet(rd / "ps_raw_waterlines_v3.parquet", index=False)
            C.publish({rd / "ps_raw_waterlines_v3.parquet": C.OUT["silver_sl"] / "ps_raw_waterlines_v3.parquet"}, "p3")
        finally:
            C.safe_rmtree(rd)
        C.log("[P3] OK")


if __name__ == "__main__":
    main()
