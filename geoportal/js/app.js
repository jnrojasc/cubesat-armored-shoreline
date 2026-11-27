/**
 * Oceanside 3-m CubeSat Shoreline Geoportal
 * Dual-Mode Application: 6-Slide Nature Portfolio Story + Interactive Data Explorer
 */

const SLIDES = [
    {
        id: 1,
        beat: 'Slide 1 of 6 · Hook',
        shortTitle: 'Study Area & Winter Stakes',
        headline: 'Automated Winter Shoreline Tracking on Armored Beaches with 3-m CubeSat Imagery',
        summary: 'Across 3.9 km and 53 USGS transects in Oceanside, CA, a single satellite pass spans both a wide accretive sandy fillet (up to 293 m near Harbor) and narrow granite riprap beaches (< 1 m dry sand at high tide).',
        kpis: [
            { val: '53', lbl: 'USGS Transects (3.9 km)', alert: false },
            { val: '3.0 m', lbl: 'SuperDove SR Pixels', alert: false },
            { val: '132', lbl: 'Blind RTK MHW Crossings', alert: false }
        ],
        figure: 'assets/figures/nature/fig1_study_area.png',
        caption: 'Fig. 1 | Oceanside Littoral Cell (2.20 km², EPSG:26911), 53 USGS transects, and 6 blind Scripps RTK-GPS winter surveys.',
        view: { center: [33.1885, -117.3810], zoom: 14 },
        sensor: 'none',
        mode: 'overview',
        actions: [
            { label: 'Focus Harbor Fillet (T#1–12)', fn: app => app.flyTo([33.2035, -117.3935], 15) },
            { label: 'Focus Riprap South (T#27–53)', fn: app => app.flyTo([33.1805, -117.3745], 15) }
        ]
    },
    {
        id: 2,
        beat: 'Slide 2 of 6 · AND / BUT',
        shortTitle: 'Multi-Sensor Riprap Resolution',
        headline: 'Public 10–30 m pixels blur narrow armored beaches, whereas 3-m CubeSats resolve the foreshore.',
        summary: 'South of Oceanside Pier (T#27–T#33), dry beach narrows to 0.2–22 m against granite riprap. A single 30 m Landsat or 10 m Sentinel-2 pixel mixes rock, sand, and surf, whereas 3 m SuperDove resolves 3–8 foreshore cells and enables a 12 m riprap window.',
        kpis: [
            { val: '0.2–25 m', lbl: 'Armored Dry-Beach Width', alert: true },
            { val: '3–8 px', lbl: 'SuperDove Foreshore Cells', alert: false },
            { val: 'No SWIR', lbl: 'CubeSat Radiometric Hurdle', alert: true }
        ],
        figure: 'assets/figures/nature/fig2_multisensor_riprap.png',
        caption: 'Fig. 2 | Native unsmoothed pixels over T#27–T#33 (Apr 2024): Landsat 9 (30 m), Sentinel-2 (10 m), and PlanetScope (3 m).',
        view: { center: [33.1861, -117.3789], zoom: 17 },
        sensor: 'ps_aligned',
        mode: 'riprap',
        actions: [
            { label: 'Landsat 30 m', fn: app => app.setSensor('landsat_30m') },
            { label: 'Sentinel-2 10 m', fn: app => app.setSensor('s2_ref') },
            { label: 'PlanetScope 3 m', fn: app => app.setSensor('ps_aligned') }
        ]
    },
    {
        id: 3,
        beat: 'Slide 3 of 6 · THEREFORE',
        shortTitle: 'Five Automated SR Adaptations',
        headline: 'Five automated SR adaptations replace manual curation and multi-year archives in one winter.',
        summary: '56 GEE SuperDove frames collapse into 46 strips (26 clear), urban-locked to Sentinel-2 B4 (0.05 px NCC), segmented by a temporally purged OOF SR MLP, extracted via NEG_NDWI, and corrected with single-winter PlanetScope-only slopes.',
        kpis: [
            { val: '26 / 46', lbl: 'Clear Orbital Strips', alert: false },
            { val: '0.05 px', lbl: 'Urban NCC Lock to S2', alert: false },
            { val: '0 clicks', lbl: 'Manual GUI Edits', alert: false }
        ],
        figure: 'assets/figures/nature/fig3_pipeline_workflow.png',
        caption: 'Fig. 3 | Standalone automated pipeline architecture (Steps P0–P5) with runtime AST + audit-hook RTK lock.',
        view: { center: [33.1890, -117.3810], zoom: 14 },
        sensor: 'ps_aligned',
        mode: 'pipeline',
        actions: [
            { label: 'Compare Raw Jitter', fn: app => app.setSensor('ps_raw') },
            { label: 'Compare Aligned 3 m', fn: app => app.setSensor('ps_aligned') }
        ]
    },
    {
        id: 4,
        beat: 'Slide 4 of 6 · Proof',
        shortTitle: 'Blind Intrinsic Verification Gates',
        headline: 'Every pipeline stage passes blind intrinsic verification gates before touching RTK-GPS surveys.',
        summary: 'Without reading a single GPS point: 26/26 strips improved urban correlation (r: 0.928 → 0.941), OOF MLP achieved 0.935 Macro-F1 (96.0% urban purity), and 10-day high-pass filtering inverted slopes on 37/53 transects.',
        kpis: [
            { val: '0.935', lbl: 'OOF Seed Macro-F1', alert: false },
            { val: '69.8%', lbl: 'Slopes Inverted (37/53)', alert: false },
            { val: '−60%', lbl: 'RMSE Drop (NEG_NDWI)', alert: false }
        ],
        figure: 'assets/figures/nature/fig4_mlp_slopes.png',
        caption: 'Extended Data Fig. 1 | OOF 4-class SR segmentation, PS-only intertidal slopes (tan β), and inland urban holdout.',
        view: { center: [33.1885, -117.3810], zoom: 14 },
        sensor: 'none',
        mode: 'slopes',
        actions: [
            { label: 'Open Validation Table', fn: app => app.switchTab('tab-metrics') }
        ]
    },
    {
        id: 5,
        beat: 'Slide 5 of 6 · S.T.A.R. Moment',
        shortTitle: '66-h Accuracy vs. 72-h Terrace',
        headline: '5.28–6.30 m blind RMSE near MHW; a single sub-MLLW terrace pass drives 72-h outliers.',
        summary: 'Near MHW (≤ 66 h), blind RMSE reaches 5.28 m (AD12 riprap) and 6.30 m (AD25, −0.11 m bias). Expanding to 72 h admits Pass 7217373 (−0.101 m sub-MLLW tide), exposing the flat San Luis Rey ebb bar (+75 m seaward at T#9). One tide-stage gate (|z_tide − Z_MHW| ≤ 1.25 m) eliminates it deterministically.',
        kpis: [
            { val: '5.28 m', lbl: '≤ 66 h Riprap RMSE', alert: false },
            { val: '16.56 m', lbl: '72 h Sub-MLLW Outlier', alert: true },
            { val: '≤ 1.25 m', lbl: 'Deterministic Tide Gate', alert: false }
        ],
        figure: 'assets/figures/nature/fig5_terrace_anatomy.png',
        caption: 'Fig. 5 | Pass 7227666 (near-MHW, 5.01 m) vs. Pass 7217373 (sub-MLLW −0.101 m, +75 m ebb-bar error at T#9).',
        view: { center: [33.1965, -117.3860], zoom: 15 },
        sensor: 'none',
        mode: 'terrace',
        actions: [
            { label: 'Disable Tide Gate (Show T#9 Outlier)', fn: app => app.setTideGate(false) },
            { label: 'Enable Tide Gate (5.28–6.30 m)', fn: app => app.setTideGate(true) },
            { label: 'Inspect T#9 Profile', fn: app => app.selectTransectByNum(9, true) }
        ]
    },
    {
        id: 6,
        beat: 'Slide 6 of 6 · Impact',
        shortTitle: 'Operational Synthesis & Timelapse',
        headline: 'Automated 3-m SR tracking unlocks storm-scale monitoring across narrow armored coastlines.',
        summary: 'Combining 3 m SuperDove SR, urban NCC co-registration, purged OOF classification, NEG_NDWI, single-winter PS slopes, and an objective 1.25 m tide-stage gate delivers reproducible, meter-scale coastal monitoring without manual GUI culling.',
        kpis: [
            { val: '3.93 m', lbl: 'Median Absolute Error', alert: false },
            { val: '−0.11 m', lbl: 'Near-MHW Mean Bias', alert: false },
            { val: '100%', lbl: 'Reproducible Python/GPKG', alert: false }
        ],
        figure: 'assets/figures/nature/fig1_study_area.png',
        caption: 'Explore the 26-pass El Niño winter timelapse video and full-resolution figure plates in the Media tab.',
        view: { center: [33.1885, -117.3810], zoom: 14 },
        sensor: 'none',
        mode: 'overview',
        actions: [
            { label: 'Watch Winter Timelapse Video', fn: app => app.switchTab('tab-media') },
            { label: 'Explore Transects', fn: app => app.switchTab('tab-transect') }
        ]
    }
];

