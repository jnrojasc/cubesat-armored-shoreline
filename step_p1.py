import sys
sys.dont_write_bytecode = True
"""Step P1 — clean-priority strip_id assembly, disk-bounded 0.05 px masked NCC (+AROSICS comparator), SSIM gate,
cloud buffer, ROI usability (INV-03)."""
import json
import numpy as np, pandas as pd, rasterio
from scipy.ndimage import shift as nd_shift, binary_erosion, binary_dilation, distance_transform_edt
from skimage.morphology import disk
from skimage.metrics import structural_similarity
import config_v3 as C
import geom_v3 as G

B4IDX = [1, 3, 5, 7]  # B2 Blue, B4 GreenII, B6 Red, B8 NIR


def load_item(iid):
    with rasterio.open(C.RAW_DIR / f"{iid}_sr8b.tif") as s:
        sr = np.clip(s.read().astype(np.float32) / 10000.0, 0.0, 1.5)
    with rasterio.open(C.RAW_DIR / f"{iid}_udm9b.tif") as s:
        q = s.read()
    return sr, q  # q: Q1..Q8, fp


def assemble(frames):
    """Per-pixel clean-priority average. frames: list of (sr[8,H,W], q[9,H,W])."""
    H, W = frames[0][0].shape[1:]
    sr_c = np.zeros((8, H, W), np.float32); n_c = np.zeros((H, W), np.float32)
    sr_v = np.zeros((8, H, W), np.float32); n_v = np.zeros((H, W), np.float32)
    q8_v = np.zeros((H, W), np.uint8)
    for sr, q in frames:
        fp = q[8] == 1
        clean = fp & (q[0] == 1) & (q[7] == 0)
        sr_c += sr * clean; n_c += clean
        sr_v += sr * fp; n_v += fp
        q8_v = np.maximum(q8_v, np.where(fp, q[7], 0)).astype(np.uint8)
    anyc, anyv = n_c > 0, n_v > 0
    out = np.where(anyc, sr_c / np.maximum(n_c, 1), np.where(anyv, sr_v / np.maximum(n_v, 1), 0.0)).astype(np.float32)
    fp_s = anyv.astype(np.uint8); q1_s = anyc.astype(np.uint8); q8_s = np.where(anyc, 0, np.where(anyv, q8_v, 0)).astype(np.uint8)
    return out, fp_s, q1_s, q8_s


def pearson(a, b):
    a = a.astype(np.float64); b = b.astype(np.float64)
    a -= a.mean(); b -= b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d > 1e-12 else -2.0


class Shifter:
    def __init__(self, ref, ps, vref, vps):
        self.ref, self.vref = ref, vref
        self.psz = np.where(vps, ps, 0.0).astype(np.float32); self.vps = vps.astype(np.float32)

    def at(self, sr, sc):
        num = nd_shift(self.psz, (sr, sc), order=1, cval=0.0)
        den = nd_shift(self.vps, (sr, sc), order=1, cval=0.0)
        sv = den >= 0.99
        return num, den, sv

    def r(self, sr, sc):
        num, den, sv = self.at(sr, sc)
        m = self.vref & sv
        if m.sum() < 1500:
            return -2.0
        return pearson(self.ref[m], num[m] / np.maximum(den[m], 1e-6))


def ncc_search(sh):
    best = (-3.0, 0.0, 0.0)
    for a in range(-5, 6):
        for b in range(-5, 6):
            if np.hypot(a, b) <= 5.0:
                r = sh.r(a, b)
                if r > best[0]: best = (r, float(a), float(b))
    for step, rad in ((0.25, 0.75), (0.05, 0.25)):
        r0, ar, ac = best
        for da in np.arange(-rad, rad + 1e-9, step):
            for db in np.arange(-rad, rad + 1e-9, step):
                a, b = round(ar + da, 4), round(ac + db, 4)
                if np.hypot(a, b) <= 5.0 + 1e-9:
                    r = sh.r(a, b)
                    if r > best[0] + 1e-12: best = (r, a, b)
    return best  # r, shift_row, shift_col


