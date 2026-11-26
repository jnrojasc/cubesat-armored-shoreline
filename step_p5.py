import sys
sys.dont_write_bytecode = True
"""Step P5 — blind Scripps RTK validation (only step allowed to read RTK), ablation/sensitivity tables, DuckDB, figures, report (INV-07)."""
import itertools, json, re
import numpy as np, pandas as pd
import config_v3 as C

NAMES = ["pair_granularity", "filter_mode", "sample_scope", "config_id"]


def load_rtk():
    r = pd.read_csv(C.REPO_ROOT / C.RTK_FILE)
    r["survey_date"] = r.survey_date.astype(str).str[:10]
    r = r[(r.survey_date != "2023-10-29") & (r.n_points >= 5) & np.isfinite(r.insitu_mhw_cross_shore_m) & (r.insitu_mhw_cross_shore_m >= 0.0)]
    assert r.survey_date.nunique() == 6 and len(r) == 132 and r.transect_id.nunique() == 42, (r.survey_date.nunique(), len(r), r.transect_id.nunique())
    r["t_survey_utc"] = pd.to_datetime(r.survey_date + "T18:00:00Z", utc=True)
    return r[["survey_date", "t_survey_utc", "transect_id", "insitu_mhw_cross_shore_m"]]


def wave_flags(pairs, wv):
    t = wv.time_utc.astype("datetime64[ns, UTC]").astype("int64").to_numpy(); hs = wv.hs_m.to_numpy()
    res = {}
    for to, ts in pairs:
        lo = min(to, ts) - pd.Timedelta(hours=1); hi = max(to, ts) + pd.Timedelta(hours=1)
        a, b = np.searchsorted(t, lo.value, "left"), np.searchsorted(t, hi.value, "right")
        sub = t[a:b]
        padded = np.r_[lo.value, sub, hi.value]
        gap = np.diff(padded).max() / 1e9
        okw = (len(sub) >= 1) and gap <= 10800.0
        hm = float(hs[a:b].max()) if okw else np.nan
        res[(to, ts)] = (okw, hm, bool(okw and hm < 2.0))
    return res


def build_pairs(mh, rtk, W, usable_strips):
    mh = mh[mh.x_mhw_m.notna()].copy()
    mh["t_strip_utc"] = pd.to_datetime(mh.t_strip_utc, utc=True)
    out = []
    # STRIP
    s = mh.merge(rtk, on="transect_id")
    s["dt_hours"] = (s.t_strip_utc - s.t_survey_utc).dt.total_seconds() / 3600.0
    s = s[s.dt_hours.abs() <= W]
    s = s.assign(pair_granularity="STRIP", obs_key=s.strip_id, t_obs_utc=s.t_strip_utc, x_sat_mhw_m=s.x_mhw_m)
    out.append(s[["pair_granularity", "config_id", "obs_key", "utc_date", "t_obs_utc", "survey_date", "t_survey_utc", "dt_hours", "transect_id", "x_sat_mhw_m", "insitu_mhw_cross_shore_m"]])
    # DAILY
    tdaily = usable_strips.groupby("utc_date").t_strip_utc.apply(lambda x: pd.Timestamp(int(np.mean([pd.Timestamp(v).value for v in x])), tz="UTC"))
    d = mh.groupby(["utc_date", "config_id", "transect_id"]).x_mhw_m.median().rename("x_sat_mhw_m").reset_index()
    d["t_obs_utc"] = d.utc_date.map(tdaily)
    d = d.merge(rtk, on="transect_id")
    d["dt_hours"] = (d.t_obs_utc - d.t_survey_utc).dt.total_seconds() / 3600.0
    d = d[d.dt_hours.abs() <= W]
    d = d.assign(pair_granularity="DAILY", obs_key=d.utc_date)
    out.append(d[["pair_granularity", "config_id", "obs_key", "utc_date", "t_obs_utc", "survey_date", "t_survey_utc", "dt_hours", "transect_id", "x_sat_mhw_m", "insitu_mhw_cross_shore_m"]])
    p = pd.concat(out, ignore_index=True).rename(columns={"insitu_mhw_cross_shore_m": "x_rtk_mhw_m"})
    p["error_m"] = p.x_sat_mhw_m - p.x_rtk_mhw_m
    return p


