# Oceanside Shoreline Analysis — Modelo v3 Summary (Nature Portfolio Edition)

## 0. Presentation Metadata & Narrative Spine
- **Title:** Automated Winter Shoreline Tracking on Armored Beaches with 3-m CubeSat Imagery
- **Context Profile:** Conference / Research Briefing Talk (Nature Portfolio Edition)
- **Target Audience:** Coastal Geomorphologists, Remote Sensing Scientists, & Coastal Hazard Managers
- **Duration & Pacing:** 15:00 total across 6 slides (~1.5–3.5 min/slide; ~2,000 spoken words at 135 wpm)
- **Target Delivery Format:** Google Slides (16:9 Coastal Editorial Theme + Embedded Nature Figures + Speaker Notes) + Markdown Storyboard
- **Macro ABT (One Sentence):**
  > **[AND]** Coastal hazard management requires meter-scale shoreline tracking through winter storm cycles, **and** public Landsat (`30 m`) and Sentinel-2 (`10 m`) missions delineate waterlines reliably with `SWIR1` bands, **BUT** single `10–30 m` pixels blur narrow (`< 25 m`) armored beaches while `3.0 m` PlanetScope CubeSats lack `SWIR`, exhibit `1–4+ m` pointing jitter, and previously required multi-year `TOA` archives plus manual visual screening; **THEREFORE**, our fully automated single-winter surface-reflectance pipeline (`Modelo v3`) achieves `5.28–6.30 m` blind RMSE near Mean High Water (`<= 66 h`) and establishes a deterministic sub-`MLLW` tide-stage gate for operational monitoring.
