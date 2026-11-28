import json
import os
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import duckdb
import numpy as np
import pandas as pd
import pytest

import config_v3 as C
import v3_1_common as V
import step_p3b_public_multisensor as P3B
import step_p5_multisensor_v3_1 as P5M


def test_inv00_nested_grids_20features_and_sha256():
    g3 = V.grid_spec_px(3.0)
    g10 = V.grid_spec_px(10.0)
    g15 = V.grid_spec_px(15.0)
    g30 = V.grid_spec_px(30.0)
    assert g3["xmin"] == g10["xmin"] == g15["xmin"] == g30["xmin"]
    assert g3["ymax"] == g10["ymax"] == g15["ymax"] == g30["ymax"]
    assert g15["W"] == 2 * g30["W"] and g15["H"] == 2 * g30["H"]

    X30, Y30 = V.pixel_centers_px(g30)
    assert abs(float(X30[0, 1] - X30[0, 0]) - 30.0) < 1e-9
    assert abs(float(Y30[0, 0] - Y30[1, 0]) - 30.0) < 1e-9

    # Exact 3x3 reflect-padded NaN-preserving std parity check
    rng = np.random.default_rng(7)
    arr = rng.uniform(0.05, 0.5, (16, 16))
    arr[4, 5] = np.nan
    got = V.std3_coastsat(arr)
    pad = np.pad(arr, 1, mode="reflect")
    ref = np.full_like(arr, np.nan)
    for r in range(16):
        for c in range(16):
            if not np.isfinite(arr[r, c]):
                continue
            win = pad[r:r + 3, c:c + 3]
            v = win[np.isfinite(win)]
            ref[r, c] = np.sqrt(max(0.0, float(np.mean(v * v) - np.mean(v) ** 2)))
    assert np.nanmax(np.abs(got - ref)) < 1e-9

    # Exact 20-feature order & sand-positive MNDWI=(SWIR1-G)/(SWIR1+G) check (MIN-01)
    ms5 = np.zeros((10, 10, 5), dtype=np.float64)
    # Row 0..4 water (G=0.08 > SWIR1=0.01 => MNDWI < 0); Row 5..9 sand (G=0.20 < SWIR1=0.35 => MNDWI > 0)
    ms5[:5, :] = [0.06, 0.08, 0.05, 0.02, 0.01]
    ms5[5:, :] = [0.15, 0.20, 0.25, 0.30, 0.35]
    cm = np.zeros((10, 10), dtype=bool)
    f20 = V.coastsat_20_features(ms5, cm)
    assert f20.shape == (10, 10, 20)
    assert f20[0, 0, 6] < 0.0 and f20[8, 0, 6] > 0.0  # feat[6] == MNDWI(SWIR1, G)

    # Verify CoastSat .pkl SHA-256 digests & input shapes
    clf_s2 = V.load_verified_coastsat_clf("NN_4classes_S2_new.pkl", V.SHA256_NN_S2)
    clf_l8 = V.load_verified_coastsat_clf("NN_4classes_Landsat_latest_new.pkl", V.SHA256_NN_L8)
    assert clf_s2.coefs_[0].shape == (20, 100) and clf_l8.coefs_[0].shape == (20, 100)


def test_inv01_hardened_blind_guard_and_unlink():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    V.assert_no_rtk_static_v3_1([
        f"{here}/step_p3b_public_multisensor.py",
        *[f"{here}/step_p{k}.py" for k in range(5)],
    ])
    with V.rtk_guard_v3_1():
        with pytest.raises(PermissionError):
            open(str(C.REPO_ROOT / C.RTK_FILE))
        with pytest.raises(PermissionError):
            os.listdir(str(P5M.GT_DIR))
        with pytest.raises(PermissionError):
            open(str(C.OUT["gold"] / "oceanside_rtk_profiles_v3_1.parquet"))


def test_inv02_transect_zones_densification_and_qc():
    tr = V.load_transects_v3_1()
    assert len(tr) == 53
    assert int((tr["reach_zone"] == "NORTH_SANDY").sum()) == 26
    assert int((tr["reach_zone"] == "SOUTH_ARMORED").sum()) == 27

    # Exact min_pts parity across scales
    assert V.min_pts_for_scale(25.0, 3.0, densified=False) == 6
    assert V.min_pts_for_scale(12.0, 3.0, densified=False) == 3
    assert V.min_pts_for_scale(25.0, 10.0, densified=False) == 4
    assert V.min_pts_for_scale(25.0, 15.0, densified=True) == 6
    assert V.min_pts_for_scale(25.0, 30.0, densified=True) == 6

    # Prove 100% phase survival of straight 30m shoreline across 0..29 m alongshore shifts
    r0 = tr.iloc[10]
    tr1 = tr.iloc[[10]].reset_index(drop=True)
    xe1 = np.array([50.0])
    for phase in range(30):
        # 30m-spaced vertices along tangent t around origin + 50*u
        s_along = np.arange(-120.0 + phase, 121.0 + phase, 30.0)
        cx = r0.origin_x + 50.0 * r0.ux + s_along * r0.tx
        cy = r0.origin_y + 50.0 * r0.uy + s_along * r0.ty
        dense = V.densify_polyline(np.c_[cx, cy], max_step_m=3.0)
        res = V.intersect_contours_v3_1([dense], 0.05, tr1, xe1, along_dist_m=25.0, px_m=30.0, corridor_half_m=60.0)
        assert res[0]["qc_status"] == "OK" and abs(res[0]["x_raw_m"] - 50.0) < 1e-6