def add_flags(p, wv):
    keys = list(set(zip(p.t_obs_utc, p.t_survey_utc)))
    f = wave_flags(keys, wv)
    p["wave_window_ok"] = [f[k][0] for k in zip(p.t_obs_utc, p.t_survey_utc)]
    p["hs_max_between_m"] = [f[k][1] for k in zip(p.t_obs_utc, p.t_survey_utc)]
    p["calm_pair"] = [f[k][2] for k in zip(p.t_obs_utc, p.t_survey_utc)]
    # intersections (per granularity,obs_key,survey,transect)
    p["arm"] = p.config_id.str.split("__").str[0]; p["ad"] = p.config_id.str.split("__").str[1]
    k = ["pair_granularity", "obs_key", "survey_date", "transect_id"]
    n32 = p.groupby(k).config_id.transform("nunique")
    n8 = p.groupby(k + ["arm", "ad"]).config_id.transform("nunique")
    p["in_all32_intersection"] = n32 == 32; p["in_wave_intersection"] = n8 == 8
    return p.drop(columns=["arm", "ad"])


def metrics(e, boot=False, tid=None):
    n = len(e)
    if n == 0:
        return dict(n_pairs=0, rmse_m=np.nan, mae_m=np.nan, bias_m=np.nan, median_ae_m=np.nan, rmse_ci95_lo_m=np.nan, rmse_ci95_hi_m=np.nan,
                    mae_ci95_lo_m=np.nan, mae_ci95_hi_m=np.nan, bias_ci95_lo_m=np.nan, bias_ci95_hi_m=np.nan)
    m = dict(n_pairs=n, rmse_m=float(np.sqrt(np.mean(e ** 2))), mae_m=float(np.mean(np.abs(e))), bias_m=float(np.mean(e)), median_ae_m=float(np.median(np.abs(e))))
    ci = dict.fromkeys(["rmse_ci95_lo_m", "rmse_ci95_hi_m", "mae_ci95_lo_m", "mae_ci95_hi_m", "bias_ci95_lo_m", "bias_ci95_hi_m"], np.nan)
    if boot:
        ids = np.array(sorted(set(tid)))
        if len(ids) >= 2:
            rng = np.random.default_rng(42)
            tid = np.asarray(tid)
            sq = np.array([np.sum(np.sort(e[tid == i] ** 2)) for i in ids]); ab = np.array([np.sum(np.sort(np.abs(e[tid == i]))) for i in ids])
            sm = np.array([np.sum(np.sort(e[tid == i])) for i in ids]); cn = np.array([np.sum(tid == i) for i in ids], float)
            idx = rng.integers(0, len(ids), (2000, len(ids)))
            nn = cn[idx].sum(1)
            R = np.sqrt(sq[idx].sum(1) / nn); A = ab[idx].sum(1) / nn; B = sm[idx].sum(1) / nn
            for nm, v in (("rmse", R), ("mae", A), ("bias", B)):
                ci[f"{nm}_ci95_lo_m"], ci[f"{nm}_ci95_hi_m"] = [float(x) for x in np.percentile(v, [2.5, 97.5])]
    m.update(ci)
    return m