class OceansideGeoportal {
    constructor() {
        this.map = null;
        this.layers = {};
        this.satOverlays = {};
        this.data = {};
        this.currentSlide = 1;
        this.tideGateOn = true;
        this.ablationChart = null;
        this.transectChart = null;
        this.selectedTransectId = null;
        this.init();
    }

    async init() {
        this.initMap();
        this.bindUI();
        await this.loadData();
        this.populateValidationTab();
        this.populateTransectDropdown();
        this.populateMediaGallery();
        this.renderChapterList();
        this.activateSlide(1, false);
    }

    initMap() {
        this.map = L.map('map', {
            center: [33.1885, -117.3810],
            zoom: 14,
            zoomControl: true
        });

        const esriAerial = L.tileLayer(
            'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            { attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics', maxZoom: 19 }
        );
        const cartoLight = L.tileLayer(
            'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
            { attribution: '&copy; OpenStreetMap &copy; CARTO', maxZoom: 19 }
        );
        esriAerial.addTo(this.map);

        this.layers.transects = L.layerGroup().addTo(this.map);
        this.layers.shorelines = L.layerGroup().addTo(this.map);
        this.layers.rtk = L.layerGroup().addTo(this.map);
        this.layers.highlight = L.layerGroup().addTo(this.map);

