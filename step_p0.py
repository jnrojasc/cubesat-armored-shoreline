import sys
sys.dont_write_bytecode = True
"""Step P0 — GEE 16-band export (21 m padded 3 m EPSG:26911 grid), S2 B4/CS+ reference, NOAA NAVD tides (INV-00/01/02)."""
import io, json, time, zipfile
from pathlib import Path
import numpy as np, pandas as pd, requests, rasterio
import config_v3 as C
import geom_v3 as G

CAP = 67_108_864
SR_BANDS = [f"B{i}" for i in range(1, 9)]
Q_BANDS = [f"Q{i}" for i in range(1, 9)]


def _fetch(url, dst):
    assert url.startswith("https://")
    last = None
    for attempt in range(4):
        try:
            with requests.get(url, stream=True, timeout=(10, 120)) as r:
                r.raise_for_status()
                buf = bytearray()
                for ch in r.iter_content(1 << 20):
                    buf += ch
                    if len(buf) > CAP:
                        raise ValueError("payload > 64 MB")
            data = bytes(buf)
            if data[:4] == b"PK\x03\x04":
                zf = zipfile.ZipFile(io.BytesIO(data))
                infos = zf.infolist()
                assert len(infos) <= 4
                for i in infos:
                    assert ".." not in i.filename and not i.filename.startswith("/")
                tif = [i for i in infos if i.filename.lower().endswith((".tif", ".tiff"))]
                assert len(tif) == 1
                with zf.open(tif[0]) as f:
                    data = f.read(CAP + 1)
                if len(data) > CAP:
                    raise ValueError("decompressed > 64 MB")
            if data[:4] not in (b"II*\x00", b"MM\x00*"):
                raise ValueError("not a TIFF payload")
            C.atomic_write_bytes(dst, data)
            return
        except Exception as e:  # noqa
            last = e
            time.sleep(2 ** attempt)
    raise RuntimeError(C.scrub(f"download failed: {last}"))


def _dl(img, g, dst):
    # SPEC ERRATUM (empirical): spec said crsTransform+dimensions, never region. Observed: that snaps to the image
    # footprint (2.97 m px); region+crsTransform requests 370 MB. Grid-aligned `region`+`dimensions` (extent = 3.0*W x 3.0*H)
    # yields the exact 3.000 m grid (verified: origin (xmin,ymax), px 3.0). Exact grid is asserted after every download.
    import ee
    region = ee.Geometry.Rectangle([g["xmin"], g["ymin"], g["xmax"], g["ymax"]], proj=f"EPSG:{C.EPSG}", geodesic=False)
    url = img.getDownloadURL(dict(crs=f"EPSG:{C.EPSG}", region=region, dimensions=f"{g['W']}x{g['H']}", format="GEO_TIFF"))
    _fetch(url, dst)


def noaa_tides():
    out = []
    t0, end = pd.Timestamp("2023-09-30"), pd.Timestamp("2024-05-01 23:54")
    while t0 < end:
        t1 = min(t0 + pd.Timedelta(days=29, hours=23), end)
        p = dict(product="water_level", application="coastsat_ps_v3", station=C.NOAA_STATION, datum="NAVD",
                 units="metric", time_zone="gmt", format="json",
                 begin_date=t0.strftime("%Y%m%d %H:%M"), end_date=t1.strftime("%Y%m%d %H:%M"))
        for a in range(4):
            try:
                r = requests.get("https://api.tidesandcurrents.noaa.gov/api/prod/datagetter", params=p, timeout=(10, 120))
                r.raise_for_status(); j = r.json()
                if "error" in j:
                    raise ValueError(j["error"])
                out.append(pd.DataFrame(j["data"])); break
            except Exception as e:  # noqa
                if a == 3:
                    raise RuntimeError(C.scrub(f"NOAA failed: {e}"))
                time.sleep(2 ** a)
        t0 = t1 + pd.Timedelta(minutes=6)
    d = pd.concat(out)
    d["time_utc"] = pd.to_datetime(d.t, utc=True).astype("datetime64[us, UTC]")
    d["z_tide_navd88_m"] = pd.to_numeric(d.v, errors="coerce")
    d = d.dropna(subset=["z_tide_navd88_m"]).drop_duplicates("time_utc").sort_values("time_utc")
    d = d[["time_utc", "z_tide_navd88_m"]].reset_index(drop=True)
    d["station_id"], d["datum"] = C.NOAA_STATION, "NAVD88"
    return d


