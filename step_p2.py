import sys
sys.dont_write_bytecode = True
"""Step P2 — roof/riprap-safe seeds, geometric holdouts, purged 1:1:1:1 OOF MLP (INV-04). JSON weights, float64 inference."""
import json
import numpy as np, pandas as pd, rasterio
from scipy.ndimage import uniform_filter, minimum_filter, binary_dilation
from skimage.morphology import disk, remove_small_objects
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import f1_score
import config_v3 as C
import geom_v3 as G

FEATS = ["B", "G", "R", "NIR", "nd_nir_g", "nd_nir_b", "nd_nir_r", "nd_b_r"]
FEAT_NAMES = FEATS + ["std_" + f for f in FEATS]


def nd(a, b):
    s = a + b
    return np.where(np.abs(s) >= 1e-6, (a - b) / np.where(np.abs(s) >= 1e-6, s, 1.0), 0.0)


def std5(x):
    x = x.astype(np.float64)
    m = uniform_filter(x, size=5, mode="nearest"); m2 = uniform_filter(x * x, size=5, mode="nearest")
    return np.sqrt(np.maximum(m2 - m * m, 0.0))


def feature_maps(sr4):
    B, Gr, R, N = [sr4[i].astype(np.float64) for i in range(4)]
    base = [B, Gr, R, N, nd(N, Gr), nd(N, B), nd(N, R), nd(B, R)]
    return np.stack(base + [std5(x) for x in base])  # [16,H,W] float64


def load_strip(sid):
    with rasterio.open(C.STRIP_DIR / f"{sid}_sr4b.tif") as s:
        sr4 = s.read()
    with rasterio.open(C.STRIP_DIR / f"{sid}_mask.tif") as s:
        m = s.read()
    return sr4, m[0].astype(bool), m[1].astype(bool)


def seeds(sr4, s, w, feat_valid):
    B, Gr, R, N = [sr4[i].astype(np.float64) for i in range(4)]
    vis = (B + Gr + R) / 3.0; vstd = std5(vis)
    ndwi = nd(Gr, N); ndvi = nd(N, R); warm = (R + Gr) / np.maximum(2 * B, 1e-4)
    urb = feat_valid & (s <= -35.0); ocean = feat_valid & (s >= w + 180.0)
    elig = feat_valid & ~binary_dilation(urb | ocean, structure=disk(5))
    r0 = elig & (((s >= -20) & (s <= -3) & (ndwi < 0.12)) |
                 ((s > -3) & (s <= w + 40) & (((vis < 0.085) & (ndwi <= 0.02)) | ((warm < 1.08) & (ndwi <= 0.0) & (s <= 12.0)) | (ndvi >= 0.25))))
    r1 = elig & (s >= 0) & (s <= w + 55) & (ndwi >= -0.45) & (ndwi <= -0.08) & (ndvi < 0.18) & (vis >= 0.10) & (warm >= 1.14) & (vstd < 0.022)
    r2 = elig & (s >= np.maximum(10.0, w - 45.0)) & (s <= w + 110) & (ndwi > 0.02) & (ndwi < 0.28) & ((vis >= 0.22) | ((vis >= 0.15) & (vstd >= 0.022))) & (warm < 1.14)
    r3 = elig & (s >= w + 30) & (s <= w + 165) & (ndwi >= 0.28) & (N < 0.05) & (vis < 0.12)
    raw = [r0, r1, r2, r3]
    out = []
    for c in range(4):
        o = np.zeros_like(raw[0])
        for m in range(4):
            if m != c: o |= raw[m]
        out.append(raw[c] & ~o)
    assert sum(x.astype(int) for x in out).max() <= 1
    return out, urb, ocean


def forward(X, scaler_mean, scaler_scale, coefs, intercepts):
    a = (X - np.asarray(scaler_mean)) / np.asarray(scaler_scale)
    for k, (W, b) in enumerate(zip(coefs, intercepts)):
        a = a @ np.asarray(W) + np.asarray(b)
        if k < len(coefs) - 1:
            a = np.maximum(a, 0.0)
    a = a - a.max(1, keepdims=True); e = np.exp(a)
    return e / e.sum(1, keepdims=True)


