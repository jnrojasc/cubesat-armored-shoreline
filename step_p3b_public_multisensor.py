import sys
sys.dont_write_bytecode = True
"""step_p3b_public_multisensor.py — Blind extraction of Sentinel-2 (10m) & Landsat 8/9 (15m pan & 30m native) CoastSat waterlines,
unified with Modelo v3 PlanetScope (3.0m SR) onto the 53 Oceanside transects + single-sensor slope estimation.
Zero RTK access enforced by static AST check, pre-unlink, and runtime rtk_guard_v3_1() (INV-00, INV-01, INV-02).
"""
import io
import os
import time
import urllib.request
import zipfile
from pathlib import Path

import ee
import numpy as np
import pandas as pd
import rasterio
from dotenv import load_dotenv
from scipy.ndimage import binary_opening as sp_binary_opening
from skimage.morphology import remove_small_objects
import warnings

import config_v3 as C
import step_p4 as P4
import v3_1_common as V

MAX_DL_BYTES = 64 * 1024 * 1024


def init_gee():
    load_dotenv(Path.home() / ".config" / "planetscope" / ".env")
    proj = os.environ.get("GEE_PROJECT_ID", C.GEE_PROJECT)
    ee.Initialize(project=proj)


def _verify_grid_exact(tif_path: Path, g: dict) -> bool:
    try:
        with rasterio.open(tif_path) as src:
            return (
                src.width == g["W"]
                and src.height == g["H"]
                and np.allclose(tuple(src.transform)[:6], tuple(g["transform"])[:6], atol=1e-4)
            )
    except Exception:
        return False


def download_gee_geotiff(img: ee.Image, g: dict, dst_path: Path):
    """Atomic .tmp_<pid> -> os.replace() GEE ROI-exact GeoTIFF download to NVMe scratch (step_p0.py parity)."""
    if dst_path.exists() and _verify_grid_exact(dst_path, g):
        return
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    region = ee.Geometry.Rectangle(
        [g["xmin"], g["ymin"], g["xmax"], g["ymax"]], proj=f"EPSG:{C.EPSG}", geodesic=False
    )
    params = dict(
        crs=f"EPSG:{C.EPSG}",
        region=region,
        dimensions=f"{g['W']}x{g['H']}",
        format="GEO_TIFF",
    )
    last_err = None
    for attempt in range(4):
        try:
            url = img.getDownloadURL(params)
            with urllib.request.urlopen(url, timeout=60) as resp:
                raw = resp.read(MAX_DL_BYTES + 1)
            if len(raw) > MAX_DL_BYTES:
                raise ValueError(f"GEE download exceeded 64 MB for {dst_path.name}")
            if raw[:4] in (b"II*\x00", b"MM\x00*"):
                tif_bytes = raw
            elif raw[:4] == b"PK\x03\x04":
                with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                    infos = zf.infolist()
                    assert len(infos) <= 4
                    for inf in infos:
                        assert not inf.filename.startswith("/") and ".." not in inf.filename
                    tifs = [i for i in infos if i.filename.lower().endswith((".tif", ".tiff"))]
                    assert len(tifs) == 1
                    tif_bytes = zf.open(tifs[0]).read(MAX_DL_BYTES + 1)
                    assert len(tif_bytes) <= MAX_DL_BYTES and tif_bytes[:4] in (b"II*\x00", b"MM\x00*")
            else:
                raise ValueError(f"Invalid TIFF header for {dst_path.name}")
            tmp = dst_path.with_name(f".{dst_path.name}.tmp_{os.getpid()}")
            tmp.write_bytes(tif_bytes)
            assert _verify_grid_exact(tmp, g), f"Downloaded {dst_path.name} failed exact affine grid assertion"
            os.replace(tmp, dst_path)
            return
        except Exception as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed GEE export {dst_path.name}: {C.scrub(last_err)}")