def test_inv03_rtk_3d_crossing_and_wo1_mhw_parity():
    # Synthetic double-crossing bar-runnel profile: landward crossing at s=20, runnel trough, seaward bar face at s=55
    s_syn = np.array([0.5, 10.5, 20.5, 30.5, 40.5, 50.5, 60.5])
    z_syn = np.array([3.0, 1.5, 0.2, -0.2, 0.6, 0.4, -0.5])
    x_bar = P5M.interpolate_x_rtk(s_syn, z_syn, 0.3)
    assert 50.5 <= x_bar <= 60.5, f"Expected seaward bar crossing, got {x_bar}"
    assert np.isnan(P5M.interpolate_x_rtk(s_syn, z_syn, -0.9))  # Out of vertical span -> NaN (zero extrapolation)
    assert np.isnan(P5M.interpolate_x_rtk(np.array([0.5, 25.5]), np.array([2.0, 0.0]), 1.0, max_gap_m=15.0))  # >15m gap -> NaN

    prof_path = C.OUT["gold"] / "oceanside_rtk_profiles_v3_1.parquet"
    if prof_path.exists():
        prof_df = pd.read_parquet(prof_path)
        assert P5M.verify_wo1_mhw_parity(prof_df) <= 1.0


def test_inv04_direct_tide_slope_invariance_and_msl_curve():
    pairs_path = C.OUT["gold"] / "direct_validation_pairs_v3_1.parquet"
    msl_path = C.OUT["gold"] / "near_msl_operational_summary_v3_1.csv"
    if not (pairs_path.exists() and msl_path.exists()):
        pytest.skip("Run step_p5_multisensor_v3_1.py first on mac-m4")
    p = pd.read_parquet(pairs_path)
    dt = p[p["water_level_mode"] == "DIRECT_TIDE"]
    # Prove DIRECT_TIDE error equals x_sat_raw - x_rtk_zwater with zero slope dependence
    valid = dt[dt["error_direct_m"].notna()]
    assert len(valid) > 50
    assert np.allclose(valid["z_water_navd88_m"], valid["z_tide_navd88_m"])
    assert np.allclose(valid["error_direct_m"], valid["x_sat_raw_m"] - valid["x_rtk_zwater_m"])

    msl = pd.read_csv(msl_path)
    ps_msl = msl[(msl["mission_arm"] == "PS_3M_NEG_NDWI_AD25") & (msl["z_ref_name"] == "MSL")].sort_values("dz_band_m")
    # Monotonic non-decreasing retained dates as dz_band_m widens
    assert np.all(np.diff(ps_msl["n_dates_retained"].to_numpy()) >= 0)


def test_inv05_cross_deliverable_parity():
    db_path = C.OUT["gold"] / "shoreline_multisensor_v3_1.duckdb"
    js_path = C.OUT["gold"] / "multisensor_validation_summary_v3_1.json"
    if not (db_path.exists() and js_path.exists()):
        pytest.skip("Run step_p5_multisensor_v3_1.py first on mac-m4")
    raw_txt = js_path.read_text(encoding="utf-8")
    assert "NaN" not in raw_txt and "Infinity" not in raw_txt
    js = json.loads(raw_txt)  # Strict RFC 8259 JSON

    con = duckdb.connect(str(db_path), read_only=True)
    tabs = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='main'").fetchall()}
    assert len(tabs) == 7
    row_db = con.execute("""
        SELECT rmse_direct_m FROM direct_validation_summary_v3_1
        WHERE window_hours=72.0 AND pair_granularity='DAILY' AND filter_mode='all_pairs'
          AND reach_zone='ALL' AND water_level_mode='DIRECT_TIDE' AND mission_arm='PS_3M_NEG_NDWI_AD25'
    """).fetchone()[0]
    con.close()

    row_js = [
        r["rmse_direct_m"] for r in js["daily_72h_all_pairs"]
        if r["reach_zone"] == "ALL" and r["water_level_mode"] == "DIRECT_TIDE" and r["mission_arm"] == "PS_3M_NEG_NDWI_AD25"
    ][0]
    assert abs(float(row_db) - float(row_js)) < 1e-4

    gp_path = C.REPO_ROOT / "gist250-geoportal" / "data" / "step6_validation_metrics.json"
    if gp_path.exists():
        gp_txt = gp_path.read_text(encoding="utf-8")
        gp = json.loads(gp_txt)
        if "v3_1_direct_ps_rmse_m" in gp:
            assert abs(float(gp["v3_1_direct_ps_rmse_m"]) - float(row_db)) < 1e-2
