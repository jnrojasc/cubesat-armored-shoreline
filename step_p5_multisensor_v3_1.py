import sys
sys.dont_write_bytecode = True
"""step_p5_multisensor_v3_1.py — Blind unlock 3D Scripps RTK-GPS profile builder + Multi-Sensor (PS 3m, S2 10m, L8/9 15m & 30m)
Track A (Direct z_water validation, zero slope projection), Track B (Near-MSL operational filter), and Track C (Slope projection penalty).
Refs: docs/specs/DESIGN_multisensor_direct_waterline_v3_1.md (INV-03, INV-04, INV-05).
"""
import itertools
import zipfile
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

import config_v3 as C
import step_p5 as P5
import v3_1_common as V

SURVEY_DATES = ["20231029", "20231126", "20231226", "20240125", "20240209", "20240308", "20240405"]
GT_DIR = C.REPO_ROOT / "data" / "01_bronze_inputs" / "ground_truth_sandiego" / "oceanside_scripps_gps_2023_24"
MAX_ZIP_ENTRY_BYTES = 128 * 1024 * 1024

MISSION_ARMS = [
    "PS_3M_NEG_NDWI_AD25",
    "PS_3M_NEG_NDWI_AD12",
    "PS_3M_NMB_AD25",
    "S2_10M_MNDWI_AD25",
    "LS_15M_PAN_MNDWI_AD25",
    "LS_30M_NAT_MNDWI_AD25",
]
CANONICAL_TRIO = ["PS_3M_NEG_NDWI_AD25", "S2_10M_MNDWI_AD25", "LS_15M_PAN_MNDWI_AD25"]
WL_MODES = ["DIRECT_TIDE", "DIRECT_SETUP", "DIRECT_TWL_K020"]


