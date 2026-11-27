# Automated Winter Shoreline Tracking on Armored Beaches with 3-m CubeSat Imagery

Standalone, fully automated single-winter shoreline extraction and blind validation pipeline using **3.0 m PlanetScope SuperDove Surface Reflectance (`PSB.SD`)** imagery along the **Oceanside Littoral Cell, California (2023–24 El Niño winter)**.

**Live Geoportal:** https://jnrojasc.github.io/cubesat-armored-shoreline/

## Key Results
- **Study Area:** 3.9 km armored & sandy coastline (`53` USGS shore-normal transects, `EPSG:26911`, Oct 2023 – Apr 2024).
- **Blind Ground Truth:** `6` fixed-RTK Scripps CPG mobile GPS surveys (`132` Mean High Water crossings) isolated behind automated runtime guards until final validation.
- **Accuracy:** Achieves **`5.28–6.30 m` blind RMSE** near MHW (`<= 66 h` pairing window) and identifies a deterministic sub-`MLLW` tide-stage gate (`|z_tide - Z_MHW| <= 1.25 m`) that eliminates low-tide ebb-bar terrace outliers (`+79 m` bias at T#9).
- **Five Automated SR Adaptations:** Same-day strip mosaicking, Sentinel-2 urban-anchored co-registration, out-of-fold SR 4-class MLP classification, `NEG_NDWI` sub-pixel marching squares, and single-winter PlanetScope-only tidal-slope estimation.

## Quick Start
```bash
git clone https://github.com/jnrojasc/cubesat-armored-shoreline.git
cd cubesat-armored-shoreline

# Create conda/mamba environment
mamba env create -f config/environment.yml
mamba activate coastsat-planet-gee

# Run invariant unit tests
pytest -q

# Run full pipeline (steps P0 through P5)
python run_all_v3.py 0 5
```

## Repository Structure
- `config_v3.py`, `geom_v3.py`, `run_all_v3.py` — Shared configuration, runtime RTK guards, geometry helpers, and pipeline runner.
- `step_p0.py` .. `step_p5.py` — Modular stages: Bronze manifests & GEE 16-band staging (`P0`), strip mosaicking & co-registration (`P1`), SR MLP classification (`P2`), waterline extraction (`P3`), PS-only tidal slope & MHW projection (`P4`), blind RTK validation & ablation (`P5`).
- `tests/` — Automated invariant and numerical parity tests (`pytest`).
- `data/` — Lightweight manifests, Silver shorelines/models, and Gold validation tables/figures (raw 16-band GeoTIFF chips remain externalized in GEE / local scratch; DuckDB is rebuildable).
- `docs/` — Technical benchmark report (`V3_PLANETSCOPE_REBUILD_REPORT.md`), design spec, and 6-slide presentation storyboard.
- `config/` — Reproducible `environment.yml`.

## Interactive Geoportal (GitHub Pages)
**Live Geoportal:** https://jnrojasc.github.io/cubesat-armored-shoreline/

- `geoportal/` — Dual-mode Leaflet + Chart.js web geoportal synchronized 1-to-1 with the 6-slide presentation (`Story Mode` + `Validation` + `Transect Explorer` + `Media Lab` with 26-pass El Niño timelapse video). Deployed automatically via `.github/workflows/deploy-pages.yml`.

## Citation & License
If you use this work, please cite using [`CITATION.cff`](CITATION.cff). Licensed under the [MIT License](LICENSE).