def interp_noaa_tide(noaa_df: pd.DataFrame, t_utc: pd.Timestamp) -> float:
    ts = noaa_df["time_utc"].astype("datetime64[ns, UTC]").astype("int64").to_numpy()
    zs = noaa_df["z_tide_navd88_m"].to_numpy(float)
    q = int(pd.Timestamp(t_utc).tz_convert("UTC").as_unit("ns").value)
    idx = int(np.searchsorted(ts, q))
    if idx == 0 or idx >= len(ts):
        raise RuntimeError(f"Timestamp {t_utc} outside verified NOAA tide range")
    gap_min = (ts[idx] - ts[idx - 1]) / 1e9 / 60.0
    if gap_min > 18.0:
        raise RuntimeError(f"NOAA tide bracket gap {gap_min:.1f} min > 18.0 min at {t_utc}")
    w = (q - ts[idx - 1]) / max(float(ts[idx] - ts[idx - 1]), 1.0)
    return float(zs[idx - 1] + w * (zs[idx] - zs[idx - 1]))


def process_sentinel2(g10: dict, roi10: np.ndarray, tr: pd.DataFrame, noaa_df: pd.DataFrame, clf_s2):
    import geopandas as gpd
    roi_wgs = gpd.read_file(C.REPO_ROOT / C.P_ROI)
    geom = ee.Geometry(roi_wgs[roi_wgs["beach"] == "Oceanside"].to_crs(4326).geometry.iloc[0].__geo_interface__)

    col_toa = ee.ImageCollection("COPERNICUS/S2_HARMONIZED").filterBounds(geom).filterDate("2023-10-01", "2024-05-01")
    col_cp = ee.ImageCollection("COPERNICUS/S2_CLOUD_PROBABILITY").filterBounds(geom).filterDate("2023-10-01", "2024-05-01")
    col_cs = ee.ImageCollection("GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED").filterBounds(geom).filterDate("2023-10-01", "2024-05-01")

    # Fetch clean list via aggregate_array
    sys_ids = col_toa.aggregate_array("system:index").getInfo()
    t_mss = col_toa.aggregate_array("system:time_start").getInfo()
    mgrss = col_toa.aggregate_array("MGRS_TILE").getInfo()
    cp_ids = set(col_cp.aggregate_array("system:index").getInfo())
    cs_ids = set(col_cs.aggregate_array("system:index").getInfo())

    s2_dir = V.PUBLIC_CACHE / "s2_10m"
    qa_rows, wl_rows = [], []
    n_roi = int(roi10.sum())

    for sid, t_ms, mgrs in sorted(zip(sys_ids, t_mss, mgrss), key=lambda x: (x[1], x[0])):
        assert mgrs == "11SMS", f"Unexpected S2 tile {mgrs}"
        t_utc = pd.to_datetime(t_ms, unit="ms", utc=True)
        utc_date = t_utc.strftime("%Y-%m-%d")
        z_tide = interp_noaa_tide(noaa_df, t_utc)
        has_cp = sid in cp_ids
        has_cs = sid in cs_ids
        aux_ok = bool(has_cp and has_cs)

        ms_path = s2_dir / f"{sid}_ms10.tif"
        qa_path = s2_dir / f"{sid}_qa10.tif"
        if not (_verify_grid_exact(ms_path, g10) and _verify_grid_exact(qa_path, g10)):
            im_toa = ee.Image(f"COPERNICUS/S2_HARMONIZED/{sid}")
            b10 = im_toa.select(["B2", "B3", "B4", "B8"]).divide(10000.0)
            b11 = im_toa.select(["B11"]).resample("bilinear").divide(10000.0)
            im_ms_ee = b10.addBands(b11).unmask(-9999.0).toFloat()
            download_gee_geotiff(im_ms_ee, g10, ms_path)

            qa60 = im_toa.select(["QA60"]).unmask(0).toFloat()
            cp_im = ee.Image(f"COPERNICUS/S2_CLOUD_PROBABILITY/{sid}").select(["probability"]).unmask(100).toFloat() if has_cp else ee.Image.constant(0.0).rename("probability").toFloat()
            cs_im = ee.Image(f"GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED/{sid}").select(["cs_cdf"]).unmask(0.0).toFloat() if has_cs else ee.Image.constant(1.0).rename("cs_cdf").toFloat()
            download_gee_geotiff(qa60.addBands(cp_im).addBands(cs_im), g10, qa_path)

        with rasterio.open(ms_path) as src:
            ms = np.moveaxis(src.read(), 0, -1).astype(np.float64)
        with rasterio.open(qa_path) as src:
            q = src.read()
            qa60_arr, cp_arr, cs_arr = q[0].astype(np.int64), q[1].astype(np.float64), q[2].astype(np.float64)

        nodata = np.any((ms < 0.0) | (~np.isfinite(ms)), axis=2) | ((ms[:, :, 1] == 0) & (ms[:, :, 3] == 0) & (ms[:, :, 4] == 0))
        c_qa60 = (qa60_arr & 0x0C00) != 0  # Bitwise bits 10 & 11 (MIN-01)
        c_cp = sp_binary_opening(cp_arr > 40.0, structure=np.ones((6, 6), dtype=bool)) if has_cp else np.zeros_like(c_qa60)
        c_cs = (cs_arr < 0.60) if has_cs else np.zeros_like(c_qa60)
        cloud_mask = nodata | c_qa60 | c_cp | c_cs
        clear_frac = float((roi10 & (~cloud_mask)).sum() / n_roi)
        usable = bool(aux_ok and (clear_frac >= 0.80))

        n_ok = 0
        if usable:
            ms_clean = np.where(cloud_mask[:, :, None], np.nan, np.clip(ms, 0.0, 1.5))
            cls = V.classify_coastsat_nn(ms_clean, cloud_mask, clf_s2, min_beach_px=50)
            xe = V.expected_waterline_pos(tr, z_tide)
            corr = V.build_corridor_2d_px(g10, tr, xe, half_width_m=50.0)
            segs, t_wi = V.extract_mndwi_contours_2d(ms_clean, cls, cloud_mask, corr, g10, min_length_sl=30.0)
            irows = V.intersect_contours_v3_1(segs, t_wi, tr, xe, along_dist_m=25.0, px_m=10.0, corridor_half_m=50.0)
            for r in irows:
                if r["qc_status"] == "OK":
                    n_ok += 1
                wl_rows.append(dict(
                    mission_arm="S2_10M_MNDWI_AD25", mission="Sentinel-2", px_m=10.0,
                    obs_id=sid, utc_date=utc_date, t_obs_utc=t_utc,
                    z_tide_navd88_m=z_tide, t_wi=t_wi, **r,
                ))
        qa_rows.append(dict(
            mission="Sentinel-2", scene_id=sid, utc_date=utc_date, t_scene_utc=t_utc,
            px_m=10.0, aux_joined=aux_ok, roi_clear_frac=clear_frac, usable=usable,
            z_tide_navd88_m=z_tide, n_transects_ok=n_ok,
        ))
    return qa_rows, wl_rows