def summarize(p, configs, boot):
    rows = []
    for gran, fm, sc, cid in itertools.product(["STRIP", "DAILY"], ["all_pairs", "calm_pairs"], ["FULL_CONFIG", "WAVE_INTERSECTION", "ALL32_INTERSECTION"], configs):
        d = p[(p.pair_granularity == gran) & (p.config_id == cid)]
        if fm == "calm_pairs": d = d[d.calm_pair]
        if sc == "WAVE_INTERSECTION": d = d[d.in_wave_intersection]
        if sc == "ALL32_INTERSECTION": d = d[d.in_all32_intersection]
        a = cid.split("__")
        r = dict(pair_granularity=gran, filter_mode=fm, sample_scope=sc, config_id=cid, index_arm=a[0], along_dist_m=25.0 if a[1] == "AD25" else 12.0,
                 slope_mode="_".join(a[2].split("_")[:2]) if a[2] != "GENERIC_0042" else "GENERIC_0042", wave_mode="__".join(a[3:]))
        r["slope_mode"] = a[2]; r["wave_mode"] = a[3]
        r.update(n_obs_keys=int(d.obs_key.nunique()), n_dates=int(d.utc_date.nunique()), n_surveys=int(d.survey_date.nunique()), n_transects=int(d.transect_id.nunique()))
        r.update(metrics(d.error_m.to_numpy(float), boot, d.transect_id.to_numpy()))
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    import duckdb, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    with C.v3_lock():  # P5 is outside the RTK guard by design
        C.begin_step(5)
        C.verify_bronze(True)
        rtk = load_rtk()
        mh = pd.read_parquet(C.OUT["silver_sl"] / "ps_mhw_shorelines_v3.parquet")
        qa = pd.read_parquet(C.OUT["silver_models"] / "strip_qa_v3.parquet"); us = qa[qa.usable]
        wv = pd.read_parquet(C.REPO_ROOT / C.P_WAVES); wv["time_utc"] = pd.to_datetime(wv.time_utc, utc=True)
        ok_w = np.isfinite(wv.hs_m) & np.isfinite(wv.tp_s) & (wv.hs_m > 0.05) & (wv.hs_m < 20.0) & (wv.tp_s > 1.0) & (wv.tp_s < 30.0)
        wv = wv[ok_w].sort_values("time_utc").drop_duplicates("time_utc")
        configs = sorted(mh.config_id.unique()); assert len(configs) == 32
        pairs = add_flags(build_pairs(mh, rtk, 72.0, us), wv)
        ab = summarize(pairs, configs, True)
        assert len(ab) == 384
        sens = []
        for W in (66.0, 72.0, 78.0):
            pw = pairs if W == 72.0 else add_flags(build_pairs(mh, rtk, W, us), wv)
            s = summarize(pw, configs, False)
            s = s[s.sample_scope == "FULL_CONFIG"]
            s = s.assign(window_hours=W)[["window_hours", "pair_granularity", "filter_mode", "config_id", "n_pairs", "n_obs_keys", "n_dates", "n_surveys", "n_transects", "rmse_m", "mae_m", "bias_m", "median_ae_m"]]
            sens.append(s)
        sens = pd.concat(sens, ignore_index=True); assert len(sens) == 384
        rd = C.run_dir("p5")
        try:
            pairs = pairs.drop(columns=[]).copy()
            ab.to_csv(rd / "ablation_summary_v3.csv", index=False); sens.to_csv(rd / "pairing_window_sensitivity_v3.csv", index=False)
            for c in ("t_obs_utc", "t_survey_utc"): pairs[c] = pd.to_datetime(pairs[c], utc=True).astype("datetime64[us, UTC]")
            pairs.to_parquet(rd / "validation_pairs_v3.parquet", index=False)
            # DuckDB (8 tables)
            dbp = rd / "shoreline_ps_v3.duckdb"; con = duckdb.connect(str(dbp))
            tabs = {"ps_16b_item_manifest": C.OUT["bronze"] / "ps_16b_item_manifest.parquet", "noaa_9410230_verified_utc": C.OUT["bronze"] / "noaa_9410230_verified_utc.parquet",
                    "strip_qa_v3": C.OUT["silver_models"] / "strip_qa_v3.parquet", "ps_raw_waterlines_v3": C.OUT["silver_sl"] / "ps_raw_waterlines_v3.parquet",
                    "ps_slopes_v3": C.OUT["silver_sl"] / "ps_slopes_v3.parquet", "ps_mhw_shorelines_v3": C.OUT["silver_sl"] / "ps_mhw_shorelines_v3.parquet"}
            for n, pth in tabs.items():
                df = pd.read_parquet(pth); con.register("tmp_df", df); con.execute(f'CREATE TABLE "{n}" AS SELECT * FROM tmp_df'); con.unregister("tmp_df")
            con.register("tmp_df", pairs); con.execute("CREATE TABLE validation_pairs_v3 AS SELECT * FROM tmp_df"); con.unregister("tmp_df")
            con.register("tmp_df", ab); con.execute("CREATE TABLE ablation_summary_v3 AS SELECT * FROM tmp_df"); con.unregister("tmp_df")
            ntab = con.execute("select count(*) from information_schema.tables where table_schema='main'").fetchone()[0]
            con.execute("CHECKPOINT"); con.close()
            assert ntab == 8
            # figures
            can = pairs[(pairs.config_id == "NMB_PF07__AD25__PS_ONLY__TIDE_ONLY") & (pairs.pair_granularity == "STRIP")]
            fig, ax = plt.subplots(figsize=(5, 5)); ax.scatter(can.x_rtk_mhw_m, can.x_sat_mhw_m, s=8, alpha=.5)
            lim = [0, max(can.x_rtk_mhw_m.max(), can.x_sat_mhw_m.max(), 1)]; ax.plot(lim, lim, "k--"); ax.set_xlabel("RTK MHW x (m)"); ax.set_ylabel("PS MHW x (m)")
            ax.set_title("Canonical config vs Scripps RTK"); fig.savefig(rd / "fig4_rtk_validation.png", dpi=120); plt.close(fig)
            sl = pd.read_parquet(C.OUT["silver_sl"] / "ps_slopes_v3.parquet"); s0 = sl[(sl.index_arm == "NMB_PF07") & (sl.along_dist_m == 25.0)]
            fig, ax = plt.subplots(figsize=(7, 3)); ax.bar(range(53), s0.tan_beta_final); ax.axhline(0.042, color="r"); ax.set_title("tan(beta) per transect (canonical)"); fig.savefig(rd / "fig3_slope_profiles.png", dpi=120); plt.close(fig)
            fig, ax = plt.subplots(figsize=(7, 3)); ax.bar(range(len(us)), us.roi_clear_dilated_frac.values); ax.set_title("ROI clear fraction per usable strip"); fig.savefig(rd / "fig1_coreg_qa.png", dpi=120); plt.close(fig)
            fig, ax = plt.subplots(figsize=(6, 3)); ax.hist(qa.applied_dx_m, 20, alpha=.5, label="dx"); ax.hist(qa.applied_dy_m, 20, alpha=.5, label="dy"); ax.legend(); ax.set_title("Applied co-registration shifts (m)"); fig.savefig(rd / "fig2_mlp_classes.png", dpi=120); plt.close(fig)
            # report (numbers pulled from the csv)
            full = ab[(ab.sample_scope == "FULL_CONFIG") & (ab.filter_mode == "all_pairs") & (ab.pair_granularity == "STRIP")].sort_values("rmse_m")
            canrow = ab[(ab.config_id == "NMB_PF07__AD25__PS_ONLY__TIDE_ONLY") & (ab.sample_scope == "FULL_CONFIG") & (ab.filter_mode == "all_pairs") & (ab.pair_granularity == "STRIP")].iloc[0]
            lines = ["# V3 PlanetScope Rebuild Report", "",
                     f"Surveys: 6; RTK rows: 132; usable strips: {len(us)}/46; pairs (W=72 h): {len(pairs)}.", "",
                     "## Canonical config (NMB_PF07, 25 m, PS-only slope, tide-only), STRIP, all pairs",
                     f"n={int(canrow.n_pairs)}; RMSE={canrow.rmse_m:.2f} m [{canrow.rmse_ci95_lo_m:.2f}, {canrow.rmse_ci95_hi_m:.2f}]; MAE={canrow.mae_m:.2f} m; bias={canrow.bias_m:.2f} m.", "",
                     "## Top 5 configs by RMSE (STRIP, all pairs, FULL_CONFIG)", full.head(5)[["config_id", "n_pairs", "rmse_m", "mae_m", "bias_m"]].to_markdown(index=False), "",
                     "Positive bias = satellite seaward of RTK. See `ablation_summary_v3.csv` for all 384 cells."]
            txt = "\n".join(lines); assert "\\frac" not in txt and "$$" not in txt
            (rd / "V3_PLANETSCOPE_REBUILD_REPORT.md").write_text(txt)
            files = {rd / n: C.OUT["gold"] / n for n in ["ablation_summary_v3.csv", "pairing_window_sensitivity_v3.csv", "validation_pairs_v3.parquet", "shoreline_ps_v3.duckdb"]}
            files.update({rd / f: C.OUT["gold"] / "figures" / f for f in ["fig1_coreg_qa.png", "fig2_mlp_classes.png", "fig3_slope_profiles.png", "fig4_rtk_validation.png"]})
            files[rd / "V3_PLANETSCOPE_REBUILD_REPORT.md"] = C.V3_ROOT / "docs" / "V3_PLANETSCOPE_REBUILD_REPORT.md"
            C.publish(files, "p5")
        finally:
            C.safe_rmtree(rd)
        C.verify_bronze(True)
        C.log("[P5] OK\n" + txt)


if __name__ == "__main__":
    main()