def main():
    with C.v3_lock(), C.rtk_guard():
        C.begin_step(2)
        C.assert_no_rtk_static([__file__])
        C.verify_bronze(False)
        g = G.grid_spec(); in_roi = G.roi_mask(g); tr = G.load_transects()
        s, w = G.s_w_grid(g, tr)
        qa = pd.read_parquet(C.OUT["silver_models"] / "strip_qa_v3.parquet")
        us = qa[qa.usable].sort_values(["t_strip_utc", "strip_id"]).reset_index(drop=True)
        n = len(us); C.log(f"[P2] usable strips={n}")
        assert n >= 20
        tsec = us.t_strip_utc.astype("datetime64[ns, UTC]").astype("int64").to_numpy() / 1e9
        sid_list = us.strip_id.tolist()
        # seed sampling per strip
        samples = {}   # sid -> (X[n,16], y[n])
        cache = {}
        for sid in sid_list:
            sr4, in_fp, vc = load_strip(sid)
            fvp = minimum_filter(vc.astype(np.uint8), size=5, mode="constant", cval=0) == 1
            fv = fvp & in_roi
            sd, urb, ocean = seeds(sr4, s, w, fv)
            fm = feature_maps(sr4)
            rng = np.random.default_rng(42)
            Xs, ys = [], []
            for c in range(4):
                idx = np.flatnonzero(sd[c].ravel())
                if len(idx) > 2000: idx = rng.choice(idx, 2000, replace=False)
                Xs.append(fm.reshape(16, -1)[:, idx].T); ys.append(np.full(len(idx), c))
            samples[sid] = (np.vstack(Xs), np.concatenate(ys))
            cache[sid] = dict(fv=fv, urb=urb, ocean=ocean)
            del fm
        counts = {c: sum((samples[x][1] == c).sum() for x in sid_list) for c in range(4)}
        C.log(f"[P2] seed totals per class {counts}")
        folds = np.array_split(np.arange(n), 5)
        model = dict(schema_version="3.0", feature_names=FEAT_NAMES, classes=[0, 1, 2, 3], folds=[])
        pred_class = {}
        seed_true, seed_pred = [], []
        min_gap = 1e18
        for k, ev in enumerate(folds):
            evs = set(ev.tolist())
            tr_idx = [j for j in range(n) if j not in evs and min(abs(tsec[j] - tsec[i]) for i in ev) > 86400.0]
            gap = min(min(abs(tsec[j] - tsec[i]) for i in ev) for j in tr_idx)
            min_gap = min(min_gap, gap)
            Xtr = np.vstack([samples[sid_list[j]][0] for j in tr_idx]); ytr = np.concatenate([samples[sid_list[j]][1] for j in tr_idx])
            nb = min(25000, min(int((ytr == c).sum()) for c in range(4)))
            assert nb >= 500, f"fold {k}: n_bal={nb}"
            rng = np.random.default_rng(42)
            sel = np.concatenate([rng.choice(np.flatnonzero(ytr == c), nb, replace=False) for c in range(4)])
            sc = StandardScaler().fit(Xtr[sel])
            clf = MLPClassifier((100, 50), activation="relu", solver="adam", random_state=42, max_iter=300).fit(sc.transform(Xtr[sel]), ytr[sel])
            mp = dict(fold_id=k, eval_strip_ids=[sid_list[i] for i in ev], train_strip_ids=[sid_list[j] for j in tr_idx],
                      n_balanced_per_class=int(nb), scaler_mean=sc.mean_.tolist(), scaler_scale=sc.scale_.tolist(),
                      coefs=[c.tolist() for c in clf.coefs_], intercepts=[b.tolist() for b in clf.intercepts_])
            model["folds"].append(mp)
            C.log(f"[P2] fold {k}: train_strips={len(tr_idx)} n_bal={nb} min_gap_h={gap/3600:.1f}")
            for i in ev:
                sid = sid_list[i]
                sr4, _, _ = load_strip(sid)
                fm = feature_maps(sr4); fv = cache[sid]["fv"]
                Xp = fm.reshape(16, -1)[:, fv.ravel()].T
                P = forward(Xp, mp["scaler_mean"], mp["scaler_scale"], mp["coefs"], mp["intercepts"])
                if i == ev[0]:
                    ref = clf.predict_proba(sc.transform(Xp[:2000]))
                    assert np.abs(ref - forward(Xp[:2000], mp["scaler_mean"], mp["scaler_scale"], mp["coefs"], mp["intercepts"])).max() < 1e-9
                im = np.full(fv.shape, 255, np.uint8)
                im[fv] = P.argmax(1).astype(np.uint8)
                sand = remove_small_objects(im == 1, min_size=50, connectivity=1)
                im = np.where((im == 1) & ~sand, 0, im).astype(np.uint8)
                im[~fv] = 255
                # seed F1 on held-out seeds
                Xs, ys = samples[sid]
                seed_true.append(ys); seed_pred.append(forward(Xs, mp["scaler_mean"], mp["scaler_scale"], mp["coefs"], mp["intercepts"]).argmax(1))
                pred_class[sid] = im
        # write class rasters + metrics
        u_tot = u_oth = u_fs = o_tot = o_ok = 0
        sha = {}
        for sid, im in pred_class.items():
            urb, oc = cache[sid]["urb"], cache[sid]["ocean"]
            u_tot += urb.sum(); u_oth += (im[urb] == 0).sum(); u_fs += (im[urb] == 1).sum()
            o_tot += oc.sum(); o_ok += np.isin(im[oc], [2, 3]).sum()
            p = C.STRIP_DIR / f"{sid}_class_oof.tif"
            tmp = p.with_name(f".{p.name}.tmp")
            with rasterio.open(tmp, "w", driver="GTiff", height=g["H"], width=g["W"], count=1, dtype="uint8", crs=f"EPSG:{C.EPSG}", transform=g["transform"], nodata=255) as d:
                d.write(im, 1)
            import os; os.replace(tmp, p); sha[sid] = C.sha256(p)
        yt, yp = np.concatenate(seed_true), np.concatenate(seed_pred)
        metrics = dict(n_usable_strips=n, min_train_eval_gap_hours=float(min_gap / 3600),
                       carto_urban_other_purity=float(u_oth / u_tot), carto_urban_false_sand_rate=float(u_fs / u_tot),
                       carto_ocean_water_purity=float(o_ok / o_tot),
                       oof_seed_macro_f1=float(f1_score(yt, yp, average="macro")),
                       oof_seed_per_class_f1={str(c): float(v) for c, v in enumerate(f1_score(yt, yp, average=None))},
                       class_oof_sha256=sha)
        C.log("[P2] metrics " + json.dumps({k: v for k, v in metrics.items() if k != "class_oof_sha256"}))
        rd = C.run_dir("p2")
        try:
            (rd / "mlp_4class_sr_oof_v3.json").write_text(json.dumps(model))
            (rd / "mlp_oof_metrics.json").write_text(json.dumps(metrics, indent=1))
            m = metrics
            assert m["carto_urban_other_purity"] >= 0.90, "urban purity gate"
            assert m["carto_urban_false_sand_rate"] <= 0.05, "urban false sand gate"
            assert m["carto_ocean_water_purity"] >= 0.90, "ocean purity gate"
            assert m["oof_seed_macro_f1"] >= 0.90, "seed F1 gate"
            assert len(sha) == n
            C.publish({rd / "mlp_4class_sr_oof_v3.json": C.OUT["silver_models"] / "mlp_4class_sr_oof_v3.json",
                       rd / "mlp_oof_metrics.json": C.OUT["silver_models"] / "mlp_oof_metrics.json"}, "p2")
        finally:
            C.safe_rmtree(rd)
        C.log("[P2] OK")


if __name__ == "__main__":
    main()