def process_landsat(g30: dict, g15: dict, roi30: np.ndarray, tr: pd.DataFrame, noaa_df: pd.DataFrame, clf_l8):
    import geopandas as gpd
    roi_wgs = gpd.read_file(C.REPO_ROOT / C.P_ROI)
    geom = ee.Geometry(roi_wgs[roi_wgs["beach"] == "Oceanside"].to_crs(4326).geometry.iloc[0].__geo_interface__)

    ls_dir = V.PUBLIC_CACHE / "landsat_dual"
    qa_rows, wl_rows = [], []
    n_roi30 = int(roi30.sum())

    scenes = []
    for col_id, sat_tag in [("LANDSAT/LC08/C02/T1_TOA", "Landsat-8"), ("LANDSAT/LC09/C02/T1_TOA", "Landsat-9")]:
        col = ee.ImageCollection(col_id).filterBounds(geom).filterDate("2023-10-01", "2024-05-01")
        sids = col.aggregate_array("system:index").getInfo()
        tmss = col.aggregate_array("system:time_start").getInfo()
        for sid, t_ms in zip(sids, tmss):
            scenes.append((t_ms, col_id, sat_tag, sid))

    for t_ms, col_id, sat_tag, sid in sorted(scenes, key=lambda x: (x[0], x[3])):
        t_utc = pd.to_datetime(t_ms, unit="ms", utc=True)
        utc_date = t_utc.strftime("%Y-%m-%d")
        z_tide = interp_noaa_tide(noaa_df, t_utc)

        ms30_path = ls_dir / f"{sid}_ms30.tif"
        qa30_path = ls_dir / f"{sid}_qa30.tif"
        pan15_path = ls_dir / f"{sid}_pan15.tif"
        if not (_verify_grid_exact(ms30_path, g30) and _verify_grid_exact(qa30_path, g30) and _verify_grid_exact(pan15_path, g15)):
            im = ee.Image(f"{col_id}/{sid}")
            download_gee_geotiff(im.select(["B2", "B3", "B4", "B5", "B6"]).unmask(-9999.0).toFloat(), g30, ms30_path)
            download_gee_geotiff(im.select(["QA_PIXEL"]).unmask(1).toUint16(), g30, qa30_path)
            download_gee_geotiff(im.select(["B8"]).unmask(-9999.0).toFloat(), g15, pan15_path)

        with rasterio.open(ms30_path) as src:
            ms30 = np.moveaxis(src.read(), 0, -1).astype(np.float64)
        with rasterio.open(qa30_path) as src:
            qa30 = src.read(1).astype(np.uint32)
        with rasterio.open(pan15_path) as src:
            pan15 = src.read(1).astype(np.float64)

        nodata30 = np.any((ms30 < 0.0) | (~np.isfinite(ms30)), axis=2) | ((ms30[:, :, 1] == 0) & (ms30[:, :, 3] == 0) & (ms30[:, :, 4] == 0))
        # Bits 1 (dilated), 2 (cirrus), 3 (cloud), 4 (cloud shadow) => mask 0x001E; remove thin beach false alarms < 40 px per CoastSat
        c_bits = (qa30 & 0x001E) != 0
        if int(c_bits.sum()) > 0 and int((~c_bits).sum()) > 0:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                c_bits = remove_small_objects(c_bits, min_size=40, connectivity=1)
        cloud30 = nodata30 | c_bits
        clear_frac = float((roi30 & (~cloud30)).sum() / n_roi30)
        usable = bool(clear_frac >= 0.80)

        n_ok_15, n_ok_30 = 0, 0
        if usable:
            xe = V.expected_waterline_pos(tr, z_tide)
            # 1) LS_30M_NAT_MNDWI_AD25 (native 30 m pan_off=True, ±60 m corridor = ±2.0 px)
            ms30_clean = np.where(cloud30[:, :, None], np.nan, np.clip(ms30, 0.0, 1.5))
            cls30 = V.classify_coastsat_nn(ms30_clean, cloud30, clf_l8, min_beach_px=15)
            corr30 = V.build_corridor_2d_px(g30, tr, xe, half_width_m=60.0)
            segs30, twi30 = V.extract_mndwi_contours_2d(ms30_clean, cls30, cloud30, corr30, g30, min_length_sl=30.0)
            irows30 = V.intersect_contours_v3_1(segs30, twi30, tr, xe, along_dist_m=25.0, px_m=30.0, corridor_half_m=60.0)
            for r in irows30:
                if r["qc_status"] == "OK":
                    n_ok_30 += 1
                wl_rows.append(dict(
                    mission_arm="LS_30M_NAT_MNDWI_AD25", mission="Landsat-8/9", px_m=30.0,
                    obs_id=sid, utc_date=utc_date, t_obs_utc=t_utc,
                    z_tide_navd88_m=z_tide, t_wi=twi30, **r,
                ))

            # 2) LS_15M_PAN_MNDWI_AD25 (CoastSat canonical 15 m PCA pansharpened [B2,B3,B4] + bilinear 15 m [B5,B6])
            ms15_up, valid15 = V.upsample_masked_30_to_15(np.clip(ms30, 0.0, 1.5), ~cloud30, g30, g15)
            cloud15 = (~valid15) | (pan15 < 0.0) | (~np.isfinite(pan15))
            ms15_pan = V.pca_pansharpen_landsat(ms15_up, np.clip(pan15, 0.0, 1.5), cloud15)
            cls15 = V.classify_coastsat_nn(ms15_pan, cloud15, clf_l8, min_beach_px=50)
            corr15 = V.build_corridor_2d_px(g15, tr, xe, half_width_m=50.0)
            segs15, twi15 = V.extract_mndwi_contours_2d(ms15_pan, cls15, cloud15, corr15, g15, min_length_sl=30.0)
            irows15 = V.intersect_contours_v3_1(segs15, twi15, tr, xe, along_dist_m=25.0, px_m=15.0, corridor_half_m=50.0)
            for r in irows15:
                if r["qc_status"] == "OK":
                    n_ok_15 += 1
                wl_rows.append(dict(
                    mission_arm="LS_15M_PAN_MNDWI_AD25", mission="Landsat-8/9", px_m=15.0,
                    obs_id=sid, utc_date=utc_date, t_obs_utc=t_utc,
                    z_tide_navd88_m=z_tide, t_wi=twi15, **r,
                ))

        qa_rows.append(dict(
            mission=sat_tag, scene_id=sid, utc_date=utc_date, t_scene_utc=t_utc,
            px_m=15.0, aux_joined=True, roi_clear_frac=clear_frac, usable=usable,
            z_tide_navd88_m=z_tide, n_transects_ok=n_ok_15,
        ))
    return qa_rows, wl_rows