def read_wheelie_zip_safe(zip_path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(zip_path, "r") as zf:
        txts = []
        for inf in zf.infolist():
            assert not inf.filename.startswith("/") and ".." not in inf.filename
            assert inf.file_size <= MAX_ZIP_ENTRY_BYTES
            if not inf.filename.startswith("__MACOSX") and inf.filename.endswith(".txt"):
                txts.append(inf)
        assert len(txts) == 1, f"Expected 1 .txt in {zip_path}, got {len(txts)}"
        with zf.open(txts[0]) as f:
            return pd.read_csv(
                f, sep=r"\s+", header=None,
                names=["lat", "lon", "northing", "easting", "elevation", "time", "qa"],
            )


def build_rtk_profiles_3d(tr: pd.DataFrame) -> pd.DataFrame:
    """Point-filtered 1.0 m cross-shore median-binned 3D Scripps RTK profiles (INV-03)."""
    rows = []
    for d_raw in SURVEY_DATES:
        zp = GT_DIR / f"{d_raw}_OceansideWheelie.zip"
        pts = read_wheelie_zip_safe(zp)
        # Point-level physical elevation sanity gate (-5.0 < z < 15.0 m NAVD88 rejects 2023-10-29 z~400 m)
        pts = pts[np.isfinite(pts["easting"]) & np.isfinite(pts["northing"]) & np.isfinite(pts["elevation"])]
        pts = pts[(pts["elevation"] > -5.0) & (pts["elevation"] < 15.0)]
        if len(pts) < 5:
            continue
        s_date = f"{d_raw[:4]}-{d_raw[4:6]}-{d_raw[6:8]}"
        ex = pts["easting"].to_numpy(float)
        ny = pts["northing"].to_numpy(float)
        zv = pts["elevation"].to_numpy(float)

        for _, r in tr.iterrows():
            dx = ex - float(r.origin_x)
            dy = ny - float(r.origin_y)
            s_proj = dx * float(r.ux) + dy * float(r.uy)
            perp = np.abs(dx * float(r.tx) + dy * float(r.ty))
            keep = (perp <= 45.0) & (s_proj >= -25.0) & (s_proj <= float(r.transect_length_m) + 200.0)
            if int(keep.sum()) < 5:
                continue
            s_sub = s_proj[keep]
            z_sub = zv[keep]
            s_bin = np.floor(s_sub) + 0.5
            bdf = pd.DataFrame({"s_bin_m": s_bin, "z_navd88_m": z_sub})
            agg = (
                bdf.groupby("s_bin_m", as_index=False)
                .agg(z_navd88_m=("z_navd88_m", "median"), n_pts_bin=("z_navd88_m", "size"))
                .sort_values("s_bin_m")
            )
            if len(agg) < 3:
                continue
            for br in agg.itertuples(index=False):
                rows.append(dict(
                    survey_date=s_date,
                    transect_id=str(r.transect_id),
                    s_bin_m=float(br.s_bin_m),
                    z_navd88_m=float(br.z_navd88_m),
                    n_pts_bin=int(br.n_pts_bin),
                ))
    prof_df = pd.DataFrame(rows)
    assert prof_df["survey_date"].nunique() == 6, f"Expected 6 valid RTK surveys, got {prof_df['survey_date'].nunique()}"
    return prof_df


def interpolate_x_rtk(s_arr: np.ndarray, z_arr: np.ndarray, z_target: float, max_gap_m: float = 15.0) -> float:
    """Most seaward downward crossing z_k >= z_target >= z_{k+1} with gap <= 15 m, zero extrapolation (INV-03)."""
    if not np.isfinite(z_target) or len(s_arr) < 2:
        return np.nan
    z_min, z_max = float(np.min(z_arr)), float(np.max(z_arr))
    if z_target < z_min or z_target > z_max:
        return np.nan
    crossings = []
    for k in range(len(s_arr) - 1):
        zk, zk1 = float(z_arr[k]), float(z_arr[k + 1])
        sk, sk1 = float(s_arr[k]), float(s_arr[k + 1])
        if (sk1 - sk) > max_gap_m:
            continue
        if zk >= z_target >= zk1:
            if zk > zk1 + 1e-12:
                frac = (zk - z_target) / (zk - zk1)
                sc = sk + frac * (sk1 - sk)
            else:
                sc = sk1
            if sc >= 0.0:
                crossings.append(sc)
    return float(max(crossings)) if crossings else np.nan


def verify_wo1_mhw_parity(prof_df: pd.DataFrame) -> float:
    wo1 = P5.load_rtk()
    p_idx = {
        (sd, tid): (g["s_bin_m"].to_numpy(float), g["z_navd88_m"].to_numpy(float))
        for (sd, tid), g in prof_df.groupby(["survey_date", "transect_id"])
    }
    diffs = []
    for r in wo1.itertuples(index=False):
        key = (str(r.survey_date), str(r.transect_id))
        if key not in p_idx:
            continue
        s_a, z_a = p_idx[key]
        x3d = interpolate_x_rtk(s_a, z_a, V.Z_MHW)
        if np.isfinite(x3d):
            diffs.append(abs(x3d - float(r.insitu_mhw_cross_shore_m)))
    assert len(diffs) >= 85, f"Too few in-span <=15m-bracketed WO-1 MHW comparisons: {len(diffs)}"
    med_diff = float(np.median(diffs))
    assert med_diff <= 1.0, f"INV-03 MHW parity breach: median |x_3d(MHW) - WO1| = {med_diff:.3f} m > 1.0 m"
    return med_diff


def interp_noaa_vec(noaa_df: pd.DataFrame, t_series: pd.Series) -> np.ndarray:
    ts = noaa_df["time_utc"].astype("datetime64[ns, UTC]").astype("int64").to_numpy()
    zs = noaa_df["z_tide_navd88_m"].to_numpy(float)
    qs = pd.to_datetime(t_series, utc=True).astype("datetime64[ns, UTC]").astype("int64").to_numpy()
    idx = np.clip(np.searchsorted(ts, qs), 1, len(ts) - 1)
    w = (qs - ts[idx - 1]) / np.maximum((ts[idx] - ts[idx - 1]).astype(float), 1.0)
    return zs[idx - 1] + w * (zs[idx] - zs[idx - 1])


def prepare_observations_scene_and_daily(
    raw_wl: pd.DataFrame,
    slopes_df: pd.DataFrame,
    noaa_df: pd.DataFrame,
    wv_df: pd.DataFrame,
    tr: pd.DataFrame,
) -> pd.DataFrame:
    """Build SCENE and DAILY observation tables with exact CDIP wave join & z_water modes (MIN-04)."""
    ok = raw_wl[(raw_wl["qc_status"] == "OK") & raw_wl["x_raw_m"].notna()].copy()
    ok["t_obs_utc"] = pd.to_datetime(ok["t_obs_utc"], utc=True)

    # SCENE rows
    scene_df = ok.assign(pair_granularity="SCENE")[
        ["pair_granularity", "mission_arm", "obs_id", "utc_date", "t_obs_utc",
         "transect_id", "transect_idx_n2s", "reach_zone", "x_expected_m", "x_raw_m", "z_tide_navd88_m"]
    ].copy()

    # DAILY rows: mean t_obs_utc across all observations of (mission_arm, utc_date), median x_raw_m per transect (MIN-04)
    t_daily = (
        raw_wl.assign(t_ns=pd.to_datetime(raw_wl["t_obs_utc"], utc=True).astype("datetime64[ns, UTC]").astype("int64"))
        .groupby(["mission_arm", "utc_date"], as_index=False)["t_ns"]
        .mean()
    )
    t_daily["t_obs_utc"] = pd.to_datetime(t_daily["t_ns"].astype("int64"), unit="ns", utc=True)
    t_daily["z_tide_navd88_m"] = interp_noaa_vec(noaa_df, t_daily["t_obs_utc"])

    d_agg = (
        ok.groupby(["mission_arm", "utc_date", "transect_id", "transect_idx_n2s", "reach_zone"], as_index=False)
        .agg(x_raw_m=("x_raw_m", "median"))
        .merge(t_daily[["mission_arm", "utc_date", "t_obs_utc", "z_tide_navd88_m"]], on=["mission_arm", "utc_date"], how="left")
    )
    w_map = tr.set_index("transect_id")["usgs_beach_width_m"].to_dict()
    l_map = tr.set_index("transect_id")["transect_length_m"].to_dict()
    uw = d_agg["transect_id"].map(w_map).to_numpy(float)
    ul = d_agg["transect_id"].map(l_map).to_numpy(float)
    d_agg["x_expected_m"] = np.clip(uw - (d_agg["z_tide_navd88_m"].to_numpy(float) - V.Z_MHW) / V.PRIOR_SLOPE, 0.0, ul)
    d_agg["obs_id"] = d_agg["utc_date"]
    d_agg["pair_granularity"] = "DAILY"
    daily_df = d_agg[scene_df.columns].copy()

    comb = pd.concat([scene_df, daily_df], ignore_index=True)

    # Join CDIP 045 waves within <= 2.0 h (unmatched => hs_m = tp_s = NaN => wave z_water = NaN, never fallback to z_tide! MIN-01)
    uniq_t = comb[["t_obs_utc"]].drop_duplicates().sort_values("t_obs_utc").copy()
    uniq_t["t_key"] = uniq_t["t_obs_utc"].astype("datetime64[ns, UTC]")
    wv_s = wv_df.sort_values("time_utc")[["time_utc", "hs_m", "tp_s"]].copy()
    wv_s["time_utc"] = wv_s["time_utc"].astype("datetime64[ns, UTC]")
    m_wv = pd.merge_asof(
        uniq_t, wv_s, left_on="t_key", right_on="time_utc",
        direction="nearest", tolerance=pd.Timedelta(seconds=7200),
    )[["t_obs_utc", "hs_m", "tp_s"]]
    comb = comb.merge(m_wv, on="t_obs_utc", how="left")

    slp_map = slopes_df.set_index(["mission_arm", "transect_id"])["tan_beta_final"]
    comb["tan_beta_sensor"] = comb.set_index(["mission_arm", "transect_id"]).index.map(slp_map).to_numpy(float)

    hs = comb["hs_m"].to_numpy(float)
    tp = comb["tp_s"].to_numpy(float)
    L0 = V.GRAV * tp * tp / (2.0 * np.pi)
    setup_042 = 0.35 * V.PRIOR_SLOPE * np.sqrt(hs * L0)
    r2_042 = 1.1 * (setup_042 + 0.5 * np.sqrt(hs * L0 * (0.563 * V.PRIOR_SLOPE ** 2 + 0.004)))
    comb["setup_042_m"] = setup_042
    comb["r2_042_m"] = r2_042
    return comb


def build_validation_pairs(
    obs_df: pd.DataFrame,
    prof_df: pd.DataFrame,
    wv_df: pd.DataFrame,
    window_hours: float = 72.0,
) -> pd.DataFrame:
    """Build Track A (Direct z_water) + Track C (MHW slope comparator) pairs within |dt| <= window_hours."""
    prof_lookup = {}
    survey_rows = []
    for (s_date, tid), g in prof_df.groupby(["survey_date", "transect_id"]):
        s_a = g["s_bin_m"].to_numpy(float)
        z_a = g["z_navd88_m"].to_numpy(float)
        prof_lookup[(s_date, tid)] = (s_a, z_a)
        survey_rows.append((s_date, pd.Timestamp(f"{s_date}T18:00:00Z"), tid, interpolate_x_rtk(s_a, z_a, V.Z_MHW)))
    surv_df = pd.DataFrame(survey_rows, columns=["survey_date", "t_survey_utc", "transect_id", "x_rtk_mhw_m"])

    m = obs_df.merge(surv_df, on="transect_id", how="inner")
    m["dt_hours"] = (m["t_obs_utc"] - m["t_survey_utc"]).dt.total_seconds() / 3600.0
    m = m[m["dt_hours"].abs() <= float(window_hours)].copy()
    if len(m) == 0:
        return pd.DataFrame()

    keys = list(set(zip(m["t_obs_utc"], m["t_survey_utc"])))
    wflags = P5.wave_flags(keys, wv_df)
    m["calm_pair"] = [wflags[k][2] for k in zip(m["t_obs_utc"], m["t_survey_utc"])]

    out_frames = []
    zt = m["z_tide_navd88_m"].to_numpy(float)
    s042 = m["setup_042_m"].to_numpy(float)
    r042 = m["r2_042_m"].to_numpy(float)
    xr = m["x_raw_m"].to_numpy(float)
    tb_s = m["tan_beta_sensor"].to_numpy(float)
    x_rtk_mhw = m["x_rtk_mhw_m"].to_numpy(float)

    for wm in WL_MODES:
        zw = zt if wm == "DIRECT_TIDE" else (zt + s042 if wm == "DIRECT_SETUP" else zt + 0.20 * r042)
        x_rtk_zw = np.array([
            interpolate_x_rtk(*prof_lookup[(sd, tid)], float(zv))
            for sd, tid, zv in zip(m["survey_date"], m["transect_id"], zw)
        ], dtype=float)
        err_dir = xr - x_rtk_zw
        xm_042 = xr + (zw - V.Z_MHW) / V.PRIOR_SLOPE
        xm_sen = xr + (zw - V.Z_MHW) / tb_s
        err_mhw_042 = xm_042 - x_rtk_mhw
        err_mhw_sen = xm_sen - x_rtk_mhw
        common = np.isfinite(err_dir) & np.isfinite(err_mhw_042) & np.isfinite(err_mhw_sen)

        sub = pd.DataFrame(dict(
            pair_granularity=m["pair_granularity"].to_numpy(),
            mission_arm=m["mission_arm"].to_numpy(),
            obs_id=m["obs_id"].to_numpy(),
            utc_date=m["utc_date"].to_numpy(),
            t_obs_utc=pd.to_datetime(m["t_obs_utc"], utc=True).reset_index(drop=True),
            survey_date=m["survey_date"].to_numpy(),
            dt_hours=m["dt_hours"].to_numpy(float),
            transect_id=m["transect_id"].values,
            transect_idx_n2s=m["transect_idx_n2s"].to_numpy(int),
            reach_zone=m["reach_zone"].values,
            water_level_mode=wm,
            z_tide_navd88_m=zt,
            z_water_navd88_m=zw,
            x_expected_m=m["x_expected_m"].to_numpy(float),
            x_sat_raw_m=xr,
            x_rtk_zwater_m=x_rtk_zw,
            error_direct_m=err_dir,
            x_sat_mhw_prior042_m=xm_042,
            x_sat_mhw_sensor_slope_m=xm_sen,
            x_rtk_mhw_m=x_rtk_mhw,
            error_mhw_prior042_m=err_mhw_042,
            error_mhw_sensor_slope_m=err_mhw_sen,
            in_common_span=common,
            calm_pair=m["calm_pair"].to_numpy(bool),
        ))
        out_frames.append(sub)
    return pd.concat(out_frames, ignore_index=True)


def summarize_direct_and_slope(pairs: pd.DataFrame, window_hours: float, boot: bool = True) -> pd.DataFrame:
    rows = []
    for gran, fm, rz, wm, arm in itertools.product(
        ["DAILY", "SCENE"], ["all_pairs", "calm_pairs"], ["ALL", "NORTH_SANDY", "SOUTH_ARMORED"], WL_MODES, MISSION_ARMS
    ):
        d = pairs[(pairs["pair_granularity"] == gran) & (pairs["water_level_mode"] == wm) & (pairs["mission_arm"] == arm)]
        if fm == "calm_pairs":
            d = d[d["calm_pair"]]
        if rz != "ALL":
            d = d[d["reach_zone"] == rz]
        d_dir = d[d["error_direct_m"].notna()]
        e_dir = d_dir["error_direct_m"].to_numpy(float)
        m_dir = P5.metrics(e_dir, boot=boot, tid=d_dir["transect_id"].to_numpy())

        d_com = d[d["in_common_span"]]
        n_com = int(len(d_com))
        if n_com > 0:
            r_dir_c = float(np.sqrt(np.mean(d_com["error_direct_m"].to_numpy(float) ** 2)))
            r_042_c = float(np.sqrt(np.mean(d_com["error_mhw_prior042_m"].to_numpy(float) ** 2)))
            r_sen_c = float(np.sqrt(np.mean(d_com["error_mhw_sensor_slope_m"].to_numpy(float) ** 2)))
            d_slope = float(r_sen_c - r_dir_c)
        else:
            r_dir_c = r_042_c = r_sen_c = d_slope = np.nan

        rows.append(dict(
            window_hours=float(window_hours),
            pair_granularity=gran,
            filter_mode=fm,
            reach_zone=rz,
            water_level_mode=wm,
            mission_arm=arm,
            n_pairs=int(m_dir["n_pairs"]),
            n_obs=int(d_dir["obs_id"].nunique()),
            n_dates=int(d_dir["utc_date"].nunique()),
            n_surveys=int(d_dir["survey_date"].nunique()),
            n_transects=int(d_dir["transect_id"].nunique()),
            rmse_direct_m=m_dir["rmse_m"],
            rmse_ci95_lo_m=m_dir["rmse_ci95_lo_m"],
            rmse_ci95_hi_m=m_dir["rmse_ci95_hi_m"],
            mae_direct_m=m_dir["mae_m"],
            median_ae_direct_m=m_dir["median_ae_m"],
            bias_direct_m=m_dir["bias_m"],
            n_common_span=n_com,
            rmse_direct_common_m=r_dir_c,
            rmse_mhw_prior042_common_m=r_042_c,
            rmse_mhw_sensor_common_m=r_sen_c,
            delta_rmse_slope_sensor_m=d_slope,
        ))
    return pd.DataFrame(rows)


def compute_highfreq_spread(daily_sub: pd.DataFrame) -> float:
    """Pooled leave-self-out 10.0 d Gaussian high-frequency spread sigma_x_tilde (INV-04, FAIL-05)."""
    res_sq = []
    for _, g in daily_sub.groupby("transect_id"):
        if len(g) < 2:
            continue
        g = g.sort_values("t_obs_utc")
        t_days = pd.to_datetime(g["t_obs_utc"], utc=True).astype("datetime64[ns, UTC]").astype("int64").to_numpy() / 1e9 / 86400.0
        x = g["x_raw_m"].to_numpy(float)
        dt = t_days[:, None] - t_days[None, :]
        W = np.exp(-dt * dt / (2.0 * 10.0 ** 2))
        np.fill_diagonal(W, 0.0)
        Wk = W.sum(axis=1)
        sup = Wk >= 0.25
        if int(sup.sum()) == 0:
            continue
        x_bar = (W[sup] @ x) / Wk[sup]
        res_sq.extend(((x[sup] - x_bar) ** 2).tolist())
    return float(np.sqrt(np.mean(res_sq))) if len(res_sq) >= 5 else np.nan


def summarize_near_msl_operational(obs_df: pd.DataFrame, pairs72: pd.DataFrame) -> pd.DataFrame:
    """Track B: Near-MSL (0.774 m) & Near-MHW (1.344 m) tide-band filtering across PS, S2, LS & MULTISENSOR (INV-04, MIN-04)."""
    daily = obs_df[(obs_df["pair_granularity"] == "DAILY") & (obs_df["mission_arm"].isin(CANONICAL_TRIO))].copy()
    p_daily = pairs72[
        (pairs72["pair_granularity"] == "DAILY")
        & (pairs72["water_level_mode"] == "DIRECT_TIDE")
        & (pairs72["error_direct_m"].notna())
    ].copy()

    rows = []
    for z_name, z_ref in [("MSL", V.Z_MSL), ("MHW", V.Z_MHW)]:
        for dz in [0.25, 0.35, 0.50, 0.75, np.inf]:
            # Pre-filter each canonical single-sensor DAILY row BEFORE computing MULTISENSOR daily median (MIN-04)
            in_band = daily[(daily["z_tide_navd88_m"] - z_ref).abs() <= dz].copy()
            for arm in CANONICAL_TRIO + ["MULTISENSOR"]:
                if arm == "MULTISENSOR":
                    if len(in_band) == 0:
                        sub = in_band.copy()
                    else:
                        t_med = (
                            in_band.assign(t_ns=pd.to_datetime(in_band["t_obs_utc"], utc=True).astype("datetime64[ns, UTC]").astype("int64"))
                            .groupby("utc_date", as_index=False)["t_ns"].mean()
                        )
                        t_med["t_obs_utc"] = pd.to_datetime(t_med["t_ns"].astype("int64"), unit="ns", utc=True)
                        sub = (
                            in_band.groupby(["utc_date", "transect_id"], as_index=False)
                            .agg(x_raw_m=("x_raw_m", "median"), z_tide_navd88_m=("z_tide_navd88_m", "median"))
                            .merge(t_med[["utc_date", "t_obs_utc"]], on="utc_date", how="left")
                        )
                    psub = p_daily[
                        (p_daily["mission_arm"].isin(CANONICAL_TRIO))
                        & ((p_daily["z_tide_navd88_m"] - z_ref).abs() <= dz)
                    ]
                    if len(psub) > 0:
                        psub = psub.groupby(["utc_date", "survey_date", "transect_id"], as_index=False).agg(
                            error_direct_m=("error_direct_m", "median")
                        )
                else:
                    sub = in_band[in_band["mission_arm"] == arm]
                    psub = p_daily[(p_daily["mission_arm"] == arm) & ((p_daily["z_tide_navd88_m"] - z_ref).abs() <= dz)]

                n_dates = int(sub["utc_date"].nunique())
                sig_x = compute_highfreq_spread(sub) if len(sub) > 0 else np.nan
                n_p = int(len(psub))
                rmse_p = float(np.sqrt(np.mean(psub["error_direct_m"].to_numpy(float) ** 2))) if n_p > 0 else np.nan
                bias_p = float(np.mean(psub["error_direct_m"].to_numpy(float))) if n_p > 0 else np.nan
                rows.append(dict(
                    mission_arm=arm,
                    z_ref_name=z_name,
                    z_ref_m=float(z_ref),
                    dz_band_m=float(dz),
                    n_dates_retained=n_dates,
                    dates_per_month=round(n_dates / V.SEASON_MONTHS, 3),
                    n_obs_transect_rows=int(len(sub)),
                    sigma_x_highfreq_m=sig_x,
                    n_direct_pairs_72h=n_p,
                    rmse_direct_tide_m=rmse_p,
                    bias_direct_tide_m=bias_p,
                ))
    return pd.DataFrame(rows)


def main():
    with C.v3_lock():  # Outside rtk_guard by design (Step P5 blind unlock)
        C.verify_bronze(True)
        tr = V.load_transects_v3_1()
        raw_wl = pd.read_parquet(C.OUT["silver_sl"] / "multisensor_raw_waterlines_v3_1.parquet")
        slopes_df = pd.read_parquet(C.OUT["silver_sl"] / "multisensor_slopes_v3_1.parquet")
        pub_qa = pd.read_parquet(C.OUT["silver_models"] / "public_scene_qa_v3_1.parquet")
        noaa_df = pd.read_parquet(C.OUT["bronze"] / "noaa_9410230_verified_utc.parquet")
        noaa_df["time_utc"] = pd.to_datetime(noaa_df["time_utc"], utc=True)

        wv = pd.read_parquet(C.REPO_ROOT / C.P_WAVES)
        wv["time_utc"] = pd.to_datetime(wv["time_utc"], utc=True)
        ok_w = np.isfinite(wv.hs_m) & np.isfinite(wv.tp_s) & (wv.hs_m > 0.05) & (wv.hs_m < 20.0) & (wv.tp_s > 1.0) & (wv.tp_s < 30.0)
        wv = wv[ok_w].sort_values("time_utc").drop_duplicates("time_utc")

        prof_df = build_rtk_profiles_3d(tr)
        med_wo1_diff = verify_wo1_mhw_parity(prof_df)
        C.log(f"[P5-v3.1] 3D RTK profiles built: rows={len(prof_df)}, surveys={prof_df.survey_date.nunique()}, median |x3d(MHW)-WO1|={med_wo1_diff:.3f} m")

        obs_df = prepare_observations_scene_and_daily(raw_wl, slopes_df, noaa_df, wv, tr)
        pairs72 = build_validation_pairs(obs_df, prof_df, wv, window_hours=72.0)

        # Post-unlock corridor truncation audit (NOTE-01)
        valid_dir = pairs72[pairs72["x_rtk_zwater_m"].notna()]
        max_corr_offset = float((valid_dir["x_rtk_zwater_m"] - valid_dir["x_expected_m"]).abs().max())
        C.log(f"[P5-v3.1] Post-unlock corridor check: max |x_rtk(z_water) - x_expected| = {max_corr_offset:.2f} m")

        sum_frames = []
        for W in (66.0, 72.0, 78.0):
            pw = pairs72 if W == 72.0 else build_validation_pairs(obs_df, prof_df, wv, window_hours=W)
            sum_frames.append(summarize_direct_and_slope(pw, window_hours=W, boot=(W == 72.0)))
        dir_sum = pd.concat(sum_frames, ignore_index=True)

        msl_sum = summarize_near_msl_operational(obs_df, pairs72)

        # Build strict RFC 8259 JSON summary for downstream TDD/Slides/Geoportal (INV-05, MIN-02)
        hl_72 = dir_sum[
            (dir_sum["window_hours"] == 72.0)
            & (dir_sum["pair_granularity"] == "DAILY")
            & (dir_sum["filter_mode"] == "all_pairs")
        ]
        msl_json_rows = []
        for r in msl_sum.to_dict(orient="records"):
            rc = dict(r)
            if not np.isfinite(rc["dz_band_m"]):
                rc["dz_band_m"] = None
                rc["dz_label"] = "INF"
            else:
                rc["dz_label"] = f"{rc['dz_band_m']:.2f}m"
            msl_json_rows.append(rc)

        json_payload = {
            "version": "v3.1_multisensor",
            "datums_navd88_m": {"MLLW": V.Z_MLLW, "MSL": V.Z_MSL, "MHW": V.Z_MHW, "MHHW": V.Z_MHHW},
            "wo1_mhw_median_abs_diff_m": round(med_wo1_diff, 4),
            "max_corridor_offset_m": round(max_corr_offset, 3),
            "daily_72h_all_pairs": hl_72.to_dict(orient="records"),
            "scene_72h_all_pairs": dir_sum[
                (dir_sum["window_hours"] == 72.0)
                & (dir_sum["pair_granularity"] == "SCENE")
                & (dir_sum["filter_mode"] == "all_pairs")
            ].to_dict(orient="records"),
            "near_msl_and_mhw_operational": msl_json_rows,
        }

        rd = C.run_dir("p5_v3_1")
        try:
            for c in ("t_obs_utc",):
                pairs72[c] = pd.to_datetime(pairs72[c], utc=True).astype("datetime64[us, UTC]")
            prof_df.to_parquet(rd / "oceanside_rtk_profiles_v3_1.parquet", index=False)
            pairs72.to_parquet(rd / "direct_validation_pairs_v3_1.parquet", index=False)
            dir_sum.to_csv(rd / "direct_validation_summary_v3_1.csv", index=False)
            msl_sum.to_csv(rd / "near_msl_operational_summary_v3_1.csv", index=False)
            V.dump_strict_json(json_payload, rd / "multisensor_validation_summary_v3_1.json")

            # Build 7-table DuckDB (Sec. 3.2)
            db_path = rd / "shoreline_multisensor_v3_1.duckdb"
            con = duckdb.connect(str(db_path))
            tbl_map = {
                "public_scene_qa_v3_1": pub_qa,
                "multisensor_raw_waterlines_v3_1": raw_wl,
                "multisensor_slopes_v3_1": slopes_df,
                "oceanside_rtk_profiles_v3_1": prof_df,
                "direct_validation_pairs_v3_1": pairs72,
                "direct_validation_summary_v3_1": dir_sum,
                "near_msl_operational_summary_v3_1": msl_sum,
            }
            for tname, df_obj in tbl_map.items():
                con.register("tmp_v31", df_obj)
                con.execute(f'CREATE TABLE "{tname}" AS SELECT * FROM tmp_v31')
                con.unregister("tmp_v31")
            ntab = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='main'").fetchone()[0]
            con.execute("CHECKPOINT")
            con.close()
            assert ntab == 7, f"Expected 7 DuckDB tables, got {ntab}"

            V.publish_v3_1({
                rd / "oceanside_rtk_profiles_v3_1.parquet": C.OUT["gold"] / "oceanside_rtk_profiles_v3_1.parquet",
                rd / "direct_validation_pairs_v3_1.parquet": C.OUT["gold"] / "direct_validation_pairs_v3_1.parquet",
                rd / "direct_validation_summary_v3_1.csv": C.OUT["gold"] / "direct_validation_summary_v3_1.csv",
                rd / "near_msl_operational_summary_v3_1.csv": C.OUT["gold"] / "near_msl_operational_summary_v3_1.csv",
                rd / "multisensor_validation_summary_v3_1.json": C.OUT["gold"] / "multisensor_validation_summary_v3_1.json",
                rd / "shoreline_multisensor_v3_1.duckdb": C.OUT["gold"] / "shoreline_multisensor_v3_1.duckdb",
            }, "p5")
        finally:
            C.safe_rmtree(rd)

        C.verify_bronze(True)
        C.log("[P5-v3.1] OK — Multi-sensor direct validation & near-MSL tables published.")


if __name__ == "__main__":
    main()
