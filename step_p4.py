import sys
sys.dont_write_bytecode = True
"""Step P4 — PS-only leave-self-out Gaussian high-pass slope inversion (212 tuples) + 32 forward Stockdon/MHW configs (INV-06). Zero RTK."""
import itertools
import numpy as np, pandas as pd
import config_v3 as C
import geom_v3 as G

BETA_GRID = np.round(np.arange(0.020, 0.2001, 0.002), 3)
ARMS = ["NMB_PF07", "NEG_NDWI_PF07"]
ADS = [25.0, 12.0]
AD_TAG = {25.0: "AD25", 12.0: "AD12"}
SLOPES = ["PS_ONLY", "GENERIC_0042"]
WAVES = {"TIDE_ONLY": 0.0, "SETUP_035": 1.0, "TWL_K020": 0.20, "TWL_K050": 0.50}
GRAV = 9.80665


def clusters(d):
    d = d.sort_values("t_strip_utc")
    tn = d.t_strip_utc.astype("datetime64[ns, UTC]").astype("int64").to_numpy() / 1e9
    ud, xr, zt = d.utc_date.to_numpy(), d.x_raw_m.to_numpy(float), d.z_tide_navd88_m.to_numpy(float)
    out, cur = [], [0]
    for i in range(1, len(d)):
        if ud[i] != ud[i - 1] or (tn[i] - tn[i - 1]) > 7200.0:
            out.append(cur); cur = []
        cur.append(i)
    if len(d): out.append(cur)
    return [(tn[c].mean(), float(np.median(xr[c])), float(np.median(zt[c])), ud[c[0]]) for c in out]


def fit_slope(d):
    res = dict(n_clusters_total=0, n_clusters_supported=0, n_unique_dates_supported=0, std_z_tilde_m=None, std_x_tilde_m=None,
               r0_highfreq=None, r_best_highfreq=None, var_ratio_after_before=None, tan_beta_fitted=None,
               tan_beta_final=C.PRIOR_SLOPE, slope_method="GENERIC_FALLBACK", fallback_reason="")
    cl = clusters(d) if len(d) else []
    n = len(cl); res["n_clusters_total"] = n
    if n == 0:
        res["fallback_reason"] = "LOW_CLUSTERS"; return res
    t = np.array([c[0] for c in cl]) / 86400.0; x = np.array([c[1] for c in cl]); z = np.array([c[2] for c in cl])
    dt = t[:, None] - t[None, :]
    Wm = np.exp(-dt ** 2 / (2 * 10.0 ** 2)); np.fill_diagonal(Wm, 0.0)
    Wk = Wm.sum(1); S = np.flatnonzero(Wk >= 1.0)
    res["n_clusters_supported"] = len(S); res["n_unique_dates_supported"] = len({cl[k][3] for k in S})
    if len(S) < 10: res["fallback_reason"] = "LOW_CLUSTERS"; return res
    if res["n_unique_dates_supported"] < 10: res["fallback_reason"] = "LOW_DATES"; return res
    xt = x[S] - (Wm[S] @ x) / Wk[S]; zt = z[S] - (Wm[S] @ z) / Wk[S]
    sz, sx = float(np.std(zt)), float(np.std(xt)); res["std_z_tilde_m"], res["std_x_tilde_m"] = sz, sx
    if sz < 0.20: res["fallback_reason"] = "LOW_STD_Z"; return res
    if sx < 0.50: res["fallback_reason"] = "LOW_X_STD"; return res
    r0 = float(np.corrcoef(xt, zt)[0, 1]); res["r0_highfreq"] = r0
    if r0 > -0.15: res["fallback_reason"] = "WEAK_R0"; return res
    J, rs = [], []
    for b in BETA_GRID:
        xc = xt + zt / b; sd = float(np.std(xc))
        r = 0.0 if (not np.isfinite(sd) or sd < 1e-9) else float(np.corrcoef(xc, zt)[0, 1])
        rs.append(r); J.append(abs(r) + 5.0 * (b - C.PRIOR_SLOPE) ** 2)
    j = int(np.argmin(J)); bh = float(BETA_GRID[j])
    res["tan_beta_fitted"], res["r_best_highfreq"] = bh, rs[j]
    res["var_ratio_after_before"] = float(np.var(xt + zt / bh) / np.var(xt))
    if res["var_ratio_after_before"] >= 0.90: res["fallback_reason"] = "HIGH_VAR_RATIO"; return res
    if abs(rs[j]) > abs(r0) - 0.10: res["fallback_reason"] = "INSUFF_R_DROP"; return res
    if np.isclose(bh, 0.200): res.update(slope_method="PS_HIGHFREQ_CLAMPED_STEEP", tan_beta_final=0.200)
    elif np.isclose(bh, 0.020): res.update(slope_method="PS_HIGHFREQ_CLAMPED_FLAT", tan_beta_final=0.020)
    else: res.update(slope_method="PS_HIGHFREQ_INVERSION", tan_beta_final=bh)
    return res