def arosics_candidate(ref, ps, vref, vps, g):
    try:
        from arosics import COREG
        from geoarray import GeoArray
        gt = (g["xmin"], 3.0, 0.0, g["ymax"], 0.0, -3.0)
        prj = rasterio.crs.CRS.from_epsg(C.EPSG).to_wkt()
        r_ = np.where(vref, ref, -9999.0).astype(np.float32); t_ = np.where(vps, ps, -9999.0).astype(np.float32)
        edt = distance_transform_edt(vref & vps)
        yy, xx = np.unravel_index(np.argmax(edt), edt.shape)
        wp = (g["xmin"] + (xx + 0.5) * 3.0, g["ymax"] - (yy + 0.5) * 3.0)
        cr = COREG(GeoArray(r_, gt, prj, nodata=-9999.0), GeoArray(t_, gt, prj, nodata=-9999.0), ws=(32, 32), wp=wp,
                   max_shift=5, max_iter=5, align_grids=False, resamp_alg_deshift="nearest", q=True, progress=False,
                   CPUs=1)
        cr.calculate_spatial_shifts()
        if getattr(cr, "success", False) is True:
            m = cr.coreg_info["corrected_shifts_map"]
            return float(m["x"]), float(m["y"])
    except Exception:  # noqa
        pass
    return None


def norm01(a, M):
    lo, hi = np.percentile(a[M], [2, 98])
    return np.where(M, np.clip((a - lo) / (hi - lo), 0.0, 1.0), 0.5).astype(np.float64)


def warp(sr, fp, q1, q8, sr_, sc_):
    fpf = fp.astype(np.float32)
    bands = []
    fp2 = nd_shift(fp, (sr_, sc_), order=0, cval=0).astype(np.uint8)
    q1s = nd_shift(q1, (sr_, sc_), order=0, cval=0).astype(np.uint8)
    q8s = nd_shift(q8, (sr_, sc_), order=0, cval=0).astype(np.uint8)
    den = nd_shift(fpf, (sr_, sc_), order=1, cval=0.0)
    for b in sr:
        num = nd_shift(np.where(fp == 1, b, 0.0).astype(np.float32), (sr_, sc_), order=1, cval=0.0)
        bands.append(np.where(fp2 == 1, np.clip(num / np.maximum(den, 1e-6), 0.0, 1.5), 0.0))
    return np.stack(bands).astype(np.float32), fp2, q1s, q8s


def write_tif(path, arr, g, dtype):
    arr = arr if arr.ndim == 3 else arr[None]
    tmp = path.with_name(f".{path.name}.tmp_{__import__('os').getpid()}")
    with rasterio.open(tmp, "w", driver="GTiff", height=g["H"], width=g["W"], count=arr.shape[0], dtype=dtype,
                       crs=f"EPSG:{C.EPSG}", transform=g["transform"]) as d:
        d.write(arr.astype(dtype))
    __import__("os").replace(tmp, path)