- **S.T.A.R. Moment (Duarte):** Slide 5 (`Fig. 5`) — proving that the `66-h` to `72-h` RMSE jump (`6.30 m -> 16.56 m`) is not an algorithm failure, but a single sub-`MLLW` (`-0.101 m`) pass projecting linearly across a flat low-tide terrace (`+79 m` ebb-bar bias at T#9), eliminated deterministically by one tide-stage gate (`|z_tide - Z_MHW| <= 1.25 m`).
- **Coastal Editorial Aesthetic Palette:**
  - Deep Pacific Navy `#0B1F3A` (hero/closing canvas, primary accents)
  - Warm Coastal Paper `#F7F9FB` (content canvas, seamless with Nature figures)
  - Pacific Teal `#0E7490` (primary insight accent: `NEG_NDWI`, near-`MHW` accuracy)
  - Warm Beach Sand `#F5EFE6` / `#D9B99B` (coastal horizon divider & secondary cards)
  - Alert Coral `#C2410C` (tension / "BUT" highlight: sub-`MLLW` terrace outliers, riprap mixing)
  - Driftwood Slate `#64748B` (footers, citations, subtle metadata)

---

## 1. Narrative Arc Overview
| Slide # | Beat (ABT / Sparkline) | Assertion Headline (<= 2 lines) | Visual Evidence Type | Est. Time |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Title & Hook | Automated Winter Shoreline Tracking on Armored Beaches with 3-m CubeSat Imagery | Fig. 1 Oceanside study area preview | 1:30 |
| 2 | AND / BUT (Tension) | Public 10–30 m pixels blur narrow armored beaches, whereas 3-m CubeSats resolve the foreshore. | Fig. 2 Multi-sensor riprap zoom (L9 / S2 / PS) | 2:30 |
| 3 | THEREFORE (Method) | Five automated SR adaptations replace manual curation and multi-year archives in one winter. | Fig. 4 Modelo v3 automated pipeline | 3:00 |
| 4 | Proof (Intrinsic Audit) | Every pipeline stage passes blind intrinsic verification gates before touching RTK-GPS surveys. | Extended Data Fig. 1 OOF MLP & PS-Only slopes | 2:30 |
| 5 | S.T.A.R. Moment | Modelo v3 reaches 5.28–6.30 m blind RMSE near MHW; sub-MLLW terraces drive 72-h outliers. | Fig. 5 66-h vs 72-h terrace anatomy | 3:30 |
| 6 | Resolution (Impact) | Automated 3-m SR tracking unlocks storm-scale monitoring across narrow armored coastlines. | 3-pillar operational synthesis + benchmark strip | 2:00 |

---

## 2. Slide-by-Slide Blueprint & Full 15-Minute Scripts

---
## Automated Winter Shoreline Tracking on Armored Beaches with 3-m CubeSat Imagery

- **Narrative Beat:** Title & Opening Hook (What Is -> Stakes)
- **Visual Evidence Spec:** Dark Pacific Navy (`#0B1F3A`) hero canvas with a thin Warm Beach Sand (`#D9B99B`) and Pacific Teal (`#0E7490`) coastal horizon bar; right-hand framed `Fig. 1` (`fig1_study_area_rtk_coverage_nature.png`) showing the 53 USGS transects and regional NOAA/CDIP network.
- **On-Screen Text (<= 30 words):**
  - Oceanside Littoral Cell, California | 2023–24 El Niño Winter
  - Modelo v3 Standalone PlanetScope Rebuild (Nature Portfolio Edition)
  - 53 USGS Transects · 3.0 m SuperDove SR · Blind Scripps RTK-GPS
- **Citation / Footer:** Oceanside Littoral Cell (2.20 km², EPSG:26911) | Oct 2023 – Apr 2024 UTC

<!-- Speaker Notes:
[Time: 0:00 – 1:30 | ~200 words]

Good morning everyone. Along heavily urbanized coastlines like Southern California, a single winter atmospheric river can strip ten to twenty meters of sand overnight—exposing rail corridors, beachfront roads, and granite revetments to wave impact. Managing that coastal hazard requires frequent, meter-scale shoreline observations.

Today I am presenting Modelo v3, a fully automated, single-winter shoreline tracking pipeline built for 3-meter PlanetScope SuperDove surface-reflectance imagery, evaluated blind along the Oceanside Littoral Cell during the 2023–24 El Niño winter.

Look at the study area on the right. Across just 3.9 kilometers and 53 USGS shore-normal transects, Oceanside captures two starkly contrasting coastal regimes in a single satellite pass: a wide, accretive sandy fillet up to 293 meters wide near Oceanside Harbor in the north, and a narrow, sediment-starved southern reach backed by granite riprap revetments where dry sand pinches down to less than a meter at high tide.

To keep this evaluation strictly honest, we paired seven months of SuperDove passes with six fixed-RTK mobile GPS surveys from Scripps Institution of Oceanography—132 Mean High Water crossings—locked behind automated code guards until final validation.

Transition Bridge -> Slide 2: "So why can't we simply monitor this armored reach with free public satellites like Landsat or Sentinel-2?"
-->

---
## Public 10–30 m pixels blur narrow armored beaches, whereas 3-m CubeSats resolve the foreshore.

- **Narrative Beat:** AND / BUT (Spatial Resolution vs. Radiometric Tension)
- **Visual Evidence Spec:** `Fig. 2` (`fig2_multisensor_riprap_zoom_nature.png`) left 65% canvas comparing native unsmoothed pixels over T#27–T#33: Landsat 9 (`30 m`), Sentinel-2 (`10 m`), and PlanetScope (`3.0 m`). Right 30% holds 3 coastal callout cards (Teal for resolution gain, Coral for CubeSat barriers).
- **On-Screen Text (<= 30 words):**
  - **0.2–25 m** — Southern riprap dry-beach width (1 public pixel mixes rock, sand, surf)
  - **3–8 px** — Foreshore cells resolved by 3.0 m SuperDove
  - **CubeSat Barriers** — No SWIR, 1–4+ m jitter, SR breaks TOA weights
- **Citation / Footer:** Fig. 2 | Native pixel scale at Oceanside Pier South (T#27–T#33, Apr 2024)

<!-- Speaker Notes:
[Time: 1:30 – 4:00 | ~335 words]

This comparison south of Oceanside Pier answers that question immediately. All three panels show unsmoothed, native-resolution pixels over transects 27 through 33 during April 2024, where dry beach width narrows to between 0.2 and 22 meters against granite riprap.

Start on the left in Panel A with Landsat 9 at 30 meters. Public missions like Landsat and Sentinel-2 are the gold standard for global shoreline mapping because they carry short-wave infrared bands around 1610 nanometers, where liquid water absorbs almost all incoming light, and they enjoy native sub-half-pixel orthorectification. AND on wide sandy beaches, they perform wonderfully.

BUT look at what happens on an armored beach. A single 30-meter Landsat pixel—and even a 10-meter Sentinel-2 pixel in Panel B—simultaneously swallows granite armor, narrow dry sand, and breaking swash. Our entire plus-or-minus 50-meter search corridor is only 1.7 Landsat pixels wide.

Now shift your eye to Panel C: PlanetScope SuperDove at 3.0 meters. Suddenly the foreshore spans 3 to 8 independent pixels, cleanly separating the riprap toe from the wet-dry waterline. Even better, that 3-meter density lets us narrow our alongshore sampling window from 25 meters down to 12 meters—shown in green—avoiding spatial corner-smoothing across irregular rock revetments.

However, moving to commercial CubeSats introduces three severe physical hurdles. First, SuperDove lacks a SWIR band; its 865-nanometer near-infrared channel penetrates shallow swash. Second, CubeSat attitude jitter shifts raw scenes by 1 to 4 meters or more, contaminating shoreline trends unless anchored to stationary ground targets. Third, atmospheric correction removes blue Rayleigh scatter—dropping median ocean Blue reflectance from 0.111 in TOA down to 0.023 in surface reflectance—which breaks legacy pre-trained TOA neural classifiers. Previously, reaching 3.5 to 4.7 meter accuracy required multi-year TOA archives and interactive human visual screening.

Transition Bridge -> Slide 3: "To overcome all three barriers in a single winter without a single manual click, we rebuilt the pipeline from the ground up in Modelo v3."
-->

---
## Five automated SR adaptations replace manual curation and multi-year archives in one winter.

- **Narrative Beat:** THEREFORE (End-to-End Automated Pipeline Architecture)
- **Visual Evidence Spec:** `Fig. 4` (`fig4_modelo_v3_workflow.png`) left 65% canvas showing the 4-stage `Modelo v3` architecture with red bold-bordered `[V3]` adaptation nodes. Right 30% holds 3 stacked Navy/Teal step-summary cards.
- **On-Screen Text (<= 30 words):**
  - **P0–P1 Align** — Strip mosaic (56→46) + 0.05 px urban NCC lock to Sentinel-2 B4
  - **P2–P3 Extract** — Purged OOF MLP + NEG_NDWI + deterministic 6-state QC
  - **P4–P5 Blind** — Single-winter PS-Only slopes; AST + audit-hook RTK lock
- **Citation / Footer:** Fig. 4 | Modelo v3 standalone architecture (Steps P0–P5; 0 km² extra API quota)

<!-- Speaker Notes:
[Time: 4:00 – 7:00 | ~400 words]

Here is the complete Modelo v3 architecture, mapped directly onto the four-stage CoastSat structure. Every red-bordered box marked V3 represents a targeted adaptation engineered specifically for automated 3-meter surface-reflectance processing across a single winter.

Starting at the top in Steps P0 and P1: commercial CubeSats split single orbital passes into consecutive two-second frames, which inflates apparent scene counts. We first grouped 56 pre-delivered 16-band SuperDove scenes in Google Earth Engine—using zero extra API quota—into 46 unique orbital strips, retaining 26 clear strips with at least 80 percent cloud-free coverage. Next, because Oceanside's inland urban strip is only 48 to 85 meters deep—too narrow for standard 384-meter AROSICS windows without spilling into breaking surf—we lock each strip to orthorectified Sentinel-2 Band 4 using 3-stage masked normalized cross-correlation down to 0.05 pixels, gated strictly by Pearson correlation and SSIM improvement.

Moving to Stage 2, Step P2: rather than importing broken Australian TOA weights or hand-drawing training polygons, we train a 5-fold chronological out-of-fold multilayer perceptron directly on 16 surface-reflectance and local-texture features. Crucially, we enforce a strict 24-hour temporal embargo between training and evaluation strips and construct mutually exclusive seeds that explicitly separate bright urban roofs and dark granite riprap from sand and foam.

In Stage 3, Step P3: we replace static buffers with a tide-following 2D ribbon centered on expected waterline position, benchmark Green II minus NIR—NEG_NDWI—against canonical NIR minus Blue at Peak Fraction 0.70, and replace interactive human keep-or-discard popups with a deterministic 6-state dispersion quality filter at both plus-or-minus 25 meters and riprap-adapted 12 meters.

Finally, in Stages 4 and 5: because seven winter months cannot support multi-year spectral slope inversion, Step P4 uses a 10-day Gaussian high-pass filter to separate rapid tidal excursions from seasonal storm erosion—inverting beach slopes 100 percent from PlanetScope alone, paired with Stockdon wave runup from offshore buoy CDIP 045. Throughout Steps P0 to P4, static AST checks and Python runtime audit hooks physically block any file read of the Scripps RTK surveys until blind scoring in Step P5.

Transition Bridge -> Slide 4: "Before we ever unlocked those RTK surveys, every intermediate stage had to prove itself on standalone intrinsic verification gates."
-->

---
## Every pipeline stage passes blind intrinsic verification gates before touching RTK-GPS surveys.

- **Narrative Beat:** Proof of Rigor (Intrinsic Pre-Validation Audit)
- **Visual Evidence Spec:** `Extended Data Fig. 1` (`ed_fig1_step_p2_mlp_step_p4_slopes_nature.png`) left 65% canvas showing (a) OOF 4-class segmentation, (b) PS-Only inverted intertidal slopes (`tan β`), and (c) urban roof/riprap holdout zoom. Right 30% holds 3 high-contrast KPI stat cards.
- **On-Screen Text (<= 30 words):**
  - **0.935** — OOF seed Macro-F1 (96.0% urban holdout purity; 3.3% false sand)
  - **69.8%** — Transects inverted (37/53) from 2.13 m winter tide spread
  - **−60% Error** — NEG_NDWI halves near-MHW RMSE (17.14 → 6.30 m)
- **Citation / Footer:** Extended Data Fig. 1 & Table 4 | Zero RTK-GPS access prior to Step P5

<!-- Speaker Notes:
[Time: 7:00 – 9:30 | ~335 words]

This figure summarizes our blind pre-validation audit—everything you see here was verified with zero access to field GPS data.

First, in Step P1 alignment, 26 out of 26 usable strips—100 percent—passed our correlation and structural-similarity gate, correcting a median pointing shift of 1.83 meters and up to 3.79 meters, while lifting median urban Pearson r from 0.928 to 0.941.

Second, look at Panel A and Panel C for Step P2 classification on the April 7 pass. Across all five chronologically purged folds—with a minimum 24.02-hour separation—our surface-reflectance MLP achieved a seed Macro-F1 of 0.935. More importantly, on completely untouched geometric holdouts more than 35 meters inland, urban Other purity reached 96.0 percent with only 3.3 percent false sand, passing our 5 percent gate. In Panel C, you can see bright white rooftops and dark granite riprap cleanly assigned to Other rather than leaking into sand or foam.

Third, look at Panel B for Step P4 slope inversion. Across our 26 clear winter passes, verified NOAA water levels at La Jolla spanned 2.13 meters. Using our 10-day high-pass filter and seven ordered identifiability gates, NEG_NDWI successfully inverted single-winter beach slopes on 37 of 53 transects—69.8 percent—falling back to the 0.042 California prior only where data were sparse. Visually, the ColorBrewer ramp recovers real Oceanside geomorphology without ever seeing a GPS point: gentle slopes of 0.020 to 0.065 along the wide northern sandy fillet, steepening to 0.110 to 0.200 along the southern scarps and riprap.

And when we finally unlocked blind Step P5 scoring, switching from canonical NIR minus Blue to Green II minus NIR cut near-MHW RMSE by more than 60 percent—from 17.14 meters down to 6.30 meters—while raising valid contour yield from 56.7 to 66.7 percent.

Transition Bridge -> Slide 5: "That brings us to our most revealing physical finding: why does accuracy sit at 5 to 6 meters within 66 hours, yet jump to 16.6 meters at 72 hours?"
-->

---
## Modelo v3 reaches 5.28–6.30 m blind RMSE near MHW; sub-MLLW terraces drive 72-h outliers.

- **Narrative Beat:** S.T.A.R. Moment (Sparkline Climax: Accuracy Triumph + Physical Failure Anatomy)
- **Visual Evidence Spec:** `Fig. 5` (`fig5_66h_vs_72h_terrace_anatomy_nature.png`) left 65% canvas showing (a) near-MHW Pass `7227666` (`5.01 m`), (b) sub-MLLW Pass `7217373` (`23.42 m`), (c) alongshore error profile across T#1–T#53, and (d) concave low-tide terrace schematic. Right 30% holds 3 contrasting Teal/Coral cards.
- **On-Screen Text (<= 30 words):**
  - **5.28 m** — <= 66 h riprap RMSE (AD12); 6.30 m AD25 (−0.11 m bias)
  - **16.56 m** — 72 h RMSE driven by 1 sub-MLLW pass (−0.101 m tide)
  - **Tide Gate** — Flag |z_tide − Z_MHW| > 1.25 m deterministically
- **Citation / Footer:** Fig. 5 & Table 2 | Blind Scripps RTK-GPS validation (6 surveys, n = 132 MHW crossings)

<!-- Speaker Notes:
[Time: 9:30 – 13:00 | ~465 words]

This is the centerpiece finding of Modelo v3. When we evaluated blind against Scripps Mean High Water surveys, expanding the time-coincidence window by just six hours—from 66 hours to 72 hours—left median absolute error virtually unchanged around 4.2 to 4.6 meters, yet tripled RMSE from 6.30 meters to 16.56 meters. Rather than hiding that tail error or hand-deleting bad scenes, we disaggregated all three matched orbital passes to diagnose the exact physics.

Start in Panel A: Pass 7227666 on April 7, acquired 48 hours after the April 5 GPS walk. Tide elevation was plus 0.998 meters NAVD88—just 35 centimeters below Mean High Water—requiring less than 9 meters of horizontal slope projection. Even under energetic 2.28-meter swell, incorporating 20 percent Stockdon wave runup lowered RMSE from 6.72 meters down to 5.01 meters. Pooling both near-MHW passes within 66 hours gives 6.30 meters RMSE at standard 25-meter sampling with near-zero bias of minus 0.11 meters—and narrowing to the 12-meter riprap window lowers RMSE further to 5.28 meters, squarely matching recent automated PlanetScope benchmarks of 5 to 7 meters.

Now contrast that with Panel B: Pass 7217373 on April 2, 71.4 hours before the survey. That single pass happened to capture the lowest tide of our entire 46-strip winter record: minus 0.101 meters NAVD88—below Mean Lower Low Water, and 1.45 meters vertically below MHW. Look at the alongshore error profile in Panel C, where the green band marks plus-or-minus 3 PlanetScope pixels. While most transects stay near zero, errors explode to plus 79 meters seaward across the San Luis Rey River ebb bar at transect 9, and minus 21 to 27 meters landward at the steep southern riprap toe.

Panel D explains the geometry in one glance. On a concave beach profile, a sub-MLLW tide exposes a flat low-tide bar and terrace. When any linear tidal correction projects 1.45 meters vertically—roughly 34 meters horizontally—using an upper-foreshore slope, it overshoots MHW seaward across flat terraces and undershoots against steep revetments.

The operational takeaway is clean and objective: flagging sub-MLLW acquisitions where vertical tide offset exceeds 1.25 meters eliminates this geometric failure mode deterministically—zero subjective human culling required.

Transition Bridge -> Slide 6: "Let's step back and synthesize what this means for operational coastal hazard monitoring."
-->

---
## Automated 3-m SR tracking unlocks storm-scale monitoring across narrow armored coastlines.

- **Narrative Beat:** Resolution & What Could Be (Operational Synthesis)
- **Visual Evidence Spec:** Dark Pacific Navy (`#0B1F3A`) closing canvas with 3 structured coastal cards (Teal: Resolution & Accuracy, Sand: Single-Winter Autonomy, Coral: Objective Tide Gate) + bottom benchmark comparison strip (`Modelo v3` automated SR vs. legacy semi-manual TOA).
- **On-Screen Text (<= 30 words):**
  - **Meter-Scale Precision** — 5.28–6.30 m blind RMSE; 3.93 m median error; −0.11 m bias
  - **Zero-GUI Autonomy** — Single winter, 0 manual edits, 0 RTK leakage
  - **Physics-Gated Ops** — Exclude |z_tide − Z_MHW| > 1.25 m before linear projection
- **Citation / Footer:** Reproducible Python 3.11 + DuckDB (Modelo v3) | Thank you — Questions?

<!-- Speaker Notes:
[Time: 13:00 – 15:00 | ~270 words]

To bring everything together: monitoring narrow, armored beaches through a single stormy winter no longer requires choosing between coarse public pixels and labor-intensive manual CubeSat curation.

Modelo v3 demonstrates three operational takeaways.

First, meter-scale precision on complex coastlines is achievable directly from 8-band SuperDove surface reflectance. By anchoring scenes to Sentinel-2 over narrow urban strips, replacing TOA weights with a temporally purged out-of-fold classifier, and adopting Green II minus NIR with a 12-meter riprap sampling window, we reach 5.28 to 6.30 meters blind RMSE, a 3.93-meter median error, and minus 0.11 meters bias near Mean High Water—competitive with semi-manual multi-year TOA benchmarks.

Second, single-winter autonomy is viable without ground-truth leakage. A 10-day Gaussian high-pass filter leverages natural winter tidal range to invert beach slopes on nearly 70 percent of transects using PlanetScope alone, backed by deterministic 6-state dispersion QC and runtime audit guards.

Third, transparency beats silent curation. Disaggregating the 66-hour versus 72-hour divergence uncovered a physical boundary condition rather than a black-box error: linear tidal projection breaks down below Mean Lower Low Water on flat low-tide terraces. Enforcing a simple, objective 1.25-meter tide-stage gate keeps operational error bounded automatically.

All code, invariant tests, and our eight-table DuckDB archive are fully reproducible in Python 3.11, ready to scale across California's armored littoral cells. Thank you for your attention—I welcome your questions.
-->
