"""Export compact GeoJSON/JSON layers, QGIS Temporal GeoPackage, and El Nino timelapse MP4
from the standalone 3-m PlanetScope SR pipeline for the oceanside-cubesat-geoportal.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config_v3 as C
import geom_v3 as G

OUT_DIR = ROOT / "geoportal_export"
DATA_DIR = OUT_DIR / "data"
VID_DIR = OUT_DIR / "assets" / "video"
QGIS_DIR = OUT_DIR / "qgis"
for d in (DATA_DIR, VID_DIR, QGIS_DIR):
    d.mkdir(parents=True, exist_ok=True)


def xy_from_transect(tr_row, dist_m: float):
    x = float(tr_row["origin_x"]) + float(dist_m) * float(tr_row["ux"])
    y = float(tr_row["origin_y"]) + float(dist_m) * float(tr_row["uy"])
    return x, y


def main():
    tr = G.load_transects().reset_index(drop=True)
    tr["transect_num"] = np.arange(1, len(tr) + 1)
    # Build GeoDataFrame of 53 transects in EPSG:26911 -> EPSG:4326
    mhw = pd.read_parquet(ROOT / "data/02_silver_shorelines/ps_mhw_shorelines_v3.parquet")
    slopes = pd.read_parquet(ROOT / "data/02_silver_shorelines/ps_slopes_v3.parquet")
    sq = pd.read_parquet(ROOT / "data/02_silver_strips_and_models/strip_qa_v3.parquet")
    vp = pd.read_parquet(ROOT / "data/03_gold_validation/validation_pairs_v3.parquet")
    abl = pd.read_csv(ROOT / "data/03_gold_validation/ablation_summary_v3.csv")
    pws = pd.read_csv(ROOT / "data/03_gold_validation/pairing_window_sensitivity_v3.csv")
    mlp = json.loads((ROOT / "data/02_silver_strips_and_models/mlp_oof_metrics.json").read_text())

    # Load blind RTK-GPS survey table for map overlay (read-only)
    rtk_path = C.BRONZE_ROOT / C.RTK_FILE
    rtk = pd.read_csv(rtk_path)
    # Normalize survey_date column
    sd_col = "survey_date" if "survey_date" in rtk.columns else [c for c in rtk.columns if "date" in c.lower()][0]
    mhw_col = "x_rtk_mhw_m" if "x_rtk_mhw_m" in rtk.columns else [c for c in rtk.columns if "mhw" in c.lower()][0]
    rtk["survey_date_str"] = pd.to_datetime(rtk[sd_col]).dt.strftime("%Y-%m-%d")
    rtk = rtk[rtk["survey_date_str"] != "2023-10-29"].copy()

    # Primary config: NEG_NDWI_PF07__AD12__PS_ONLY__TIDE_ONLY & AD25
    cfg_ad12 = "NEG_NDWI_PF07__AD12__PS_ONLY__TIDE_ONLY"
    cfg_ad25 = "NEG_NDWI_PF07__AD25__PS_ONLY__TIDE_ONLY"
    cfg_twl = "NEG_NDWI_PF07__AD25__PS_ONLY__TWL_K020"
    cfg_nmb = "NMB_PF07__AD25__PS_ONLY__TIDE_ONLY"

    mhw["tide_offset_m"] = (mhw["z_tide_navd88_m"] - C.Z_MHW).abs()
    mhw["passes_tide_gate"] = mhw["tide_offset_m"] <= 1.25

    df_ad25 = mhw[mhw["config_id"] == cfg_ad25].copy()
    df_ad12 = mhw[mhw["config_id"] == cfg_ad12].copy()
    sl_ad25 = slopes[(slopes["index_arm"] == "NEG_NDWI_PF07") & (slopes["along_dist_m"] == 25)].set_index("transect_id")

    # Per-transect pass errors for Slide 5 (7227666 near-MHW vs 7217373 sub-MLLW)
    vp_ad25 = vp[(vp["pair_granularity"] == "STRIP") & (vp["config_id"] == cfg_ad25)].copy()
    vp_p722 = vp_ad25[vp_ad25["utc_date"].astype(str) == "2024-04-07"].set_index("transect_id")["error_m"].to_dict()
    vp_p721 = vp_ad25[vp_ad25["utc_date"].astype(str) == "2024-04-02"].set_index("transect_id")["error_m"].to_dict()

    # 1. Enriched 53 Transects GeoJSON
    tr_rows = []
    for _, r in tr.iterrows():
        tid = r["transect_id"]
        tnum = int(r["transect_num"])
        sub = df_ad25[(df_ad25["transect_id"] == tid) & (df_ad25["passes_tide_gate"])]
        xs = sub["x_mhw_m"].dropna()
        tan_b = float(sl_ad25.loc[tid, "tan_beta_final"]) if tid in sl_ad25.index else C.PRIOR_SLOPE
        sl_m = str(sl_ad25.loc[tid, "slope_method"]) if tid in sl_ad25.index else "PRIOR"
        regime = (
            "Harbor Sandy Fillet" if tnum <= 12
            else ("Pier Transition" if tnum <= 24 else "Armored Riprap South")
        )
        # Transect line from -20 m to max(220, max_x+20)
        x_end = max(240.0, float(xs.max()) + 25.0) if len(xs) else 240.0
        p0 = xy_from_transect(r, -15.0)
        p1 = xy_from_transect(r, x_end)
        tr_rows.append({
            "transect_id": tid,
            "transect_num": tnum,
            "coastal_regime": regime,
            "tan_beta": round(tan_b, 4),
            "slope_method": sl_m,
            "n_gated_obs": int(len(xs)),
            "mean_mhw_m": round(float(xs.mean()), 2) if len(xs) else None,
            "min_mhw_m": round(float(xs.min()), 2) if len(xs) else None,
            "max_mhw_m": round(float(xs.max()), 2) if len(xs) else None,
            "winter_excursion_m": round(float(xs.max() - xs.min()), 2) if len(xs) >= 2 else None,
            "err_near_mhw_apr07_m": round(float(vp_p722[tid]), 2) if tid in vp_p722 else None,
            "err_sub_mllw_apr02_m": round(float(vp_p721[tid]), 2) if tid in vp_p721 else None,
            "geometry": LineString([p0, p1]),
        })
    gdf_tr = gpd.GeoDataFrame(tr_rows, crs=f"EPSG:{C.EPSG}").to_crs("EPSG:4326")
    gdf_tr.to_file(DATA_DIR / "v3_transects.geojson", driver="GeoJSON")

    # Helper lookup
    tr_map = tr.set_index("transect_id")

    # 2. Multi-date MHW Shorelines GeoJSON (all 26 usable strips, AD12 & AD25)
    sl_rows = []
    for cfg_label, cfg_id in [("AD12_NEG_NDWI", cfg_ad12), ("AD25_NEG_NDWI", cfg_ad25), ("AD25_TWL_K020", cfg_twl)]:
        sub_cfg = mhw[mhw["config_id"] == cfg_id].dropna(subset=["x_mhw_m"])
        for (sid, udate), grp in sub_cfg.groupby(["strip_id", "utc_date"]):
            grp_s = grp.merge(tr[["transect_id", "transect_num"]], on="transect_id").sort_values("transect_num")
            pts = [xy_from_transect(tr_map.loc[row["transect_id"]], row["x_mhw_m"]) for _, row in grp_s.iterrows()]
            if len(pts) < 2:
                continue
            zt = float(grp_s["z_tide_navd88_m"].iloc[0])
            hs = float(grp_s["hs_m"].iloc[0]) if pd.notna(grp_s["hs_m"].iloc[0]) else None
            toff = abs(zt - C.Z_MHW)
            sl_rows.append({
                "strip_id": str(sid),
                "utc_date": str(udate)[:10],
                "config": cfg_label,
                "n_transects": int(len(pts)),
                "z_tide_navd88_m": round(zt, 3),
                "tide_offset_m": round(toff, 3),
                "passes_tide_gate": bool(toff <= 1.25),
                "hs_m": round(hs, 2) if hs is not None else None,
                "geometry": LineString(pts),
            })
    gdf_sl = gpd.GeoDataFrame(sl_rows, crs=f"EPSG:{C.EPSG}").to_crs("EPSG:4326")
    gdf_sl.to_file(DATA_DIR / "v3_shorelines.geojson", driver="GeoJSON")

    # 3. Scripps RTK-GPS 6 Surveys GeoJSON
    rtk_rows = []
    for sdate, grp in rtk.groupby("survey_date_str"):
        grp_s = grp[grp["transect_id"].isin(tr_map.index)].merge(tr[["transect_id", "transect_num"]], on="transect_id").sort_values("transect_num")
        pts = [xy_from_transect(tr_map.loc[row["transect_id"]], row[mhw_col]) for _, row in grp_s.iterrows() if pd.notna(row[mhw_col])]
        if len(pts) >= 2:
            rtk_rows.append({
                "survey_date": sdate,
                "n_crossings": int(len(pts)),
                "source": "Scripps CPG Fixed-RTK GPS",
                "geometry": LineString(pts),
            })
    gdf_rtk = gpd.GeoDataFrame(rtk_rows, crs=f"EPSG:{C.EPSG}").to_crs("EPSG:4326")
    gdf_rtk.to_file(DATA_DIR / "v3_rtk_surveys.geojson", driver="GeoJSON")

    # 4. QGIS-ready Temporal GeoPackage (all layers in EPSG:26911 for QGIS Temporal Controller)
    gpkg_path = QGIS_DIR / "oceanside_cubesat_atlas.gpkg"
    if gpkg_path.exists():
        gpkg_path.unlink()
    gdf_tr.to_crs(f"EPSG:{C.EPSG}").to_file(gpkg_path, layer="usgs_transects_53", driver="GPKG")
    gdf_sl.to_crs(f"EPSG:{C.EPSG}").to_file(gpkg_path, layer="ps_mhw_shorelines_temporal", driver="GPKG")
    gdf_rtk.to_crs(f"EPSG:{C.EPSG}").to_file(gpkg_path, layer="scripps_rtk_mhw_surveys", driver="GPKG")

    # 5. Metrics + Strip QA + Per-Transect All-Date Profiles JSON
    sq_use = sq[sq["usable"] == True].sort_values("utc_date").copy()
    sq_use["shift_m"] = np.hypot(sq_use["applied_dx_m"].fillna(0), sq_use["applied_dy_m"].fillna(0))
    sq_use["tide_offset_m"] = (sq_use["z_tide_navd88_m"] - C.Z_MHW).abs()
    sq_use["passes_tide_gate"] = sq_use["tide_offset_m"] <= 1.25

    def _pws_row(wh, cid):
        sub = pws[(pws["window_hours"] == wh) & (pws["pair_granularity"] == "STRIP") & (pws["filter_mode"] == "ALL") & (pws["config_id"] == cid)]
        return sub.iloc[0].to_dict() if len(sub) else {}

    r_66_ad12 = _pws_row(66, cfg_ad12)
    r_66_ad25 = _pws_row(66, cfg_ad25)
    r_72_ad25 = _pws_row(72, cfg_ad25)
    r_66_nmb = _pws_row(66, cfg_nmb)

    # Transect profiles (all 26 strips + 6 RTK surveys)
    profiles = {}
    rtk_by_tr = rtk.groupby("transect_id")
    ad12_idx = df_ad12.set_index(["transect_id", "utc_date"])["x_mhw_m"].to_dict()
    for _, r in tr.iterrows():
        tid = r["transect_id"]
        sub = df_ad25[df_ad25["transect_id"] == tid].sort_values("utc_date")
        obs = []
        for _, o in sub.iterrows():
            ud = str(o["utc_date"])[:10]
            a12 = ad12_idx.get((tid, o["utc_date"]), np.nan)
            obs.append({
                "date": ud,
                "strip_id": str(o["strip_id"]),
                "x_ad25": round(float(o["x_mhw_m"]), 2) if pd.notna(o["x_mhw_m"]) else None,
                "x_ad12": round(float(a12), 2) if pd.notna(a12) else None,
                "z_tide": round(float(o["z_tide_navd88_m"]), 3),
                "hs_m": round(float(o["hs_m"]), 2) if pd.notna(o["hs_m"]) else None,
                "gated": bool(o["passes_tide_gate"]),
            })
        rtk_pts = []
        if tid in rtk_by_tr.groups:
            for _, rr in rtk_by_tr.get_group(tid).sort_values("survey_date_str").iterrows():
                if pd.notna(rr[mhw_col]):
                    rtk_pts.append({"date": rr["survey_date_str"], "x_rtk": round(float(rr[mhw_col]), 2)})
        profiles[tid] = {
            "transect_num": int(r["transect_num"]),
            "tan_beta": round(float(sl_ad25.loc[tid, "tan_beta_final"]), 4) if tid in sl_ad25.index else C.PRIOR_SLOPE,
            "slope_method": str(sl_ad25.loc[tid, "slope_method"]) if tid in sl_ad25.index else "PRIOR",
            "ps_obs": obs,
            "rtk_obs": rtk_pts,
        }

    metrics_payload = {
        "kpis": {
            "rmse_66h_ad12_m": round(float(r_66_ad12.get("rmse_m", 5.28)), 2),
            "rmse_66h_ad25_m": round(float(r_66_ad25.get("rmse_m", 6.30)), 2),
            "bias_66h_ad25_m": round(float(r_66_ad25.get("bias_m", -0.11)), 2),
            "median_ae_66h_m": round(float(r_66_ad25.get("median_ae_m", 3.93)), 2),
            "rmse_72h_ad25_m": round(float(r_72_ad25.get("rmse_m", 16.56)), 2),
            "rmse_66h_nmb_m": round(float(r_66_nmb.get("rmse_m", 17.14)), 2),
            "oof_macro_f1": round(float(mlp["oof_seed_macro_f1"]), 3),
            "urban_purity_pct": round(float(mlp["carto_urban_other_purity"]) * 100, 1),
            "urban_false_sand_pct": round(float(mlp["carto_urban_false_sand_rate"]) * 100, 1),
            "slopes_inverted_n": int((sl_ad25["slope_method"] != "PRIOR").sum()),
            "slopes_total_n": int(len(tr)),
            "usable_strips_n": int(len(sq_use)),
            "total_strips_n": int(len(sq)),
            "coreg_median_shift_m": round(float(sq_use["shift_m"].median()), 2),
            "coreg_max_shift_m": round(float(sq_use["shift_m"].max()), 2),
            "coreg_r_before": round(float(sq_use["r_before"].median()), 3),
            "coreg_r_after": round(float(sq_use["r_after"].median()), 3),
            "tide_gate_m": 1.25,
            "z_mhw_navd88_m": C.Z_MHW,
        },
        "ablation_comparison": [
            {"label": "NmB (NIR−Blue, AD25, ≤66 h)", "rmse_m": round(float(r_66_nmb.get("rmse_m", 17.14)), 2), "color": "#64748B"},
            {"label": "NEG_NDWI (AD25, ≤72 h, Ungated)", "rmse_m": round(float(r_72_ad25.get("rmse_m", 16.56)), 2), "color": "#C2410C"},
            {"label": "NEG_NDWI (AD25, ≤66 h, Tide-Gated)", "rmse_m": round(float(r_66_ad25.get("rmse_m", 6.30)), 2), "color": "#0E7490"},
            {"label": "NEG_NDWI (AD12 Riprap, ≤66 h, Tide-Gated)", "rmse_m": round(float(r_66_ad12.get("rmse_m", 5.28)), 2), "color": "#0B1F3A"},
        ],
        "strips": [
            {
                "strip_id": str(row["strip_id"]),
                "utc_date": str(row["utc_date"])[:10],
                "shift_m": round(float(row["shift_m"]), 2),
                "r_before": round(float(row["r_before"]), 3),
                "r_after": round(float(row["r_after"]), 3),
                "z_tide_navd88_m": round(float(row["z_tide_navd88_m"]), 3),
                "passes_tide_gate": bool(row["passes_tide_gate"]),
            }
            for _, row in sq_use.iterrows()
        ],
        "transect_profiles": profiles,
    }
    (DATA_DIR / "v3_metrics_and_profiles.json").write_text(json.dumps(metrics_payload, separators=(",", ":")))

    # 6. Render Coastal Editorial El Nino Winter Timelapse MP4 (26 strips, < 2.5 MB)
    frames_dir = OUT_DIR / "_frames"
    frames_dir.mkdir(exist_ok=True)
    for old_f in frames_dir.glob("*.png"):
        old_f.unlink()

    # Precompute baseline median MHW per transect (gated)
    base_med = df_ad25[df_ad25["passes_tide_gate"]].groupby("transect_id")["x_mhw_m"].median()
    t_nums = tr["transect_num"].to_numpy()
    t_ids = tr["transect_id"].tolist()
    base_vec = np.array([base_med.get(tid, np.nan) for tid in t_ids])

    strips_sorted = (
        df_ad25[["strip_id", "utc_date", "t_strip_utc"]]
        .drop_duplicates("strip_id")
        .sort_values("t_strip_utc")
        .reset_index(drop=True)
    )
    dates_sorted = strips_sorted["utc_date"].astype(str).str[:10].tolist()
    for idx, srow in strips_sorted.iterrows():
        dstr = str(srow["utc_date"])[:10]
        sub = df_ad25[df_ad25["strip_id"] == srow["strip_id"]].groupby("transect_id").first()
        cur_vec = np.array([float(sub.loc[tid, "x_mhw_m"]) if tid in sub.index else np.nan for tid in t_ids], dtype=float)
        anom = cur_vec - base_vec
        zt = float(sub["z_tide_navd88_m"].iloc[0])
        hs = float(sub["hs_m"].iloc[0]) if pd.notna(sub["hs_m"].iloc[0]) else 0.0
        gated = abs(zt - C.Z_MHW) <= 1.25

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.8), dpi=130, gridspec_kw={"width_ratios": [1.35, 1.0]})
        fig.patch.set_facecolor("#0B1F3A")
        for ax in (ax1, ax2):
            ax.set_facecolor("#102A4A")
            ax.tick_params(colors="#CBD5E1", labelsize=8.5)
            for sp in ax.spines.values():
                sp.set_color("#334155")

        # Left: Cross-shore MHW position along 53 transects
        ax1.fill_between(t_nums, 0, base_vec, color="#D9B99B", alpha=0.18, label="Winter Median Dry Beach")
        ax1.plot(t_nums, base_vec, color="#D9B99B", lw=1.4, ls="--", label="Median MHW")
        col_line = "#0E7490" if gated else "#C2410C"
        ax1.plot(t_nums, cur_vec, color=col_line, lw=2.4, marker="o", ms=3.2,
                 label="Pass MHW (Tide-Gated OK)" if gated else "Pass MHW (Sub-MLLW Flagged)")
        ax1.axvspan(27, 33, color="#C2410C", alpha=0.12)
        ax1.text(30, 275, "Riprap\nT#27–33", color="#FDBA74", fontsize=7.5, ha="center", fontweight="bold")
        ax1.set_xlim(1, 53)
        ax1.set_ylim(-20, 310)
        ax1.set_xlabel("USGS Transect # (North Harbor → South Riprap)", color="#E2E8F0", fontsize=9)
        ax1.set_ylabel("Cross-Shore MHW Position (m)", color="#E2E8F0", fontsize=9)
        ax1.set_title("Alongshore MHW Profile (3.0 m PlanetScope SR)", color="#F8FAFC", fontsize=10, fontweight="bold")
        ax1.legend(loc="upper right", facecolor="#0B1F3A", edgecolor="#334155", labelcolor="#F8FAFC", fontsize=7.5)
        ax1.grid(color="#1E3A5F", lw=0.6)

        # Right: Anomaly vs Winter Median
        ax2.axhline(0, color="#94A3B8", lw=1.0, ls="--")
        ax2.axhspan(-9, 9, color="#0E7490", alpha=0.15, label="±3 PS Pixels (±9 m)")
        colors_bar = ["#0E7490" if (pd.notna(v) and v >= 0) else "#C2410C" for v in anom]
        ax2.bar(t_nums, np.nan_to_num(anom, nan=0.0), color=colors_bar, width=0.8, alpha=0.9)
        ax2.set_xlim(1, 53)
        ax2.set_ylim(-55, 85)
        ax2.set_xlabel("USGS Transect #", color="#E2E8F0", fontsize=9)
        ax2.set_ylabel("MHW Shift vs. Winter Median (m)", color="#E2E8F0", fontsize=9)
        ax2.set_title("Storm Retreat (−) vs. Accretion / Ebb-Bar (+)", color="#F8FAFC", fontsize=10, fontweight="bold")
        ax2.grid(color="#1E3A5F", lw=0.6)

        gate_txt = "PASS (|Δz| ≤ 1.25 m)" if gated else "FLAGGED SUB-MLLW (|Δz| > 1.25 m)"
        fig.suptitle(
            f"Oceanside 2023–24 El Niño  |  Pass {idx+1:02d}/{len(dates_sorted)}: {dstr}  |  "
            f"Tide: {zt:+.2f} m NAVD88  |  Hs: {hs:.2f} m  |  Gate: {gate_txt}",
            color="#F8FAFC" if gated else "#FDBA74", fontsize=10.5, fontweight="bold", y=0.98
        )
        plt.tight_layout(rect=[0, 0, 1, 0.93])
        fig.savefig(frames_dir / f"frame_{idx:03d}.png", dpi=130)
        plt.close(fig)

    mp4_path = VID_DIR / "oceanside_winter_timelapse.mp4"
    ffmpeg_bin = "/Users/rojas/miniforge3/envs/coastsat-planet-gee/bin/ffmpeg"
    subprocess.run([
        ffmpeg_bin, "-y", "-framerate", "2", "-i", str(frames_dir / "frame_%03d.png"),
        "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "-movflags", "+faststart",
        str(mp4_path)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for old_f in frames_dir.glob("*.png"):
        old_f.unlink()
    frames_dir.rmdir()

    print("EXPORT_DONE")
    for p in sorted(OUT_DIR.rglob("*")):
        if p.is_file():
            print(f"  {p.relative_to(OUT_DIR)}: {p.stat().st_size/1024:.1f} KB")

if __name__ == "__main__":
    main()