def process_strip(strip_id, items, g, ref, s2cs, vref0, inland, in_roi, tides_t, tides_z):
    frames = [load_item(i) for i in items.item_id]
    sr8, fp, q1, q8 = assemble(frames)
    ts = items.acquired_utc
    assert items.satellite_id.nunique() == 1 and (ts.max() - ts.min()).total_seconds() <= 15.0
    t_strip = pd.Timestamp(int(np.mean([t.value for t in ts])), tz="UTC")
    ps_b4, ps_b6, ps_b8 = sr8[3], sr8[5], sr8[7]
    vps = inland & (fp == 1) & (q1 == 1) & (q8 == 0) & (ps_b6 > 0) & (((ps_b4 - ps_b8) / (ps_b4 + ps_b8 + 1e-6)) <= 0.10)
    vref = vref0
    n_common = int((vref & vps).sum())
    rec = dict(strip_id=strip_id, utc_date=t_strip.strftime("%Y-%m-%d"), t_strip_utc=t_strip.floor("us"),
               satellite_id=str(items.satellite_id.iloc[0]), n_frames=len(items),
               item_ids_json=json.dumps(sorted(items.item_id)), estimator_method="MASKED_NCC_005PX",
               n_common_urban_px=n_common, cand_dx_m=0.0, cand_dy_m=0.0, applied_dx_m=0.0, applied_dy_m=0.0,
               r_before=None, r_after=None, ssim_before=None, ssim_after=None)
    sr_, sc_ = 0.0, 0.0
    if n_common < 1500:
        rec.update(estimator_method="SKIPPED_LOW_URBAN", gate_decision="REJECTED_ZERO_SHIFT", reject_reason="LOW_URBAN_PX")
    else:
        rows = np.where((vref | vps).any(1))[0]; cols = np.where((vref | vps).any(0))[0]
        r0, r1, c0, c1 = max(rows[0] - 8, 0), rows[-1] + 9, max(cols[0] - 8, 0), cols[-1] + 9
        sl = (slice(r0, r1), slice(c0, c1))
        refc, psc, vrc, vpc = ref[sl], ps_b6[sl], vref[sl], vps[sl]
        sh = Shifter(refc, psc, vrc, vpc)
        r_ncc, a, b = ncc_search(sh)
        cand = (a, b); method = "MASKED_NCC_005PX"
        edt_max = distance_transform_edt(vrc & vpc).max()
        if edt_max >= 12.0:
            ar = arosics_candidate(refc, psc, vrc, vpc, dict(g, xmin=g["xmin"] + c0 * 3.0, ymax=g["ymax"] - r0 * 3.0))
            if ar is not None and np.hypot(*ar) <= 15.0:
                a2, b2 = -ar[1] / 3.0, ar[0] / 3.0  # map dx,dy -> (row,col) shift
                r_ar = sh.r(a2, b2)
                if r_ar > r_ncc:
                    cand, method, r_ncc = (a2, b2), "AROSICS_WS32", r_ar
        sr_, sc_ = cand
        rec["estimator_method"] = method
        cdx, cdy = sc_ * 3.0, -sr_ * 3.0
        rec["cand_dx_m"], rec["cand_dy_m"] = float(cdx), float(cdy)
        num, den, sv = sh.at(sr_, sc_)
        shifted = np.where(sv, num / np.maximum(den, 1e-6), np.nan)
        Mc = vrc & vpc & sv
        Ms = binary_erosion(Mc, structure=np.ones((7, 7), bool))
        if Ms.sum() < 1500:
            rec.update(gate_decision="REJECTED_ZERO_SHIFT", reject_reason="LOW_URBAN_PX"); sr_ = sc_ = 0.0
        elif any(np.percentile(x[Mc], 98) - np.percentile(x[Mc], 2) <= 1e-4 for x in (refc, psc, shifted)):
            rec.update(gate_decision="REJECTED_ZERO_SHIFT", reject_reason="LOW_CONTRAST"); sr_ = sc_ = 0.0
        else:
            rb, ra = pearson(refc[Mc], psc[Mc]), pearson(refc[Mc], shifted[Mc])
            nr = norm01(refc, Mc)
            sb = float(structural_similarity(nr, norm01(psc, Mc), data_range=1.0, win_size=7, full=True)[1][Ms].mean())
            sa = float(structural_similarity(nr, norm01(np.nan_to_num(shifted), Mc), data_range=1.0, win_size=7, full=True)[1][Ms].mean())
            hyp = float(np.hypot(cdx, cdy))
            rec.update(r_before=rb, r_after=ra, ssim_before=sb, ssim_after=sa)
            if hyp > 15.0:
                rec.update(gate_decision="REJECTED_ZERO_SHIFT", reject_reason="EXCEEDS_15M", r_after=rb, ssim_after=sb); sr_ = sc_ = 0.0
            elif ra > rb + 0.001 and sa > sb:
                rec.update(gate_decision="APPLIED", reject_reason="", applied_dx_m=float(cdx), applied_dy_m=float(cdy))
            elif hyp < 0.25 and rb >= 0.85:
                rec.update(gate_decision="NO_SHIFT_NEEDED", reject_reason="ALREADY_ALIGNED", r_after=rb, ssim_after=sb); sr_ = sc_ = 0.0
            else:
                rec.update(gate_decision="REJECTED_ZERO_SHIFT", reject_reason="NO_R_OR_SSIM_GAIN", r_after=rb, ssim_after=sb); sr_ = sc_ = 0.0
    if rec["gate_decision"] != "APPLIED":
        sr_ = sc_ = 0.0
    sr4_in = sr8[B4IDX]
    if sr_ == 0.0 and sc_ == 0.0:
        sr4, fp2, q1s, q8s = np.where(fp[None] == 1, sr4_in, 0.0).astype(np.float32), fp, q1, q8
    else:
        sr4, fp2, q1s, q8s = warp(sr4_in, fp, q1, q8, sr_, sc_)
    in_fp = fp2 == 1
    cf = in_fp & ((q1s == 0) | (q8s != 0))
    dil = binary_dilation(cf, structure=disk(3))
    valid_clear = in_fp & ~dil
    nroi = in_roi.sum()
    rec["roi_valid_frac"] = float((in_fp & in_roi).sum() / nroi)
    rec["roi_clear_dilated_frac"] = float((valid_clear & in_roi).sum() / nroi)
    rec["usable"] = bool(rec["roi_clear_dilated_frac"] >= 0.80)
    # tide interpolation w/ gap guard
    tn = t_strip.value
    j = np.searchsorted(tides_t, tn)
    if j == 0 or j >= len(tides_t) or (tides_t[j] - tides_t[j - 1]) > 18.0 * 60e9:
        raise RuntimeError(f"tide bracket gap >18 min at {t_strip}")
    rec["z_tide_navd88_m"] = float(np.interp(tn, tides_t, tides_z))
    p4, pm = C.STRIP_DIR / f"{strip_id}_sr4b.tif", C.STRIP_DIR / f"{strip_id}_mask.tif"
    write_tif(p4, sr4, g, "float32"); write_tif(pm, np.stack([in_fp, valid_clear]).astype(np.uint8), g, "uint8")
    rec["sr4b_sha256"], rec["mask_sha256"] = C.sha256(p4), C.sha256(pm)
    return rec