def main():
    import ee
    with C.v3_lock(), C.rtk_guard():
        C.begin_step(0)
        C.verify_bronze(False)
        g = G.grid_spec()
        poly, area = G.load_roi_26911()
        assert abs(area - 2.1985) < 0.02
        tr = G.load_transects()
        in_roi = G.roi_mask(g)
        # manifest parity
        man = json.loads((C.REPO_ROOT / C.P_MANIFEST).read_text())
        suf = "_3B_AnalyticMS_SR_8b_clip.tif"
        mids = {Path(e["name"]).name.removesuffix(suf) for e in man["_links"]["results"]
                if e.get("delivery") == "success" and e["name"].endswith(suf)}
        ee.Initialize(project=C.GEE_PROJECT)
        col = ee.ImageCollection(C.GEE_COLLECTION)
        feats = col.getInfo()["features"]
        items = {}
        for f in feats:
            pr = f["properties"]; iid = str(pr.get("item_id") or pr.get("id"))
            sidx = f["id"].split("/")[-1]
            assert sidx.startswith(f"{iid}_3B_AnalyticMS_SR_8b_clip")
            assert pr["instrument"] == "PSB.SD" and pr.get("strip_id") and pr.get("satellite_id")
            items[iid] = dict(sidx=sidx, strip_id=str(pr["strip_id"]), satellite_id=str(pr["satellite_id"]),
                              instrument=pr["instrument"],
                              acquired_utc=pd.to_datetime(pr.get("acquired") or pr["system:time_start"], utc=True))
        assert set(items) == mids and len(items) == 56, (len(items), len(mids))
        C.log(f"[P0] manifest parity 56==56 PSB.SD; strips={len({v['strip_id'] for v in items.values()})}")

        from concurrent.futures import ThreadPoolExecutor

        def grab(kv):
            iid, it = kv
            a, b = C.RAW_DIR / f"{iid}_sr8b.tif", C.RAW_DIR / f"{iid}_udm9b.tif"
            if a.exists() and b.exists():
                return iid
            img = ee.Image(f"{C.GEE_COLLECTION}/{it['sidx']}")
            img16 = img.select(SR_BANDS + Q_BANDS)
            fp = img16.mask().reduce(ee.Reducer.min()).rename("footprint_valid").unmask(0)
            sr = img.select(SR_BANDS).resample("bilinear").unmask(0).toUint16()
            q = img.select(Q_BANDS).unmask(0).addBands(fp).toUint8()
            _dl(sr, g, a); _dl(q, g, b)
            C.log(f"[P0] downloaded {iid}")
            return iid

        with ThreadPoolExecutor(4) as ex:
            list(ex.map(grab, sorted(items.items())))

        rows = []
        for n, (iid, it) in enumerate(sorted(items.items())):
            a, b = C.RAW_DIR / f"{iid}_sr8b.tif", C.RAW_DIR / f"{iid}_udm9b.tif"
            with rasterio.open(a) as s1, rasterio.open(b) as s2:
                assert s1.count == 8 and s1.dtypes[0] == "uint16" and s2.count == 9 and s2.dtypes[0] == "uint8"
                assert (s1.width, s1.height) == (g["W"], g["H"]) and abs(s1.transform.a - 3.0) < 1e-9
                assert abs(s1.transform.c - g["xmin"]) < 1e-6 and abs(s1.transform.f - g["ymax"]) < 1e-6
                fpv = s2.read(9).astype(bool)
            rows.append(dict(item_id=iid, strip_id=it["strip_id"], satellite_id=it["satellite_id"],
                             instrument=it["instrument"], acquired_utc=it["acquired_utc"],
                             sr8b_sha256=C.sha256(a), udm9b_sha256=C.sha256(b), width_px=g["W"], height_px=g["H"],
                             in_fp_roi_frac=float((fpv & in_roi).sum() / in_roi.sum())))
            C.log(f"[P0] {n+1}/56 {iid} fp_roi={rows[-1]['in_fp_roi_frac']:.3f}")

        # S2 reference (static urban anchor)
        ref = C.CACHE / "ref_urban_s2_b4_3m.tif"
        if not ref.exists():
            b4 = ee.Image(C.S2_ID).select("B4").divide(10000).resample("bilinear").clamp(0.0, 1.5).unmask(-9999.0).toFloat()
            cs = ee.Image(C.CS_ID).select("cs_cdf").gte(0.80).unmask(0.0).toFloat()
            _dl(b4.addBands(cs).toFloat(), g, ref)
        with rasterio.open(ref) as s:
            assert s.count == 2 and s.dtypes[0] == "float32"

        tides = noaa_tides()
        assert tides.time_utc.min() <= pd.Timestamp("2023-10-01", tz="UTC") and tides.time_utc.max() >= pd.Timestamp("2024-04-30", tz="UTC")
        rd = C.run_dir("p0")
        try:
            man_df = pd.DataFrame(rows)
            man_df["acquired_utc"] = pd.to_datetime(man_df.acquired_utc, utc=True).astype("datetime64[us, UTC]")
            man_df.to_parquet(rd / "ps_16b_item_manifest.parquet", index=False)
            tides.to_parquet(rd / "noaa_9410230_verified_utc.parquet", index=False)
            # Gate
            assert len(man_df) == 56 and (man_df.instrument == "PSB.SD").all()
            assert tr.origin_y.iloc[0] > tr.origin_y.iloc[52] and len(tr) == 53
            C.publish({rd / "ps_16b_item_manifest.parquet": C.OUT["bronze"] / "ps_16b_item_manifest.parquet",
                       rd / "noaa_9410230_verified_utc.parquet": C.OUT["bronze"] / "noaa_9410230_verified_utc.parquet"}, "p0")
        finally:
            C.safe_rmtree(rd)
        C.log(f"[P0] OK tides={len(tides)} rows {tides.time_utc.min()}..{tides.time_utc.max()}")


if __name__ == "__main__":
    main()