        this.satOverlays = {
            ps_aligned: L.imageOverlay('assets/rasters/ps_3m_rgb_aligned_2024-04-05.png', [[33.165865, -117.402214], [33.210129, -117.359789]], { opacity: 0.96, interactive: false }),
            ps_raw: L.imageOverlay('assets/rasters/ps_3m_rgb_raw_2024-04-05.png', [[33.165865, -117.402214], [33.210129, -117.359789]], { opacity: 0.96, interactive: false }),
            s2_ref: L.imageOverlay('assets/rasters/s2_10m_rgb_2024-04-05.png', [[33.165837, -117.402278], [33.210129, -117.359738]], { opacity: 0.98, interactive: false }),
            landsat_30m: L.imageOverlay('assets/rasters/landsat_30m_rgb_2024-04-05.png', [[33.165746, -117.402278], [33.210130, -117.359647]], { opacity: 0.98, interactive: false })
        };

        L.control.layers(
            { 'Esri World Imagery': esriAerial, 'CARTO Light': cartoLight },
            {
                'USGS Transects (53)': this.layers.transects,
                'PlanetScope 3 m MHW Shorelines': this.layers.shorelines,
                'Blind Scripps RTK-GPS Surveys (6)': this.layers.rtk
            },
            { position: 'topleft' }
        ).addTo(this.map);