def main():
    with C.v3_lock(), C.rtk_guard():
        C.begin_step(1)
        C.assert_no_rtk_static([__file__])
        C.verify_bronze(False)
        g = G.grid_spec(); in_roi = G.roi_mask(g); tr = G.load_transects()
        s, w = G.s_w_grid(g, tr)
        inland = G.inland_urban_zone(in_roi, s)
        with rasterio.open(C.CACHE / "ref_urban_s2_b4_3m.tif") as d:
            ref, cs = d.read(1), d.read(2)
        vref0 = inland & (cs == 1.0) & (ref > 0.0)
        man = pd.read_parquet(C.OUT["bronze"] / "ps_16b_item_manifest.parquet")
        td = pd.read_parquet(C.OUT["bronze"] / "noaa_9410230_verified_utc.parquet")
        tt = td.time_utc.astype("datetime64[ns, UTC]").astype("int64").to_numpy(); tz = td.z_tide_navd88_m.to_numpy()
        recs = []
        for k, (sid, items) in enumerate(man.groupby("strip_id")):
            recs.append(process_strip(sid, items, g, ref, cs, vref0, inland, in_roi, tt, tz))
            r = recs[-1]
            C.log(f"[P1] {k+1}/46 {sid} {r['gate_decision']:>18} {r['reject_reason']:<18} d=({r['applied_dx_m']:.2f},{r['applied_dy_m']:.2f}) "
                  f"r={r['r_before']}->{r['r_after']} clear={r['roi_clear_dilated_frac']:.2f} usable={r['usable']}")
        df = pd.DataFrame(recs)
        assert len(df) == 46
        ok = df.r_before.notna()
        assert (df.r_after[ok] >= df.r_before[ok] - 1e-12).all()
        nz = df.gate_decision != "APPLIED"
        assert ((df.applied_dx_m[nz] == 0) & (df.applied_dy_m[nz] == 0)).all()
        df["t_strip_utc"] = pd.to_datetime(df.t_strip_utc, utc=True).astype("datetime64[us, UTC]")
        rd = C.run_dir("p1")
        try:
            df.to_parquet(rd / "strip_qa_v3.parquet", index=False)
            C.publish({rd / "strip_qa_v3.parquet": C.OUT["silver_models"] / "strip_qa_v3.parquet"}, "p1")
        finally:
            C.safe_rmtree(rd)
        C.log(f"[P1] OK strips=46 usable={int(df.usable.sum())} decisions={df.gate_decision.value_counts().to_dict()}")


if __name__ == "__main__":
    main()
