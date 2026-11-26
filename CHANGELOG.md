# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-26

### Added
- Standalone single-winter PlanetScope SuperDove (3.0 m SR) shoreline extraction pipeline (`step_p0.py` through `step_p5.py`, `run_all_v3.py`).
- Sentinel-2 urban-anchored sub-pixel co-registration and strict intrinsic quality gates.
- Out-of-fold 4-class Surface Reflectance MLP classifier (`mlp_4class_sr_oof_v3.json`) and PlanetScope-only foreshore slope estimation.
- Blind validation harness against Scripps CPG RTK-GPS surveys (`132` MHW crossings across `6` winter surveys) with deterministic sub-MLLW tide-stage gate (`|z_tide - Z_MHW| <= 1.25 m`).
- Invariant test suite (`tests/test_v3_invariants.py`, 10 tests passing) and technical reports.