        L.control.scale({ metric: true, imperial: true, position: 'bottomleft' }).addTo(this.map);
        window.addEventListener('resize', () => this.map.invalidateSize());
    }

    bindUI() {
        // Sidebar collapse toggle (Desktop & Mobile)
        const toggleBtn = document.getElementById('toggle-sidebar-btn');
        const workspace = document.getElementById('workspace');
        toggleBtn.addEventListener('click', () => {
            const collapsed = workspace.classList.toggle('sidebar-collapsed');
            toggleBtn.textContent = collapsed ? 'Show Panel' : 'Hide Panel';
            toggleBtn.setAttribute('aria-expanded', String(!collapsed));
            setTimeout(() => this.map.invalidateSize(), 220);
        });

        // Legend collapse
        const legBtn = document.getElementById('legend-collapse-btn');
        const legBody = document.getElementById('legend-body');
        legBtn.addEventListener('click', () => {
            const isHidden = legBody.style.display === 'none';
            legBody.style.display = isHidden ? 'block' : 'none';
            legBtn.textContent = isHidden ? '−' : '+';
            legBtn.setAttribute('aria-expanded', String(isHidden));
        });

        // Tabs
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', () => this.switchTab(btn.dataset.tab));
        });

        // Slide pills + Prev/Next
        document.querySelectorAll('.pill-btn[data-slide]').forEach(btn => {
            btn.addEventListener('click', () => this.activateSlide(Number(btn.dataset.slide), true));
        });
        document.getElementById('prev-slide-btn').addEventListener('click', () => {
            const prev = this.currentSlide > 1 ? this.currentSlide - 1 : SLIDES.length;
            this.activateSlide(prev, true);
        });
        document.getElementById('next-slide-btn').addEventListener('click', () => {
            const next = this.currentSlide < SLIDES.length ? this.currentSlide + 1 : 1;
            this.activateSlide(next, true);
        });

        // Keyboard arrow navigation when not typing in select/input
        document.addEventListener('keydown', e => {
            if (['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement?.tagName)) return;
            if (e.key === 'Escape') this.closeLightbox();
            if (e.key === 'ArrowRight') document.getElementById('next-slide-btn').click();
            if (e.key === 'ArrowLeft') document.getElementById('prev-slide-btn').click();
        });

        // Sensor dropdown
        document.getElementById('sensor-select').addEventListener('change', e => {
            this.setSensor(e.target.value);
        });

        // Tide Gate toggle
        document.getElementById('tide-gate-toggle').addEventListener('change', e => {
            this.setTideGate(e.target.checked);
        });

        // Transect dropdown & quick jumps
        document.getElementById('transect-select').addEventListener('change', e => {
            this.selectTransect(e.target.value, false);
        });
        document.querySelectorAll('[data-jump-tr]').forEach(btn => {
            btn.addEventListener('click', () => this.selectTransectByNum(Number(btn.dataset.jumpTr), true));
        });

        // Lightbox
        document.getElementById('story-figure-card').addEventListener('click', () => {
            const s = SLIDES[this.currentSlide - 1];
            this.openLightbox(s.figure, s.caption);
        });
        document.getElementById('lightbox-close').addEventListener('click', () => this.closeLightbox());
        document.getElementById('lightbox-backdrop').addEventListener('click', () => this.closeLightbox());
    }

    async loadData() {
        const fetchJson = async path => {
            const res = await fetch(`${path}?v=1.0.0`, { cache: 'no-store' });
            return res.ok ? res.json() : null;
        };
        const [transects, shorelines, rtk, metrics] = await Promise.all([
            fetchJson('data/v3_transects.geojson'),
            fetchJson('data/v3_shorelines.geojson'),
            fetchJson('data/v3_rtk_surveys.geojson'),
            fetchJson('data/v3_metrics_and_profiles.json')
        ]);
        this.data = { transects, shorelines, rtk, metrics };
    }

    switchTab(tabId) {
        document.querySelectorAll('.tab-btn').forEach(b => {
            const active = b.dataset.tab === tabId;
            b.classList.toggle('active', active);
            b.setAttribute('aria-selected', String(active));
        });
        document.querySelectorAll('.tab-pane').forEach(p => {
            p.classList.toggle('active', p.id === tabId);
        });
    }

    flyTo(center, zoom) {
        this.map.flyTo(center, zoom, { duration: 0.9 });
    }

    setSensor(key) {
        Object.values(this.satOverlays).forEach(ov => {
            if (this.map.hasLayer(ov)) this.map.removeLayer(ov);
        });
        if (key && key !== 'none' && this.satOverlays[key]) {
            this.satOverlays[key].addTo(this.map);
        }
        const sel = document.getElementById('sensor-select');
        if (sel && sel.value !== key) sel.value = key;
    }

    setTideGate(enabled) {
        this.tideGateOn = enabled;
        const cb = document.getElementById('tide-gate-toggle');
        if (cb) cb.checked = enabled;
        const pill = document.getElementById('header-rmse-pill');
        if (pill) {
            pill.textContent = enabled ? '5.28–6.30 m RMSE (Gated)' : '16.56 m RMSE (Ungated 72 h)';
            pill.className = `kpi-pill ${enabled ? 'kpi-teal' : 'kpi-coral'}`;
        }
        this.renderMapLayers(SLIDES[this.currentSlide - 1].mode);
        if (this.selectedTransectId) this.renderTransectChart(this.selectedTransectId);
    }

    activateSlide(slideNum, shouldFly = true) {
        this.currentSlide = slideNum;
        const s = SLIDES[slideNum - 1];

        // Update toolbar pills & chapter list
        document.querySelectorAll('.pill-btn[data-slide]').forEach(b => {
            b.classList.toggle('active', Number(b.dataset.slide) === slideNum);
        });
        document.querySelectorAll('.chapter-item').forEach(b => {
            b.classList.toggle('active', Number(b.dataset.slide) === slideNum);
        });

        // Update Story card
        document.getElementById('story-beat-tag').textContent = s.beat;
        document.getElementById('story-headline').textContent = s.headline;
        document.getElementById('story-summary').textContent = s.summary;
        document.getElementById('story-figure-img').src = s.figure;
        document.getElementById('story-figure-caption').textContent = s.caption;

        const kpiEl = document.getElementById('story-kpis');
        kpiEl.innerHTML = s.kpis.map(k => `
            <div class="story-kpi-box ${k.alert ? 'alert' : ''}">
                <div class="val">${k.val}</div>
                <div class="lbl">${k.lbl}</div>
            </div>
        `).join('');

        const actEl = document.getElementById('story-quick-actions');
        actEl.innerHTML = '';
        s.actions.forEach(a => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'btn-chip';
            btn.textContent = a.label;
            btn.addEventListener('click', () => a.fn(this));
            actEl.appendChild(btn);
        });

        // Slide 5 highlights the ungated vs gated contrast
        if (slideNum === 5) {
            this.setTideGate(false);
        } else if (!this.tideGateOn) {
            this.setTideGate(true);
        }

        this.setSensor(s.sensor);
        this.renderMapLayers(s.mode);
        if (shouldFly) this.flyTo(s.view.center, s.view.zoom);
        this.switchTab('tab-story');
    }

    renderChapterList() {
        const list = document.getElementById('story-chapter-list');
        list.innerHTML = '';
        SLIDES.forEach(s => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = `chapter-item ${s.id === this.currentSlide ? 'active' : ''}`;
            btn.dataset.slide = s.id;
            btn.innerHTML = `<span class="chapter-num">${s.id}</span><span>${s.shortTitle}</span>`;
            btn.addEventListener('click', () => this.activateSlide(s.id, true));
            list.appendChild(btn);
        });
    }

    slopeColor(tanBeta) {
        if (tanBeta >= 0.12) return '#C2410C';
        if (tanBeta >= 0.08) return '#D97706';
        if (tanBeta >= 0.05) return '#0E7490';
        return '#38BDF8';
    }

    renderMapLayers(mode) {
        this.layers.transects.clearLayers();
        this.layers.shorelines.clearLayers();
        this.layers.rtk.clearLayers();

        // 1. Transects (53 USGS)
        if (this.data.transects) {
            L.geoJSON(this.data.transects, {
                style: f => {
                    const p = f.properties;
                    if (mode === 'slopes') {
                        return { color: this.slopeColor(p.tan_beta), weight: 3, opacity: 0.9 };
                    }
                    if (mode === 'riprap' && p.transect_num >= 27 && p.transect_num <= 33) {
                        return { color: '#D9B99B', weight: 2.5, opacity: 0.95 };
                    }
                    if (mode === 'terrace' && (p.transect_num === 9 || p.transect_num === 33)) {
                        return { color: '#C2410C', weight: 3.5, opacity: 1 };
                    }
                    return { color: '#D9B99B', weight: 1.4, opacity: 0.65, dashArray: '3 4' };
                },
                onEachFeature: (f, layer) => {
                    const p = f.properties;
                    const errApr2 = p.err_sub_mllw_apr02_m !== null ? `${p.err_sub_mllw_apr02_m > 0 ? '+' : ''}${p.err_sub_mllw_apr02_m} m` : 'N/A';
                    layer.bindPopup(`
                        <div style="font-family:sans-serif;font-size:12px;line-height:1.45;">
                            <strong>Transect #${p.transect_num}</strong> (${p.transect_id})<br/>
                            <span>Regime:</span> <strong>${p.coastal_regime}</strong><br/>
                            <span>Beach Slope (tan &beta;):</span> <strong>${p.tan_beta}</strong> (${p.slope_method})<br/>
                            <span>Winter Excursion:</span> <strong>${p.winter_excursion_m ?? '--'} m</strong><br/>
                            <span>Apr 2 Sub-MLLW Error:</span> <strong>${errApr2}</strong>
                        </div>
                    `);
                    layer.on('click', () => this.selectTransect(p.transect_id, true));
                }
            }).addTo(this.layers.transects);
        }

        // 2. PlanetScope 3 m MHW Shorelines
        if (this.data.shorelines) {
            const cfgTarget = mode === 'riprap' ? 'AD12_NEG_NDWI' : 'AD25_NEG_NDWI';
            const feats = this.data.shorelines.features.filter(f => {
                if (f.properties.config !== cfgTarget) return false;
                if (this.tideGateOn && !f.properties.passes_tide_gate) return false;
                if (mode === 'terrace') {
                    return ['2024-04-07', '2024-04-02', '2024-02-10'].includes(f.properties.utc_date);
                }
                return true;
            });

            L.geoJSON({ type: 'FeatureCollection', features: feats }, {
                style: f => {
                    const p = f.properties;
                    if (!p.passes_tide_gate) {
                        return { color: '#C2410C', weight: 3.2, opacity: 0.95, dashArray: '6 4' };
                    }
                    const isApr7 = p.utc_date === '2024-04-07';
                    return {
                        color: isApr7 ? '#38BDF8' : '#0E7490',
                        weight: mode === 'terrace' || isApr7 ? 2.8 : 1.5,
                        opacity: mode === 'terrace' || isApr7 ? 0.95 : 0.45
                    };
                },
                onEachFeature: (f, layer) => {
                    const p = f.properties;
                    layer.bindPopup(`
                        <div style="font-family:sans-serif;font-size:12px;line-height:1.45;">
                            <strong>PlanetScope 3 m MHW</strong> (${p.utc_date})<br/>
                            <span>Tide Elevation:</span> <strong>${p.z_tide_navd88_m} m NAVD88</strong><br/>
                            <span>Offset from MHW:</span> <strong>${p.tide_offset_m} m</strong><br/>
                            <span>Tide-Stage Gate:</span> <strong style="color:${p.passes_tide_gate ? '#0E7490' : '#C2410C'}">${p.passes_tide_gate ? 'PASS (≤ 1.25 m)' : 'FLAGGED SUB-MLLW'}</strong><br/>
                            <span>Wave Height (Hs):</span> <strong>${p.hs_m ?? '--'} m</strong>
                        </div>
                    `);
                }
            }).addTo(this.layers.shorelines);
        }

        // 3. Blind Scripps RTK-GPS Surveys
        if (this.data.rtk) {
            const feats = mode === 'terrace'
                ? this.data.rtk.features.filter(f => f.properties.survey_date === '2024-04-05')
                : this.data.rtk.features;
            L.geoJSON({ type: 'FeatureCollection', features: feats }, {
                style: { color: '#FFFFFF', weight: 2.6, opacity: 0.95 },
                onEachFeature: (f, layer) => {
                    const p = f.properties;
                    layer.bindPopup(`<strong>${p.source}</strong><br/>Survey Date: ${p.survey_date}<br/>MHW Crossings: ${p.n_crossings}`);
                }
            }).addTo(this.layers.rtk);
        }

        this.updateLegend(mode);
    }

    updateLegend(mode) {
        const title = document.getElementById('legend-title');
        const desc = document.getElementById('legend-desc');
        const sw = document.getElementById('legend-swatches');

        if (mode === 'slopes') {
            title.textContent = 'Slide 4: Single-Winter PS-Only Slopes (tan β)';
            desc.textContent = 'Inverted directly from 26 PlanetScope passes via 10-day high-pass filtering without GPS calibration.';
            sw.innerHTML = `
                <span class="swatch-item"><i class="swatch-line" style="background:#38BDF8"></i> Gentle (&lt; 0.05)</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#0E7490"></i> Moderate (0.05–0.08)</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#D97706"></i> Steep (0.08–0.12)</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#C2410C"></i> Riprap Scarp (&ge; 0.12)</span>
            `;
        } else if (mode === 'terrace') {
            title.textContent = `Slide 5: Tide-Stage Gate ${this.tideGateOn ? 'ACTIVE (≤ 1.25 m)' : 'OFF (Sub-MLLW Exposed)'}`;
            desc.textContent = this.tideGateOn
                ? 'Sub-MLLW Pass 7217373 excluded deterministically; near-MHW passes align to Scripps RTK within 5.28–6.30 m.'
                : 'Dashed Coral line shows Pass 7217373 (−0.101 m tide) overshooting +75 m seaward at T#9 San Luis Rey ebb bar.';
            sw.innerHTML = `
                <span class="swatch-item"><i class="swatch-line" style="background:#FFFFFF"></i> Scripps RTK (Apr 5)</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#38BDF8"></i> Near-MHW Pass (Apr 7)</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#C2410C"></i> Sub-MLLW Pass (Apr 2)</span>
            `;
        } else {
            const s = SLIDES[this.currentSlide - 1];
            title.textContent = `Slide ${s.id}: ${s.shortTitle}`;
            desc.textContent = 'Click any USGS transect to inspect its full Oct 2023 – Apr 2024 trajectory against blind Scripps RTK-GPS.';
            sw.innerHTML = `
                <span class="swatch-item"><i class="swatch-line" style="background:#0E7490"></i> PlanetScope 3 m (Gated)</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#C2410C"></i> Sub-MLLW Flagged</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#FFFFFF"></i> Blind RTK-GPS</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#D9B99B"></i> USGS Transects (53)</span>
            `;
        }
    }

    populateValidationTab() {
        const m = this.data.metrics;
        if (!m) return;
        const k = m.kpis;
        document.getElementById('kpi-rmse-ad12').textContent = `${k.rmse_66h_ad12_m.toFixed(2)} m`;
        document.getElementById('kpi-rmse-ad25').textContent = `${k.rmse_66h_ad25_m.toFixed(2)} m`;
        document.getElementById('kpi-rmse-72h').textContent = `${k.rmse_72h_ad25_m.toFixed(2)} m`;
        document.getElementById('kpi-bias').textContent = `${k.bias_66h_ad25_m > 0 ? '+' : ''}${k.bias_66h_ad25_m.toFixed(2)} m`;
        document.getElementById('kpi-f1').textContent = k.oof_macro_f1.toFixed(3);
        document.getElementById('kpi-slopes').textContent = `${k.slopes_inverted_n} / ${k.slopes_total_n}`;
        document.getElementById('kpi-shift').textContent = `${k.coreg_median_shift_m.toFixed(2)} m`;

        // Ablation Chart (2-line compact labels prevent clipping in 336px sidebar)
        const shortLabels = [
            ['NmB (NIR−Blue)', 'AD25 · ≤66 h'],
            ['NEG_NDWI', '72 h Ungated'],
            ['NEG_NDWI', 'AD25 · Gated'],
            ['NEG_NDWI', 'AD12 Riprap']
        ];
        const ctx = document.getElementById('ablation-chart');
        if (this.ablationChart) this.ablationChart.destroy();
        this.ablationChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: m.ablation_comparison.map((d, i) => shortLabels[i] || d.label),
                datasets: [{
                    label: 'Blind MHW RMSE (m)',
                    data: m.ablation_comparison.map(d => d.rmse_m),
                    backgroundColor: m.ablation_comparison.map(d => d.color),
                    borderRadius: 4
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { beginAtZero: true, title: { display: true, text: 'Blind RMSE vs. Scripps RTK-GPS (m)', font: { size: 10 } } },
                    y: { ticks: { font: { size: 10 } } }
                }
            }
        });

        // 26-Strip QA Table
        const tbody = document.getElementById('strip-qa-tbody');
        tbody.innerHTML = m.strips.map(st => `
            <tr>
                <td>${st.utc_date}</td>
                <td>${st.shift_m.toFixed(2)}</td>
                <td>${st.r_before.toFixed(3)} &rarr; ${st.r_after.toFixed(3)}</td>
                <td>${st.z_tide_navd88_m >= 0 ? '+' : ''}${st.z_tide_navd88_m.toFixed(2)}</td>
                <td class="${st.passes_tide_gate ? 'gate-pass' : 'gate-flag'}">${st.passes_tide_gate ? 'PASS' : 'SUB-MLLW'}</td>
            </tr>
        `).join('');
    }

    populateTransectDropdown() {
        const sel = document.getElementById('transect-select');
        if (!this.data.transects) return;
        sel.innerHTML = this.data.transects.features.map(f => {
            const p = f.properties;
            return `<option value="${p.transect_id}">T#${String(p.transect_num).padStart(2, '0')} — ${p.transect_id} (${p.coastal_regime})</option>`;
        }).join('');
        // Pre-select T#9
        this.selectTransectByNum(9, false);
    }

    selectTransectByNum(num, openTab = true) {
        if (!this.data.transects) return;
        const feat = this.data.transects.features.find(f => f.properties.transect_num === num);
        if (feat) this.selectTransect(feat.properties.transect_id, openTab);
    }

    selectTransect(tid, openTab = false) {
        this.selectedTransectId = tid;
        const sel = document.getElementById('transect-select');
        if (sel) sel.value = tid;

        const feat = this.data.transects?.features.find(f => f.properties.transect_id === tid);
        if (feat) {
            const p = feat.properties;
            document.getElementById('tr-regime-badge').textContent = p.coastal_regime;
            document.getElementById('tr-slope-badge').textContent = `tan β: ${p.tan_beta} (${p.slope_method})`;
            document.getElementById('tr-excursion-badge').textContent = `Excursion: ${p.winter_excursion_m ?? '--'} m`;

            this.layers.highlight.clearLayers();
            L.geoJSON(feat, { style: { color: '#38BDF8', weight: 4.5, opacity: 1 } }).addTo(this.layers.highlight);
            if (openTab) {
                const c = feat.geometry.coordinates;
                this.flyTo([(c[0][1] + c[c.length - 1][1]) / 2, (c[0][0] + c[c.length - 1][0]) / 2], 16);
                this.switchTab('tab-transect');
            }
        }
        this.renderTransectChart(tid);
    }

    renderTransectChart(tid) {
        const prof = this.data.metrics?.transect_profiles?.[tid];
        if (!prof) return;
        document.getElementById('transect-chart-title').textContent = `T#${prof.transect_num} (${tid}) — MHW Trajectory`;

        const obs = this.tideGateOn ? prof.ps_obs.filter(o => o.gated) : prof.ps_obs;
        const allDates = Array.from(new Set([...obs.map(o => o.date), ...prof.rtk_obs.map(r => r.date)])).sort();
        const psAd25Map = Object.fromEntries(obs.map(o => [o.date, o.x_ad25]));
        const psAd12Map = Object.fromEntries(obs.map(o => [o.date, o.x_ad12]));
        const rtkMap = Object.fromEntries(prof.rtk_obs.map(r => [r.date, r.x_rtk]));
        const gateMap = Object.fromEntries(obs.map(o => [o.date, o.gated]));

        const ctx = document.getElementById('transect-chart');
        if (this.transectChart) this.transectChart.destroy();
        this.transectChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: allDates,
                datasets: [
                    {
                        label: 'PS 3 m AD25 (NEG_NDWI)',
                        data: allDates.map(d => psAd25Map[d] ?? null),
                        borderColor: '#0E7490',
                        backgroundColor: allDates.map(d => gateMap[d] === false ? '#C2410C' : '#0E7490'),
                        pointRadius: allDates.map(d => gateMap[d] === false ? 6 : 3.5),
                        spanGaps: true,
                        tension: 0.15
                    },
                    {
                        label: 'PS 3 m AD12 (Riprap)',
                        data: allDates.map(d => psAd12Map[d] ?? null),
                        borderColor: '#0B1F3A',
                        borderDash: [4, 3],
                        pointRadius: 2.5,
                        spanGaps: true,
                        tension: 0.15
                    },
                    {
                        label: 'Blind Scripps RTK-GPS',
                        data: allDates.map(d => rtkMap[d] ?? null),
                        borderColor: '#C2410C',
                        backgroundColor: '#FFFFFF',
                        borderWidth: 2.5,
                        pointStyle: 'rectRot',
                        pointRadius: 6,
                        showLine: false
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'top', labels: { boxWidth: 10, font: { size: 10 } } } },
                scales: {
                    y: { title: { display: true, text: 'Cross-Shore MHW (m)', font: { size: 10 } } },
                    x: { ticks: { maxTicksLimit: 8, font: { size: 9 } } }
                }
            }
        });
    }

    populateMediaGallery() {
        const gal = document.getElementById('figure-gallery');
        gal.innerHTML = '';
        SLIDES.slice(0, 5).forEach(s => {
            const card = document.createElement('div');
            card.className = 'gallery-item';
            card.innerHTML = `
                <img src="${s.figure}" alt="${s.shortTitle}" loading="lazy" />
                <div class="gallery-item-meta">Slide ${s.id} &middot; ${s.shortTitle}</div>
            `;
            card.addEventListener('click', () => this.openLightbox(s.figure, s.caption));
            gal.appendChild(card);
        });
    }

    openLightbox(src, caption) {
        const lb = document.getElementById('lightbox');
        document.getElementById('lightbox-img').src = src;
        document.getElementById('lightbox-caption').textContent = caption;
        lb.hidden = false;
    }

    closeLightbox() {
        document.getElementById('lightbox').hidden = true;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.geoportal = new OceansideGeoportal();
});