def load_planetscope_v3_arms(tr: pd.DataFrame) -> pd.DataFrame:
    ps_raw = pd.read_parquet(C.OUT["silver_sl"] / "ps_raw_waterlines_v3.parquet")
    meta = tr[["transect_id", "transect_idx_n2s", "reach_zone"]]
    ps = ps_raw.merge(meta, on="transect_id", how="left")
    arm_map = {
        ("NEG_NDWI_PF07", 25.0): "PS_3M_NEG_NDWI_AD25",
        ("NEG_NDWI_PF07", 12.0): "PS_3M_NEG_NDWI_AD12",
        ("NMB_PF07", 25.0): "PS_3M_NMB_AD25",
    }
    frames = []
    for (idx_arm, ad), m_arm in arm_map.items():
        sub = ps[(ps["index_arm"] == idx_arm) & (ps["along_dist_m"] == ad)].copy()
        assert len(sub) == 26 * 53, f"Expected 1378 PS rows for {m_arm}, got {len(sub)}"
        frames.append(pd.DataFrame(dict(
            mission_arm=m_arm,
            mission="PlanetScope",
            px_m=3.0,
            obs_id=sub["strip_id"].astype(str).values,
            utc_date=sub["utc_date"].astype(str).values,
            t_obs_utc=pd.to_datetime(sub["t_strip_utc"], utc=True).values,
            transect_id=sub["transect_id"].astype(str).values,
            transect_idx_n2s=sub["transect_idx_n2s"].astype(int).values,
            reach_zone=sub["reach_zone"].astype(str).values,
            x_expected_m=sub["x_expected_m"].astype(float).values,
            x_raw_m=sub["x_raw_m"].astype(float).values,
            z_tide_navd88_m=sub["z_tide_navd88_m"].astype(float).values,
            t_wi=sub["t_wi"].astype(float).values,
            qc_status=sub["qc_status"].astype(str).values,
        )))
    return pd.concat(frames, ignore_index=True)


