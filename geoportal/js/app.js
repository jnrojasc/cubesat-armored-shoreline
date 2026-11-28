/**
 * Multi-Sensor Coastal Waterline Geoportal (Modelo v3.1)
 * Synchronized 7-Slide Story + Multi-Sensor Map + 3D GPS Validation + Transect Explorer
 */

const SLIDES = [
    {
        id: 1,
        beat: 'Slide 1 of 7 · Hook',
        shortTitle: 'Mapping Coastlines From Space',
        headline: 'Mapping Coastlines Automatically From Space — Without Slope Guesswork',
        summary: 'Coastal towns need weekly shoreline maps, yet survey crews can only walk the beach once a month. Our general Google Earth Engine + Python workflow combines PlanetScope (3 m), Sentinel-2 (10 m), and Landsat (15–30 m), tested blind along 3.9 km of Oceanside, CA where wide northern sand meets narrow southern rock walls.',
        kpis: [
            { val: '3 Fleets', lbl: '3 m · 10 m · 15–30 m', alert: false },
            { val: '53', lbl: 'Beach Profiles (3.9 km)', alert: false },
            { val: '6 Walks', lbl: 'Blind 3D Scripps GPS', alert: false }
        ],
        figure: 'assets/figures/nature/fig1_study_area.png',
        caption: 'Fig. 1 | Oceanside testbed (2.20 km², 53 USGS profiles): wide sandy beach in the north (T#1–26) and narrow rock-backed sand in the south (T#27–53).',
        view: { center: [33.1885, -117.3810], zoom: 14 },
        sensor: 'none',
        mode: 'overview',
        actions: [
            { label: 'Zoom Wide North Sand (T#1–26)', fn: app => app.flyTo([33.2005, -117.3905], 15) },
            { label: 'Zoom Narrow South Rock Wall (T#27–53)', fn: app => app.flyTo([33.1805, -117.3745], 15) }
        ]
    },
    {
        id: 2,
        beat: 'Slide 2 of 7 · AND / BUT',
        shortTitle: 'Car-Lane vs. Basketball-Court Pixels',
        headline: 'Free 10–30 m satellites blur narrow rock-backed beaches; 3-m CubeSats see the sand.',
        summary: 'South of Oceanside Pier (T#27–33), dry sand is narrower than a tennis court against dark boulders. One 30 m Landsat pixel (a basketball court) or 10 m Sentinel-2 pixel blurs rock, sand, and surf together. PlanetScope fits 3 to 8 car-lane-sized (3 m) pixels across the sand—once we fix camera wobble and missing infrared bands.',
        kpis: [
            { val: '3.0 m', lbl: 'PlanetScope (Car Lane)', alert: false },
            { val: '10 m', lbl: 'Sentinel-2 (Every 5 Days)', alert: false },
            { val: '15–30 m', lbl: 'Landsat (Basketball Court)', alert: true }
        ],
        figure: 'assets/figures/nature/fig2_multisensor_riprap.png',
        caption: 'Fig. 2 | Same narrow rock-backed beach (T#27–33, Apr 2024) seen at 30 m Landsat, 10 m Sentinel-2, and 3 m PlanetScope pixel sizes.',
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
        beat: 'Slide 3 of 7 · THEREFORE',
        shortTitle: '5-Step Slope-Free Workflow',
        headline: 'Our workflow traces the water’s edge directly and skips beach-slope guesswork.',
        summary: 'Old methods shifted every waterline up to high tide using a straight-line beach slope—mixing image work with underwater sandbar physics. In GIST 250, we clip tiny 2.2 km² strips in the cloud, lock CubeSats onto city streets, separate roofs/rocks from sand, filter near mid-tide, and check lines at the real water height—leaving sandbar math for Capstone.',
        kpis: [
            { val: '0 GB', lbl: 'Full-Scene Downloads', alert: false },
            { val: '15 cm', lbl: 'Street Lock (0.05 px)', alert: false },
            { val: '0 Slopes', lbl: 'Needed in GIST 250', alert: false }
        ],
        figure: 'assets/figures/nature/fig4_multisensor_v3_1_architecture_nature.png',
        caption: 'Fig. 3 | Five-step cloud + Python waterline workflow (GIST 250 scope) and clean handoff to Capstone sandbar physics.',
        view: { center: [33.1890, -117.3810], zoom: 15 },
        sensor: 'ps_aligned',
        mode: 'pipeline',
        actions: [
            { label: 'Show Raw Camera Wobble', fn: app => app.setSensor('ps_raw') },
            { label: 'Show Street-Locked 3 m', fn: app => app.setSensor('ps_aligned') }
        ]
    },
    {
        id: 4,
        beat: 'Slide 4 of 7 · Quality Funnel',
        shortTitle: '122 Scenes to 27 Mid-Tide Days',
        headline: 'Two automatic filters narrow 122 satellite scenes to 27 clean mid-tide days.',
        summary: 'Across 7 months (Oct 2023 – Apr 2024), our pipeline screened 122 cloud scenes (56 PlanetScope, 40 Sentinel-2, 26 Landsat). Removing cloudy passes left 49 clear days (~7/month). Keeping passes within ±0.50 m of Mean Sea Level gave 27 clean mid-tide days (~1/week: 10 PS + 16 S2 + 5 LS)—all while GPS files stayed locked in code.',
        kpis: [
            { val: '122 → 49', lbl: 'Cloud to Clear Days', alert: false },
            { val: '27 Days', lbl: 'Mid-Tide (~1 / Week)', alert: false },
            { val: '96.0%', lbl: 'City Roof & Rock Purity', alert: false }
        ],
        figure: 'assets/figures/nature/fig4b_multisensor_image_funnel_nature.png',
        caption: 'Fig. 4 | Multi-sensor image funnel (122 cloud scenes → 49 clear days → 27 mid-tide days) and blind quality checks.',
        view: { center: [33.1885, -117.3810], zoom: 14 },
        sensor: 'none',
        mode: 'funnel',
        actions: [
            { label: 'Open Full Funnel Table', fn: app => app.switchTab('tab-metrics') }
        ]
    },
    {
        id: 5,
        beat: 'Slide 5 of 7 · S.T.A.R. Proof',
        shortTitle: 'Real Water-Height Check (3.9 m)',
        headline: 'Checking at the photo’s real water height proves 4-to-6-meter accuracy on 3-m imagery.',
        summary: 'On April 2 (very low tide, −0.10 m), the old straight-line high-tide slope formula overshot a flat underwater sandbar and missed by 36.4 m (+27.5 m of fake math error!). Checked at the real height of the water that morning on 3D Scripps GPS, our 3 m waterline was within 8.95 m—and reaches 3.92 m near mid-tide (~1 car length; 6.07 m overall).',
        kpis: [
            { val: '3.92 m', lbl: 'PlanetScope Mid-Tide', alert: false },
            { val: '6.07 m', lbl: 'PS All-Tide (vs 10.9 m S2)', alert: false },
            { val: '+27.5 m', lbl: 'Old Low-Tide Math Error', alert: true }
        ],
        figure: 'assets/figures/nature/fig5_multisensor_direct_vs_mhw_and_msl_nature.png',
        caption: 'Fig. 5 | April 2 low-tide sandbar check (8.95 m direct vs. 36.42 m old slope projection) and multi-sensor accuracy across all 3 fleets.',
        view: { center: [33.1965, -117.3860], zoom: 15 },
        sensor: 'none',
        mode: 'terrace',
        actions: [
            { label: 'Inspect T#9 Sandbar Profile', fn: app => app.selectTransectByNum(9, true) },
            { label: 'Compare All-Tide vs Mid-Tide', fn: app => app.setTideGate(!app.tideGateOn) }
        ]
    },
    {
        id: 6,
        beat: 'Slide 6 of 7 · El Niño Timeline',
        shortTitle: '3 Satellites Track El Niño (~1/Wk)',
        headline: 'Combining all three satellites tracks El Niño beach loss almost weekly — with zero slope math.',
        summary: 'Keeping only mid-tide passes (±0.50 m of Mean Sea Level) cuts tide noise by 45% and blends 10 PlanetScope, 16 Sentinel-2, and 5 Landsat dates into 27 shorelines (~1/week). On North Oceanside (T#15), PlanetScope (Jan 1) and Sentinel-2 (Jan 8) caught 30 m of storm sand loss weeks before the Jan 25 GPS walk, and matched Mar 8 GPS within 0.1 m!',
        kpis: [
            { val: '−30 m', lbl: 'Storm Beach Loss Caught', alert: true },
            { val: '−45%', lbl: 'Tide Noise Removed', alert: false },
            { val: '0.1 m', lbl: 'Mar 8 Sat vs GPS Match', alert: false }
        ],
        figure: 'assets/figures/nature/fig6_multisensor_complementarity_elnino_timeline.png',
        caption: 'Fig. 6 | North Oceanside (T#15): 3-satellite mid-tide beach width vs. monthly 3D GPS walks, 3.2 m El Niño waves, and 27-date pass schedule.',
        view: { center: [33.1945, -117.3845], zoom: 15 },
        sensor: 'none',
        mode: 'elnino',
        actions: [
            { label: 'Open T#15 Interactive Chart', fn: app => app.selectTransectByNum(15, true) },
            { label: 'Expand Full Timeline Figure', fn: app => app.openLightbox(SLIDES[5].figure, SLIDES[5].caption) }
        ]
    },
    {
        id: 7,
        beat: 'Slide 7 of 7 · Synthesis & Next Step',
        shortTitle: 'Course Takeaways & Capstone Bridge',
        headline: 'Course workflows turned cloud satellite archives and Python scripts into a tested coastal tool.',
        summary: 'Cloud clipping in Google Earth Engine, design-first specs, and 16 automated pytest checks keep our DuckDB database, charts, slides, and web map 100% in sync. GIST 250 solved putting the waterline in the right place; next, our Capstone tackles curved sandbar physics to turn skipped extreme-tide passes into sand-volume budgets.',
        kpis: [
            { val: '16 / 16', lbl: 'Automated Code Checks', alert: false },
            { val: '0 Clicks', lbl: 'Manual Scene Culling', alert: false },
            { val: 'Capstone', lbl: 'Next: Sandbar Physics', alert: false }
        ],
        figure: 'assets/figures/nature/fig4_multisensor_v3_1_architecture_nature.png',
        caption: 'Synthesis | Proven GIST 250 multi-sensor waterline engine ready for Capstone curved-profile assimilation ("el mundo de la arena").',
        view: { center: [33.1885, -117.3810], zoom: 14 },
        sensor: 'none',
        mode: 'overview',
        actions: [
            { label: 'Explore 53 Beach Profiles', fn: app => app.switchTab('tab-transect') },
            { label: 'Open Figure Gallery & Video', fn: app => app.switchTab('tab-media') }
        ]
    }
];

