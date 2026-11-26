# V3 PlanetScope Rebuild Report

Surveys: 6; RTK rows: 132; usable strips: 26/46; pairs (W=72 h): 2496.

## Canonical config (NMB_PF07, 25 m, PS-only slope, tide-only), STRIP, all pairs
n=43; RMSE=19.69 m [11.91, 28.85]; MAE=13.88 m; bias=-5.76 m.

## Top 5 configs by RMSE (STRIP, all pairs, FULL_CONFIG)
| config_id                               |   n_pairs |   rmse_m |    mae_m |    bias_m |
|:----------------------------------------|----------:|---------:|---------:|----------:|
| NEG_NDWI_PF07__AD25__PS_ONLY__TIDE_ONLY |        36 |  16.5569 |  9.55942 | -1.5421   |
| NEG_NDWI_PF07__AD25__PS_ONLY__SETUP_035 |        36 |  16.7078 |  9.39458 |  1.9516   |
| NEG_NDWI_PF07__AD25__PS_ONLY__TWL_K020  |        36 |  16.729  |  9.22354 |  0.953855 |
| NEG_NDWI_PF07__AD25__PS_ONLY__TWL_K050  |        36 |  17.7127 | 10.1876  |  4.69779  |
| NMB_PF07__AD25__PS_ONLY__SETUP_035      |        43 |  19.2321 | 12.6705  | -2.43227  |

Positive bias = satellite seaward of RTK. See `ablation_summary_v3.csv` for all 384 cells.