def main():
    with C.v3_lock(), C.rtk_guard():
        C.begin_step(4)
        C.assert_no_rtk_static([__file__])
        C.verify_bronze(False)
        tr = G.load_transects(); tids = tr.transect_id.tolist()
        raw = pd.read_parquet(C.OUT["silver_sl"] / "ps_raw_waterlines_v3.parquet")
        ok = raw[raw.qc_status == "OK"]
        srows = []
        for arm, ad, tid in itertools.product(ARMS, ADS, tids):
            d = ok[(ok.index_arm == arm) & (ok.along_dist_m == ad) & (ok.transect_id == tid)]
            srows.append(dict(index_arm=arm, along_dist_m=ad, transect_id=tid, **fit_slope(d)))
        sl = pd.DataFrame(srows)
        assert len(sl) == 212
        for c in ["std_z_tilde_m", "std_x_tilde_m", "r0_highfreq", "r_best_highfreq", "var_ratio_after_before", "tan_beta_fitted"]:
            sl[c] = sl[c].astype(float)
        can = sl[(sl.index_arm == "NMB_PF07") & (sl.along_dist_m == 25.0)]
        n_inv = int(can.slope_method.str.startswith("PS_HIGHFREQ").sum())
        C.log(f"[P4] slope methods all arms: {sl.slope_method.value_counts().to_dict()}; canonical PS_HIGHFREQ={n_inv}/53; reasons={sl.fallback_reason.value_counts().to_dict()}")
        # waves
        wv = pd.read_parquet(C.REPO_ROOT / C.P_WAVES)
        wv["time_utc"] = pd.to_datetime(wv.time_utc, utc=True)
        ok_w = np.isfinite(wv.hs_m) & np.isfinite(wv.tp_s) & (wv.hs_m > 0.05) & (wv.hs_m < 20.0) & (wv.tp_s > 1.0) & (wv.tp_s < 30.0)
        wv = wv[ok_w].sort_values("time_utc")[["time_utc", "hs_m", "tp_s"]].drop_duplicates("time_utc")
        strips = raw[["strip_id", "utc_date", "t_strip_utc", "z_tide_navd88_m"]].drop_duplicates("strip_id").sort_values("t_strip_utc")
        a = strips.copy(); a["t_strip_utc"] = a.t_strip_utc.astype("datetime64[ns, UTC]")
        wv["time_utc"] = wv.time_utc.astype("datetime64[ns, UTC]")
        m = pd.merge_asof(a, wv.rename(columns={"time_utc": "t_wave"}), left_on="t_strip_utc", right_on="t_wave",
                          direction="nearest", tolerance=pd.Timedelta(seconds=7200))
        m = m[["strip_id", "hs_m", "tp_s"]]
        base = raw.merge(m, on="strip_id", how="left")
        out = []
        slp = sl.set_index(["index_arm", "along_dist_m", "transect_id"]).tan_beta_final
        for arm, ad, sm, wm in itertools.product(ARMS, ADS, SLOPES, WAVES):
            d = base[(base.index_arm == arm) & (base.along_dist_m == ad)].copy()
            tb = d.set_index(["index_arm", "along_dist_m", "transect_id"]).index.map(slp).to_numpy(float) if sm == "PS_ONLY" else np.full(len(d), C.PRIOR_SLOPE)
            L0 = GRAV * d.tp_s.to_numpy(float) ** 2 / (2 * np.pi); hs = d.hs_m.to_numpy(float)
            setup = 0.35 * tb * np.sqrt(hs * L0)
            r2 = 1.1 * (setup + 0.5 * np.sqrt(hs * L0 * (0.563 * tb ** 2 + 0.004)))
            z = d.z_tide_navd88_m.to_numpy(float)
            zwl = z if wm == "TIDE_ONLY" else (z + setup if wm == "SETUP_035" else z + WAVES[wm] * r2)
            xr = d.x_raw_m.to_numpy(float)
            xm = xr + (zwl - C.Z_MHW) / tb
            cid = f"{arm}__{AD_TAG[ad]}__{sm}__{wm}"
            out.append(pd.DataFrame(dict(strip_id=d.strip_id.values, utc_date=d.utc_date.values, t_strip_utc=d.t_strip_utc.values, config_id=cid,
                                         index_arm=arm, along_dist_m=ad, slope_mode=sm, wave_mode=wm, k_wave=WAVES[wm],
                                         is_canonical=(cid == "NMB_PF07__AD25__PS_ONLY__TIDE_ONLY"), transect_id=d.transect_id.values,
                                         x_raw_m=xr, z_tide_navd88_m=z, hs_m=hs, tp_s=d.tp_s.to_numpy(float), setup_m=setup, r2_runup_m=r2,
                                         tan_beta_used=tb, x_mhw_m=xm)))
        mh = pd.concat(out, ignore_index=True)
        mh["t_strip_utc"] = pd.to_datetime(mh.t_strip_utc, utc=True).astype("datetime64[us, UTC]")
        assert mh.config_id.nunique() == 32 and mh.drop_duplicates("config_id").is_canonical.sum() == 1
        assert mh.duplicated(["strip_id", "config_id", "transect_id"]).sum() == 0
        assert len(sl) == 212
        C.log(f"[P4] mhw rows={len(mh)} finite x_mhw={int(mh.x_mhw_m.notna().sum())}")
        # P4 gate (spec): >=15 of 53 canonical transects with PS_HIGHFREQ_* slope
        rd = C.run_dir("p4")
        try:
            sl.to_parquet(rd / "ps_slopes_v3.parquet", index=False)
            mh.to_parquet(rd / "ps_mhw_shorelines_v3.parquet", index=False)
            assert n_inv >= 15, f"P4 gate: only {n_inv}/53 canonical transects with PS_HIGHFREQ slope"
            C.publish({rd / "ps_slopes_v3.parquet": C.OUT["silver_sl"] / "ps_slopes_v3.parquet",
                       rd / "ps_mhw_shorelines_v3.parquet": C.OUT["silver_sl"] / "ps_mhw_shorelines_v3.parquet"}, "p4")
        finally:
            C.safe_rmtree(rd)
        C.log("[P4] OK")


if __name__ == "__main__":
    main()