const GALLERY_FIGURES = [
    { title: 'Slide 1 · Study Area & 3D GPS Walks', src: 'assets/figures/nature/fig1_study_area.png', caption: SLIDES[0].caption },
    { title: 'Slide 2 · 30 m vs 10 m vs 3 m Pixels', src: 'assets/figures/nature/fig2_multisensor_riprap.png', caption: SLIDES[1].caption },
    { title: 'Slide 3 · 5-Step Slope-Free Workflow', src: 'assets/figures/nature/fig4_multisensor_v3_1_architecture_nature.png', caption: SLIDES[2].caption },
    { title: 'Slide 4 · 122 → 49 → 27 Image Funnel', src: 'assets/figures/nature/fig4b_multisensor_image_funnel_nature.png', caption: SLIDES[3].caption },
    { title: 'Slide 5 · Real Water-Height Check', src: 'assets/figures/nature/fig5_multisensor_direct_vs_mhw_and_msl_nature.png', caption: SLIDES[4].caption },
    { title: 'Slide 6 · 3-Satellite El Niño Timeline', src: 'assets/figures/nature/fig6_multisensor_complementarity_elnino_timeline.png', caption: SLIDES[5].caption }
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
        this.layers.ls = L.layerGroup().addTo(this.map);
        this.layers.s2 = L.layerGroup().addTo(this.map);
        this.layers.ps = L.layerGroup().addTo(this.map);
        this.layers.outlier = L.layerGroup().addTo(this.map);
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
                'Beach Profiles (53 USGS)': this.layers.transects,
                'PlanetScope 3 m Waterlines': this.layers.ps,
                'Sentinel-2 10 m Waterlines': this.layers.s2,
                'Landsat 8/9 15 m Waterlines': this.layers.ls,
                'Blind 3D Scripps GPS Walks (6)': this.layers.rtk
            },
            { position: 'topleft' }
        ).addTo(this.map);

        L.control.scale({ metric: true, imperial: true, position: 'bottomleft' }).addTo(this.map);
        window.addEventListener('resize', () => this.map.invalidateSize());
    }

    bindUI() {
        const toggleBtn = document.getElementById('toggle-sidebar-btn');
        const workspace = document.getElementById('workspace');
        toggleBtn.addEventListener('click', () => {
            const collapsed = workspace.classList.toggle('sidebar-collapsed');
            toggleBtn.textContent = collapsed ? 'Show Panel' : 'Hide Panel';
            toggleBtn.setAttribute('aria-expanded', String(!collapsed));
            setTimeout(() => this.map.invalidateSize(), 220);
        });

        const legBtn = document.getElementById('legend-collapse-btn');
        const legBody = document.getElementById('legend-body');
        legBtn.addEventListener('click', () => {
            const isHidden = legBody.style.display === 'none';
            legBody.style.display = isHidden ? 'block' : 'none';
            legBtn.textContent = isHidden ? '−' : '+';
            legBtn.setAttribute('aria-expanded', String(isHidden));
        });

        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', () => this.switchTab(btn.dataset.tab));
        });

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

        document.addEventListener('keydown', e => {
            if (['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement?.tagName)) return;
            if (e.key === 'Escape') this.closeLightbox();
            if (e.key === 'ArrowRight') document.getElementById('next-slide-btn').click();
            if (e.key === 'ArrowLeft') document.getElementById('prev-slide-btn').click();
        });

        document.getElementById('sensor-select').addEventListener('change', e => {
            this.setSensor(e.target.value);
        });

        document.getElementById('tide-gate-toggle').addEventListener('change', e => {
            this.setTideGate(e.target.checked);
        });

        document.getElementById('transect-select').addEventListener('change', e => {
            this.selectTransect(e.target.value, false);
        });
        document.querySelectorAll('[data-jump-tr]').forEach(btn => {
            btn.addEventListener('click', () => this.selectTransectByNum(Number(btn.dataset.jumpTr), true));
        });

        document.getElementById('story-figure-card').addEventListener('click', () => {
            const s = SLIDES[this.currentSlide - 1];
            this.openLightbox(s.figure, s.caption);
        });
        document.getElementById('lightbox-close').addEventListener('click', () => this.closeLightbox());
        document.getElementById('lightbox-backdrop').addEventListener('click', () => this.closeLightbox());
    }

    async loadData() {
        const fetchJson = async path => {
            const res = await fetch(`${path}?v=3.1.0`, { cache: 'no-store' });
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
            pill.textContent = enabled ? '3.92 m Mid-Tide RMSE (~1 car)' : '6.07 m All-Tide Direct RMSE (49 days)';
            pill.className = `kpi-pill ${enabled ? 'kpi-teal' : 'kpi-coral'}`;
        }
        this.renderMapLayers(SLIDES[this.currentSlide - 1].mode);
        if (this.selectedTransectId) this.renderTransectChart(this.selectedTransectId);
    }

    activateSlide(slideNum, shouldFly = true) {
        this.currentSlide = slideNum;
        const s = SLIDES[slideNum - 1];

        document.querySelectorAll('.pill-btn[data-slide]').forEach(b => {
            b.classList.toggle('active', Number(b.dataset.slide) === slideNum);
        });
        document.querySelectorAll('.chapter-item').forEach(b => {
            b.classList.toggle('active', Number(b.dataset.slide) === slideNum);
        });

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

    addCasedGeoJSON(fc, topStyleFn, popupFn, targetGroup) {
        if (!fc || !fc.features.length) return;
        L.geoJSON(fc, {
            style: f => {
                const s = typeof topStyleFn === 'function' ? topStyleFn(f) : topStyleFn;
                return { color: '#0B1F3A', weight: (s.weight || 2) + 2.0, opacity: Math.min(0.85, (s.opacity || 0.7) + 0.15) };
            },
            interactive: false
        }).addTo(targetGroup);

        L.geoJSON(fc, {
            style: topStyleFn,
            onEachFeature: popupFn
        }).addTo(targetGroup);
    }

    renderMapLayers(mode) {
        this.layers.transects.clearLayers();
        this.layers.ps.clearLayers();
        this.layers.s2.clearLayers();
        this.layers.ls.clearLayers();
        this.layers.outlier.clearLayers();
        this.layers.rtk.clearLayers();

        // 1. 53 USGS Beach Profiles
        if (this.data.transects) {
            L.geoJSON(this.data.transects, {
                style: f => {
                    const p = f.properties;
                    if (mode === 'riprap' && p.transect_num >= 27 && p.transect_num <= 33) {
                        return { color: '#FDE68A', weight: 2.6, opacity: 0.95 };
                    }
                    if (mode === 'terrace' && p.transect_num === 9) {
                        return { color: '#D55E00', weight: 3.6, opacity: 1 };
                    }
                    if (mode === 'elnino' && p.transect_num === 15) {
                        return { color: '#38BDF8', weight: 3.8, opacity: 1 };
                    }
                    return {
                        color: p.reach_zone === 'NORTH_SANDY' ? '#D9B99B' : '#F59E0B',
                        weight: 1.5,
                        opacity: 0.65,
                        dashArray: '3 4'
                    };
                },
                onEachFeature: (f, layer) => {
                    const p = f.properties;
                    const errDir = p.err_direct_apr02_m !== null ? `${p.err_direct_apr02_m > 0 ? '+' : ''}${p.err_direct_apr02_m} m` : 'N/A';
                    const errMhw = p.err_mhw_apr02_m !== null ? `${p.err_mhw_apr02_m > 0 ? '+' : ''}${p.err_mhw_apr02_m} m` : 'N/A';
                    layer.bindPopup(`
                        <div style="font-family:sans-serif;font-size:12px;line-height:1.45;">
                            <strong>Profile T#${p.transect_num}</strong> (${p.transect_id})<br/>
                            <span>Beach Type:</span> <strong>${p.coastal_regime}</strong><br/>
                            <span>Mid-Tide Observations:</span> <strong>${p.n_msl_obs} dates</strong><br/>
                            <span>El Ni&ntilde;o Mid-Tide Range:</span> <strong>${p.elnino_excursion_m ?? '--'} m</strong><br/>
                            <span>Apr 2 Direct Water-Height Error:</span> <strong>${errDir}</strong> (Old Slope: ${errMhw})
                        </div>
                    `);
                    layer.on('click', () => this.selectTransect(p.transect_id, true));
                }
            }).addTo(this.layers.transects);
        }

        // 2. Multi-Sensor Waterlines (Okabe-Ito CUD-Safe Palette)
        if (this.data.shorelines) {
            const psCfg = mode === 'riprap' ? 'PS_3M_AD12' : 'PS_3M_AD25';
            const filterFeats = cfg => this.data.shorelines.features.filter(f => {
                if (f.properties.config !== cfg) return false;
                if (mode === 'terrace') {
                    return f.properties.utc_date === '2024-04-02';
                }
                if (this.tideGateOn && !f.properties.passes_msl_filter) return false;
                return true;
            });

            const bindSlPopup = (f, layer) => {
                const p = f.properties;
                layer.bindPopup(`
                    <div style="font-family:sans-serif;font-size:12px;line-height:1.45;">
                        <strong>${p.sensor}</strong> (${p.utc_date})<br/>
                        <span>Water Height (Tide):</span> <strong>${p.z_tide_navd88_m} m NAVD88</strong><br/>
                        <span>Distance from Mid-Tide (MSL):</span> <strong>${p.msl_offset_m} m</strong><br/>
                        <span>Mid-Tide Filter (&plusmn;0.50 m):</span> <strong style="color:${p.passes_msl_filter ? '#0072B2' : '#D55E00'}">${p.passes_msl_filter ? 'KEPT (Mid-Tide)' : 'EXTREME TIDE (Skipped in Routine)'}</strong>
                    </div>
                `);
            };

            const lsFeats = filterFeats('LS_15M');
            const s2Feats = filterFeats('S2_10M');
            const psFeats = filterFeats(psCfg);

            if (mode === 'terrace') {
                // Slide 5: Contrast Direct Raw Waterline (8.95 m) vs Old MHW Slope Outlier (36.42 m)
                const outFeats = this.data.shorelines.features.filter(f => f.properties.config === 'PS_3M_APR02_MHW_OUTLIER');
                L.geoJSON({ type: 'FeatureCollection', features: outFeats }, {
                    style: { color: '#D55E00', weight: 3.2, opacity: 0.95, dashArray: '6 4' },
                    onEachFeature: bindSlPopup
                }).addTo(this.layers.outlier);
                this.addCasedGeoJSON(
                    { type: 'FeatureCollection', features: psFeats },
                    { color: '#38BDF8', weight: 3.0, opacity: 0.98 },
                    bindSlPopup,
                    this.layers.ps
                );
            } else {
                L.geoJSON({ type: 'FeatureCollection', features: lsFeats }, {
                    style: { color: '#E69F00', weight: mode === 'elnino' ? 2.1 : 1.5, opacity: mode === 'elnino' ? 0.75 : 0.45 },
                    onEachFeature: bindSlPopup
                }).addTo(this.layers.ls);

                L.geoJSON({ type: 'FeatureCollection', features: s2Feats }, {
                    style: { color: '#009E73', weight: mode === 'elnino' ? 2.1 : 1.5, opacity: mode === 'elnino' ? 0.75 : 0.45 },
                    onEachFeature: bindSlPopup
                }).addTo(this.layers.s2);

                L.geoJSON({ type: 'FeatureCollection', features: psFeats }, {
                    style: { color: '#0072B2', weight: mode === 'riprap' || mode === 'elnino' ? 2.4 : 1.7, opacity: mode === 'riprap' || mode === 'elnino' ? 0.85 : 0.55 },
                    onEachFeature: bindSlPopup
                }).addTo(this.layers.ps);
            }
        }

        // 3. Blind 3D Scripps RTK-GPS Walks (Cased White for Maximum Contrast Over Surf & Sand)
        if (this.data.rtk) {
            const feats = mode === 'terrace'
                ? this.data.rtk.features.filter(f => f.properties.datum_label.includes('Low-Tide'))
                : this.data.rtk.features.filter(f => f.properties.datum_label.includes('MSL'));
            this.addCasedGeoJSON(
                { type: 'FeatureCollection', features: feats },
                { color: '#FFFFFF', weight: 2.5, opacity: 0.96 },
                (f, layer) => {
                    const p = f.properties;
                    layer.bindPopup(`<strong>${p.source}</strong><br/>Walk Date: ${p.survey_date}<br/>Water Height Checked: ${p.datum_label}<br/>Profiles Covered: ${p.n_crossings}`);
                },
                this.layers.rtk
            );
        }

        this.updateLegend(mode);
    }

    updateLegend(mode) {
        const title = document.getElementById('legend-title');
        const desc = document.getElementById('legend-desc');
        const sw = document.getElementById('legend-swatches');

        if (mode === 'terrace') {
            title.textContent = 'Slide 5: Apr 2 Low-Tide Sandbar Check (−0.10 m Tide)';
            desc.textContent = 'Blue line = our raw 3 m waterline sitting right on the low-tide water edge (8.95 m vs 3D GPS). Dashed orange = old high-tide slope projection overshooting the flat sandbar (36.4 m error)!';
            sw.innerHTML = `
                <span class="swatch-item"><i class="swatch-line" style="background:#FFFFFF;border:1px solid #0B1F3A"></i> 3D GPS at Low Tide</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#38BDF8"></i> Raw 3 m Waterline (8.95 m)</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#D55E00"></i> Old Slope Guess (36.4 m)</span>
            `;
        } else {
            const s = SLIDES[this.currentSlide - 1];
            title.textContent = `Slide ${s.id}: ${s.shortTitle}`;
            desc.textContent = this.tideGateOn
                ? 'Showing 27 clean mid-tide days (±0.50 m of Mean Sea Level, ~1/week) across all 3 satellite fleets — zero beach-slope math.'
                : 'Showing all 49 clear days across every tide stage. Click any profile to compare all 3 satellites over time.';
            sw.innerHTML = `
                <span class="swatch-item"><i class="swatch-line" style="background:#0072B2"></i> PlanetScope 3 m</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#009E73"></i> Sentinel-2 10 m</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#E69F00"></i> Landsat 15 m</span>
                <span class="swatch-item"><i class="swatch-line" style="background:#FFFFFF;border:1px solid #0B1F3A"></i> 3D Scripps GPS</span>
            `;
        }
    }

    populateValidationTab() {
        const m = this.data.metrics;
        if (!m) return;
        const k = m.kpis;
        document.getElementById('kpi-rmse-msl').textContent = `${k.ps_msl_rmse_m.toFixed(2)} m`;
        document.getElementById('kpi-rmse-ps').textContent = `${k.ps_72h_direct_rmse_m.toFixed(2)} m`;
        document.getElementById('kpi-rmse-s2').textContent = `${k.s2_72h_direct_rmse_m.toFixed(2)} m`;
        document.getElementById('kpi-rmse-ls').textContent = `${k.ls15_72h_direct_rmse_m.toFixed(2)} m`;
        document.getElementById('kpi-shift').textContent = `${Math.round(k.coreg_lock_m * 100)} cm`;
        document.getElementById('kpi-purity').textContent = `${k.urban_purity_pct.toFixed(1)}%`;
        document.getElementById('kpi-noise').textContent = `${k.ps_tide_noise_drop_pct.toFixed(0)}%`;

        const ctx = document.getElementById('ablation-chart');
        if (this.ablationChart) this.ablationChart.destroy();
        this.ablationChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: m.direct_vs_mhw_chart.map(d => d.label),
                datasets: [{
                    label: 'RMSE vs. 3D Scripps GPS (m)',
                    data: m.direct_vs_mhw_chart.map(d => d.rmse_m),
                    backgroundColor: m.direct_vs_mhw_chart.map(d => d.color),
                    borderRadius: 4
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { beginAtZero: true, title: { display: true, text: 'Error vs. Blind 3D Scripps GPS (m)', font: { size: 10 } } },
                    y: { ticks: { font: { size: 10 } } }
                }
            }
        });

        const ftbody = document.getElementById('funnel-tbody');
        ftbody.innerHTML = m.funnel_table.map((r, idx) => `
            <tr class="${idx === m.funnel_table.length - 1 ? 'funnel-total-row' : ''}">
                <td><strong>${r.fleet}</strong></td>
                <td>${r.cloud}</td>
                <td>${r.clear}</td>
                <td class="gate-pass">${r.msl}</td>
            </tr>
        `).join('');

        const tbody = document.getElementById('strip-qa-tbody');
        tbody.innerHTML = m.passes.map(st => `
            <tr>
                <td>${st.utc_date}</td>
                <td><span class="sensor-tag sensor-${st.sensor_code.toLowerCase()}">${st.sensor_code}</span></td>
                <td>${st.qa_detail}</td>
                <td>${st.z_tide_navd88_m >= 0 ? '+' : ''}${st.z_tide_navd88_m.toFixed(2)}</td>
                <td class="${st.in_msl_050 ? 'gate-pass' : 'gate-flag'}">${st.in_msl_050 ? 'MID-TIDE' : 'SKIPPED'}</td>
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
        this.selectTransectByNum(15, false);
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
            document.getElementById('tr-obs-badge').textContent = `Mid-Tide Dates: ${p.n_msl_obs}`;
            document.getElementById('tr-excursion-badge').textContent = `El Niño Range: ${p.elnino_excursion_m ?? '--'} m`;

            this.layers.highlight.clearLayers();
            L.geoJSON(feat, { style: { color: '#38BDF8', weight: 4.8, opacity: 1 } }).addTo(this.layers.highlight);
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
        const modeText = this.tideGateOn ? 'Mid-Tide (±0.50 m)' : 'All Clear Tides';
        document.getElementById('transect-chart-title').textContent = `T#${prof.transect_num} (${tid}) — ${modeText}`;

        const filt = arr => this.tideGateOn ? arr.filter(o => o.in_msl) : arr;
        const ps = filt(prof.ps_obs || []);
        const s2 = filt(prof.s2_obs || []);
        const ls = filt(prof.ls_obs || []);
        const rtk = prof.rtk_obs || [];

        const allDates = Array.from(new Set([
            ...ps.map(o => o.date),
            ...s2.map(o => o.date),
            ...ls.map(o => o.date),
            ...rtk.map(r => r.date)
        ])).sort();

        const psMap = Object.fromEntries(ps.map(o => [o.date, o.x_raw]));
        const s2Map = Object.fromEntries(s2.map(o => [o.date, o.x_raw]));
        const lsMap = Object.fromEntries(ls.map(o => [o.date, o.x_raw]));
        const rtkMap = Object.fromEntries(rtk.map(r => [r.date, r.x_rtk]));

        const ctx = document.getElementById('transect-chart');
        if (this.transectChart) this.transectChart.destroy();
        this.transectChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: allDates,
                datasets: [
                    {
                        label: '3D GPS Walk (MSL)',
                        data: allDates.map(d => rtkMap[d] ?? null),
                        borderColor: '#0B1F3A',
                        backgroundColor: '#F59E0B',
                        borderWidth: 2,
                        pointStyle: 'rectRot',
                        pointRadius: 6,
                        spanGaps: true,
                        tension: 0.1
                    },
                    {
                        label: 'PlanetScope 3 m',
                        data: allDates.map(d => psMap[d] ?? null),
                        borderColor: '#0072B2',
                        backgroundColor: '#0072B2',
                        pointStyle: 'circle',
                        pointRadius: 4,
                        spanGaps: true,
                        tension: 0.15
                    },
                    {
                        label: 'Sentinel-2 10 m',
                        data: allDates.map(d => s2Map[d] ?? null),
                        borderColor: '#009E73',
                        backgroundColor: '#009E73',
                        borderDash: [4, 3],
                        pointStyle: 'rect',
                        pointRadius: 4,
                        spanGaps: true,
                        tension: 0.15
                    },
                    {
                        label: 'Landsat 8/9 15 m',
                        data: allDates.map(d => lsMap[d] ?? null),
                        borderColor: '#E69F00',
                        backgroundColor: '#E69F00',
                        borderDash: [2, 3],
                        pointStyle: 'triangle',
                        pointRadius: 5,
                        spanGaps: true,
                        tension: 0.15
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'top', labels: { boxWidth: 10, font: { size: 10 } } } },
                scales: {
                    y: { title: { display: true, text: 'Beach Width / Waterline Position (m)', font: { size: 10 } } },
                    x: { ticks: { maxTicksLimit: 8, font: { size: 9 } } }
                }
            }
        });
    }

    populateMediaGallery() {
        const gal = document.getElementById('figure-gallery');
        gal.innerHTML = '';
        GALLERY_FIGURES.forEach(item => {
            const card = document.createElement('div');
            card.className = 'gallery-item';
            card.innerHTML = `
                <img src="${item.src}" alt="${item.title}" loading="lazy" />
                <div class="gallery-item-meta">${item.title}</div>
            `;
            card.addEventListener('click', () => this.openLightbox(item.src, item.caption));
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
