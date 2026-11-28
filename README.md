# Mapping Coastlines Automatically From Space (`Modelo v3.1`)

General, automated multi-sensor coastal waterline extraction and blind 3D GPS validation workflow in **Google Earth Engine** and **Python**, combining **PlanetScope SuperDove (`3.0 m`)**, **Sentinel-2 (`10.0 m`)**, and **Landsat 8/9 (`15.0 m` & `30.0 m`)** — tested along the **Oceanside Littoral Cell, California (`2023–2024` El Niño)**.

**Live Interactive Geoportal:** https://jnrojasc.github.io/cubesat-armored-shoreline/

## Plain-Language Overview & Key Results
- **General Multi-Sensor Tool on a Dual-Regime Testbed:** Runs on any coastline where satellite imagery and tide gauges exist. Tested across `3.9 km` and `53` north-to-south USGS beach profiles in Oceanside, CA spanning both **wide northern sandy beaches (`T#1–26`, `31–294 m` wide)** and **narrow southern rock-backed beaches (`T#27–53`, `< 25 m` wide)**.
- **Separating Image Extraction (GIST 250) from Sandbar Physics (Capstone):** Instead of shifting waterlines horizontally to high tide with a straight-line beach slope (`tan β` — which adds `+11` to `+28 m` of fake math error over flat low-tide sandbars), we check every raw satellite waterline directly against **6 blind 3D Scripps RTK-GPS beach walks (`13,204` `1-m` profile bins)** at the real water height during each photo (`z_water`), leaving curved sandbar physics for the upcoming Capstone.
- **Direct 3D GPS Waterline Accuracy (`0` Slope Parameters):**
  - **Mid-Tide (`|z_tide − 0.774 m| ≤ 0.50 m`):** PlanetScope `3.0 m` achieves **`3.92 m` RMSE** (~1 car length; `3.40–3.74 m` within `≤ 66 h`).
  - **All Tides (`≤ 72 h` Direct `z_water`):** PlanetScope `3.0 m` achieves **`6.07 m` RMSE** (`4.80 m` wide sand; `6.53 m` narrow rock wall), outperforming Sentinel-2 `10.0 m` (**`10.90 m`**) and Landsat 8/9 `15 m / 30 m` (**`15.10 m / 14.96 m`**). On the April 2 sub-MLLW low-tide pass (`−0.101 m`), direct checking proves **`8.95 m` RMSE** vs. `36.42 m` under the old high-tide slope projection (`+27.5 m` slope artifact).
- **The `122 → 49 → 27` Multi-Sensor Image Funnel (`Oct 2023 – Apr 2024`):**
  - **1. Screened in Cloud (`122` scenes / `112` passes):** `56` PlanetScope (`46` strips) + `40` Sentinel-2 + `26` Landsat 8/9.
  - **2. Cloud-Free (`≥ 80%` clear = `61` passes / `49` unique days, `~7/mo`):** `26` PS strips (`24` days) + `25` S2 days + `10` Landsat days.
  - **3. Mid-Tide Filter (`±0.50 m` of Mean Sea Level = `31` passes / `27` unique days, `~1/week`):** `10` PS + `16` S2 + `5` Landsat — cutting PlanetScope tide noise by **`−45%`** (`14.64 → 8.05 m`) and tracking **`~30 m` of El Niño storm beach loss** weeks before monthly GPS walks.

## Quick Start
```bash
git clone https://github.com/jnrojasc/cubesat-armored-shoreline.git
cd cubesat-armored-shoreline

mamba env create -f config/environment.yml
mamba activate coastsat-planet-gee

# Run all 16 automated invariant & multi-sensor parity tests
pytest -q tests/test_v3_invariants.py tests/test_v3_1_multisensor.py
```

## Repository Structure
- `config_v3.py`, `geom_v3.py`, `v3_1_common.py`, `run_all_v3.py` — Shared configuration, nested `30/15/10/3 m` grid checks, hardened Python + C++ blind RTK guards, and pipeline runner.
- `step_p0.py` .. `step_p3.py` — PlanetScope `16`-band GEE strip mosaicking (`P0–P1`), `0.05 px` (`15 cm`) Sentinel-2 street-lock alignment (`P1`), purged 5-fold OOF MLP classification (`P2`, `96.0%` roof/rock purity), and `NEG_NDWI` 2D waterline extraction (`P3`).
- `step_p3b_public_multisensor.py` — Exact-grid Sentinel-2 (`10 m`) and dual-grid Landsat 8/9 (`15 m` pan & `30 m` native) `SWIR1` extraction.
- `step_p5_multisensor_v3_1.py` — Blind 3D Scripps RTK-GPS profile builder, direct `z_water` validation, `±0.50 m` mid-tide operational filter, and MHW slope-penalty diagnostic (`step_p4.py` / `step_p5.py` retained for `v3.0` slope ablation).
- `geoportal/` — Synchronized 7-slide Leaflet + Chart.js web geoportal (`Story 1–7`, `Validation & Funnel`, `3-Satellite Profile Inspector`, and `Figures & Animation`), deployed automatically via `.github/workflows/deploy-pages.yml`.

## Citation & License
If you use this work, please cite [`CITATION.cff`](CITATION.cff). Licensed under the [MIT License](LICENSE).
