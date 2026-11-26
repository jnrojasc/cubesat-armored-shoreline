import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd, pytest
import config_v3 as C, geom_v3 as G
import step_p1 as P1, step_p2 as P2, step_p3 as P3, step_p4 as P4, step_p5 as P5


def test_uint16_clean_priority_mosaic():
    assert np.clip(np.uint16(42000) / 10000.0, 0, 1.5) == 1.5
    H = W = 20
    def frame(clean_cols, val):
        sr = np.full((8, H, W), val, np.float32); q = np.zeros((9, H, W), np.uint8); q[8] = 1
        q[0][:, clean_cols] = 1
        return sr, q
    f1 = frame(slice(0, 10), 0.1); f2 = frame(slice(10, 20), 0.2)
    out, fp, q1, q8 = P1.assemble([f1, f2])
    assert q1.all() and fp.all() and abs(out[0, 0, 0] - 0.1) < 1e-6 and abs(out[0, 0, 15] - 0.2) < 1e-6
    f3 = frame(slice(0, 20), 0.3); f3[1][7][:, :5] = 1   # faulty seam
    out, fp, q1, q8 = P1.assemble([f1, f3])
    assert q8[0, 0] == 0


def _synthetic_pair(dx_m, dy_m, n=300):
    rng = np.random.default_rng(1)
    from scipy.ndimage import gaussian_filter, shift as sh
    base = gaussian_filter(rng.random((n + 40, n + 40)), 2.0).astype(np.float32)
    ref = base[20:-20, 20:-20]
    # target = ref content translated by (+dx E,+dy N): sampling shift(-dy... ) applied correction should equal (dx,dy)
    tgt = sh(base, (dy_m / 3.0 * -1.0 * -1.0, -dx_m / 3.0), order=3)[20:-20, 20:-20]
    return ref, tgt


@pytest.mark.parametrize("dx,dy", [(6.12, -2.91), (14.85, 0.0)])
def test_ncc_recovers_shift_bounded(dx, dy):
    ref, tgt = _synthetic_pair(dx, dy)
    v = np.ones(ref.shape, bool)
    sh = P1.Shifter(ref, tgt, v, v)
    r, a, b = P1.ncc_search(sh)
    assert np.hypot(a, b) <= 5.0 + 1e-9
    got_dx, got_dy = b * 3.0, -a * 3.0
    assert abs(got_dx - dx) <= 0.15 + 1e-6 and abs(got_dy - dy) <= 0.15 + 1e-6, (got_dx, got_dy)


def test_seed_disjoint_and_roofs_riprap():
    H = W = 40
    sr4 = np.zeros((4, H, W), np.float32)
    s = np.full((H, W), 80.0); w = np.full((H, W), 150.0)
    fv = np.ones((H, W), bool)
    # roof pixel (s=-10, ndwi_g=+0.05 -> G slightly > NIR, warm~1.02, vis 0.35)
    B_, G_, R_, N_ = 0.34, 0.36, 0.35, 0.327
    sr4[:, :, :] = np.array([B_, G_, R_, N_], np.float32)[:, None, None]
    s[0, 0] = -10.0
    sd, _, _ = P2.seeds(sr4, s, w, fv)
    assert sd[0][0, 0] and not sd[2][0, 0]
    # riprap: s=+4, vis .18, ndwi -.02, warm 1.03
    sr4b = sr4.copy(); sr4b[:, 1, 1] = np.array([0.17, 0.18, 0.19, 0.187], np.float32)
    s[1, 1] = 4.0
    sd, _, _ = P2.seeds(sr4b, s, w, fv)
    assert not sd[2][1, 1]


def test_float64_mlp_matches_sklearn():
    from sklearn.neural_network import MLPClassifier
    from sklearn.preprocessing import StandardScaler
    rng = np.random.default_rng(0); X = rng.normal(size=(400, 16)); y = rng.integers(0, 4, 400)
    sc = StandardScaler().fit(X); m = MLPClassifier((100, 50), random_state=42, max_iter=50).fit(sc.transform(X), y)
    P = P2.forward(X, sc.mean_, sc.scale_, [c for c in m.coefs_], [b for b in m.intercepts_])
    assert np.abs(P - m.predict_proba(sc.transform(X))).max() < 1e-9


def test_transect_geometry_north_to_south():
    tr = G.load_transects()
    assert len(tr) == 53 and tr.origin_y.iloc[0] > tr.origin_y.iloc[52]
    g = G.grid_spec()
    xe = np.clip(tr.usgs_beach_width_m.to_numpy(float), 0, tr.transect_length_m.to_numpy(float))
    corr = P3.corridor(g, tr, xe)
    assert corr.sum() > 1000


def test_thin_beach_threshold_masks_and_minority():
    rng = np.random.default_rng(3)
    H, W = 300, 300
    wi = rng.normal(-0.5, 0.05, (H, W)); wi[:5, :5] = rng.normal(0.4, 0.03, (5, 5))  # 25 px sand
    cls = np.full((H, W), 3, np.uint8)
    fvp = np.ones((H, W), bool); corr = np.ones((H, W), bool)
    t, mode, ns, nw = P3.threshold(wi, cls, fvp, corr)
    assert mode in ("THIN_BEACH_GENERIC", "FAILED")
    if mode == "THIN_BEACH_GENERIC":
        assert -0.5 < t < 0.4


def _mk(n, beta, rng):
    t = pd.date_range("2023-10-01", periods=n, freq="3D", tz="UTC")
    z = 0.8 * np.sin(np.arange(n) * 1.3) + 0.9 + rng.normal(0, 0.02, n)
    x = 100 - z / beta + rng.normal(0, 0.2, n)
    return pd.DataFrame(dict(strip_id=[f"s{i}" for i in range(n)], utc_date=t.strftime("%Y-%m-%d"), t_strip_utc=t.astype("datetime64[us, UTC]"), x_raw_m=x, z_tide_navd88_m=z))


def test_slope_gates_and_zero_clusters():
    r0 = P4.fit_slope(pd.DataFrame(columns=["strip_id", "utc_date", "t_strip_utc", "x_raw_m", "z_tide_navd88_m"]))
    assert r0["slope_method"] == "GENERIC_FALLBACK" and r0["n_clusters_total"] == 0
    for beta in (0.032, 0.110):
        r = P4.fit_slope(_mk(60, beta, np.random.default_rng(5)))
        assert r["slope_method"].startswith("PS_HIGHFREQ"), r
        assert abs(r["tan_beta_final"] - beta) < 0.012
    r = P4.fit_slope(_mk(60, 0.22, np.random.default_rng(5)))
    assert r["slope_method"] == "PS_HIGHFREQ_CLAMPED_STEEP" and r["tan_beta_final"] == 0.2


def test_bootstrap_order_independent_and_static_rtk():
    rng = np.random.default_rng(0); e = rng.normal(1, 3, 100); tid = np.array([f"t{i%10}" for i in range(100)])
    a = P5.metrics(e, True, tid); p = rng.permutation(100); b = P5.metrics(e[p], True, tid[p])
    assert a["rmse_ci95_lo_m"] == b["rmse_ci95_lo_m"]
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    C.assert_no_rtk_static([f"{here}/step_p{k}.py" for k in range(0, 5)])


def test_rtk_runtime_guard_blocks():
    with C.rtk_guard():
        with pytest.raises(PermissionError):
            open(str(C.REPO_ROOT / C.RTK_FILE))