def fit_multisensor_slopes(all_wl: pd.DataFrame, tr: pd.DataFrame) -> pd.DataFrame:
    arms = sorted(all_wl["mission_arm"].unique())
    tids = tr["transect_id"].tolist()
    srows = []
    ok = all_wl[all_wl["qc_status"] == "OK"].copy()
    for arm in arms:
        for tid in tids:
            sub = ok[(ok["mission_arm"] == arm) & (ok["transect_id"] == tid)].copy()
            # Alias t_obs_utc -> t_strip_utc & obs_id -> strip_id for exact step_p4.fit_slope compatibility (MIN-03)
            sub_p4 = pd.DataFrame(dict(
                strip_id=sub["obs_id"].to_numpy(),
                utc_date=sub["utc_date"].to_numpy(),
                t_strip_utc=pd.to_datetime(sub["t_obs_utc"], utc=True).reset_index(drop=True),
                x_raw_m=sub["x_raw_m"].to_numpy(float),
                z_tide_navd88_m=sub["z_tide_navd88_m"].to_numpy(float),
            ))
            fit = P4.fit_slope(sub_p4)
            srows.append(dict(
                mission_arm=arm,
                transect_id=tid,
                n_clusters_supported=int(fit["n_clusters_supported"]),
                tan_beta_final=float(fit["tan_beta_final"]),
                slope_method=str(fit["slope_method"]),
                fallback_reason=str(fit["fallback_reason"]),
            ))
    return pd.DataFrame(srows)


def main():
    V.unlink_stale_rtk_profiles()
    V.assert_no_rtk_static_v3_1([__file__] + [str(C.V3_ROOT / f"step_p{k}.py") for k in range(5)])
    with C.v3_lock(), V.rtk_guard_v3_1():
        C.verify_bronze(False)
        init_gee()
        tr = V.load_transects_v3_1()
        noaa_df = pd.read_parquet(C.OUT["bronze"] / "noaa_9410230_verified_utc.parquet")
        noaa_df["time_utc"] = pd.to_datetime(noaa_df["time_utc"], utc=True)

        clf_s2 = V.load_verified_coastsat_clf("NN_4classes_S2_new.pkl", V.SHA256_NN_S2)
        clf_l8 = V.load_verified_coastsat_clf("NN_4classes_Landsat_latest_new.pkl", V.SHA256_NN_L8)

        g10 = V.grid_spec_px(10.0)
        g15 = V.grid_spec_px(15.0)
        g30 = V.grid_spec_px(30.0)
        roi10 = V.roi_mask_px(g10)
        roi30 = V.roi_mask_px(g30)

        C.log("[P3B-v3.1] Extracting Sentinel-2 (10m) CoastSat waterlines...")
        s2_qa, s2_wl = process_sentinel2(g10, roi10, tr, noaa_df, clf_s2)
        C.log("[P3B-v3.1] Extracting Landsat 8/9 (15m pan & 30m native) CoastSat waterlines...")
        ls_qa, ls_wl = process_landsat(g30, g15, roi30, tr, noaa_df, clf_l8)

        qa_df = pd.DataFrame(s2_qa + ls_qa)
        qa_df["t_scene_utc"] = pd.to_datetime(qa_df["t_scene_utc"], utc=True).astype("datetime64[us, UTC]")

        ps_wl_df = load_planetscope_v3_arms(tr)
        pub_wl_df = pd.DataFrame(s2_wl + ls_wl)
        cols = [
            "mission_arm", "mission", "px_m", "obs_id", "utc_date", "t_obs_utc",
            "transect_id", "transect_idx_n2s", "reach_zone", "x_expected_m",
            "x_raw_m", "z_tide_navd88_m", "t_wi", "qc_status",
        ]
        all_wl = pd.concat([ps_wl_df[cols], pub_wl_df[cols]], ignore_index=True)
        all_wl["t_obs_utc"] = pd.to_datetime(all_wl["t_obs_utc"], utc=True).astype("datetime64[us, UTC]")

        assert len(qa_df) == 66, f"Expected 40 S2 + 26 LS = 66 scenes, got {len(qa_df)}"
        s2_us = int(qa_df[(qa_df.mission == "Sentinel-2") & qa_df.usable].shape[0])
        ls_us = int(qa_df[qa_df.mission.str.startswith("Landsat") & qa_df.usable].shape[0])
        assert s2_us > 0 and ls_us > 0, f"Zero usable scenes: S2={s2_us}, LS={ls_us}"

        slopes_df = fit_multisensor_slopes(all_wl, tr)
        assert len(slopes_df) == 6 * 53

        C.log(f"[P3B-v3.1] Usable scenes: S2={s2_us}/40, LS={ls_us}/26; total raw rows={len(all_wl)}; OK rows={int((all_wl.qc_status=='OK').sum())}")

        rd = C.run_dir("p3b_v3_1")
        try:
            qa_df.to_parquet(rd / "public_scene_qa_v3_1.parquet", index=False)
            all_wl.to_parquet(rd / "multisensor_raw_waterlines_v3_1.parquet", index=False)
            slopes_df.to_parquet(rd / "multisensor_slopes_v3_1.parquet", index=False)
            V.publish_v3_1({
                rd / "public_scene_qa_v3_1.parquet": C.OUT["silver_models"] / "public_scene_qa_v3_1.parquet",
                rd / "multisensor_raw_waterlines_v3_1.parquet": C.OUT["silver_sl"] / "multisensor_raw_waterlines_v3_1.parquet",
                rd / "multisensor_slopes_v3_1.parquet": C.OUT["silver_sl"] / "multisensor_slopes_v3_1.parquet",
            }, "p3b")
        finally:
            C.safe_rmtree(rd)
        C.log("[P3B-v3.1] OK")


if __name__ == "__main__":
    main()
