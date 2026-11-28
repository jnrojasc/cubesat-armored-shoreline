---
title: "Mapping Coastlines Automatically From Space — Without Slope Guesswork"
subtitle: "Combining PlanetScope (3 m), Sentinel-2 (10 m) & Landsat (15–30 m) · Tested at Oceanside, CA"
duration: "13:45 (15:00 max)"
deck_id: "1uGMwaSAsLcZGeTMmyGrfepOAWsnLOBPIYi-zfYH_ZbM"
---

## Mapping Coastlines Automatically From Space — Without Slope Guesswork

- General Cloud + Python Tool (`PlanetScope` · `Sentinel-2` · `Landsat`)
- Test Site: Oceanside, CA (`53` Profiles: Wide Sand + Narrow Rock Wall)
- Checked Blind Against Monthly 3D GPS Beach Walks

![Study Area](../../Modelo v3/Maps/nature_edition/fig1_study_area_multisensor_nature.png)

<!--
Deck Metadata & Macro Narrative:
Context: GIST 250 Final Presentation (13:45 target, 15:00 max, 7 slides, general audience).
Story Arc: [AND] Coastal towns need weekly shoreline maps and satellites photograph every coast, [BUT] free 10-to-30 m pixels blur narrow rock-backed beaches while old high-tide slope formulas add up to 28 m of fake math error at low tide; [THEREFORE] our automated workflow locks 3-m CubeSats to city streets, checks waterlines at the real water height (proving ~4 m mid-tide and 6 m overall accuracy), and combines three satellite fleets near mid-tide (~1 shoreline/week) to track 30 m of El Niño beach loss—leaving sandbar slope physics for the Capstone.

[Time: 0:00 – 1:30]
Good morning everyone. Imagine walking out to your local beach after a winter storm and seeing that thirty meters of sand has vanished. Coastal towns need to know where the water meets the beach week by week. Walking the sand with survey gear gives exact answers, but crews can only do that once a month.

In this course, I built an automated tool in Google Earth Engine and Python that traces the water's edge from space. It works on any coastline and in any season by combining three satellite fleets: Landsat, Sentinel-2, and PlanetScope.

To test our tool under both easy and hard conditions at once, we ran it along nearly four kilometers of Oceanside, California. In the north, Oceanside has a wide sandy beach almost three hundred meters across. In the south, waves push right up against dark rock walls, leaving a narrow strip of dry sand.

Best of all, we checked every satellite line against real three-dimensional GPS beach walks from Scripps. And we locked those GPS files away in code until our very last step, so we could never tune our tool to the answers.

Transition: Let's zoom in to see why we need three different satellites in the first place.
-->

---

## Free 10–30 m satellites blur narrow rock-backed beaches; 3-m CubeSats see the sand.

- **Landsat (`15–30 m`):** Basketball-court pixels blur rock & surf (`15 m` error)
- **Sentinel-2 (`10 m`):** Reliable every 5 days (`11 m` error, `25` dates)
- **PlanetScope (`3 m`):** Car-lane pixels see narrow sand (`4–6 m` error)

![Multi-Sensor Zoom](../../Modelo v3/Maps/nature_edition/fig2_multisensor_riprap_zoom_nature.png)

<!--
[Time: 1:30 – 3:30]
This close-up south of Oceanside Pier shows the exact same stretch of narrow beach seen by all three satellite fleets. Here, the dry sand is narrower than a tennis court, backed by dark granite boulders.

On the left is Landsat, a free public satellite. Each pixel covers thirty meters, about the length of a basketball court, or fifteen meters when sharpened. In the middle is Sentinel-2, another free mission with ten-meter pixels. Both satellites carry a special infrared light sensor that water absorbs like a sponge. On wide sandy beaches, they work great.

But look at what happens on a narrow beach. One big Landsat or Sentinel-2 pixel mixes dark rock, dry sand, and white surf foam into a single blurry square. Plus, winter clouds left us only ten clear Landsat days in seven months.

Now look at PlanetScope on the right. Fleets of shoebox-sized CubeSats take photos at three-meter resolution, roughly the width of a car lane. Suddenly we fit three to eight sharp pixels across that narrow sand!

However, those tiny cameras bring two headaches. First, they wobble by a few meters between orbits. Second, they lack that special water-absorbing infrared sensor, so bright city roofs and dark wet rocks can fool older computer models.

Transition: Solving those two camera headaches led us to an even bigger realization about how scientists test satellite shorelines.
-->

---

## Our workflow traces the water's edge directly and skips beach-slope guesswork.

- **1–2 Align:** Cloud clip -> street lock -> sand vs. rock
- **3–4 Filter:** Trace lines (`49` d) -> mid-tide (`~1/wk`)
- **5 Check:** Test vs. 3D GPS (sandbar math -> Capstone)

![Multi-Sensor Architecture](../../Modelo v3/Maps/nature_edition/fig4_multisensor_v3_1_architecture_nature.png)

<!--
[Time: 3:30 – 5:45]
When a satellite snaps a photo, it catches the water at whatever height the tide happened to be that minute. In the past, most studies used a simple straight-line beach slope to shift that waterline up the beach to high tide before checking accuracy.

Feedback from coastal engineer David Gutiérrez Barceló helped us spot the trap in that habit. Shifting lines up the beach mixes two totally different jobs. Job one is image work: did we put the line on the true water's edge in the photo? That is our job in this course. Job two is sand physics: what shape is the underwater sandbar? That belongs in our upcoming Capstone project.

So we built a clean five-step workflow. First, we clip only our small beach strip in Google's cloud, avoiding giant downloads. Second, we lock every CubeSat photo onto fixed city streets and rooftops so camera wobble disappears.

Third, a machine-learning model separates city roofs and dark rocks from beach sand, then traces a smooth waterline across all three satellite fleets.

Fourth, for week-to-week tracking, we simply keep photos taken near mid-tide, or Mean Sea Level. And fifth, we check our raw waterlines directly against 3D GPS beach walks at the exact height the water stood during each photo.

Transition: Before we ever opened those GPS walks, we made every image step prove itself on its own.
-->

---

## Two automatic filters narrow 122 satellite scenes to 27 clean mid-tide days.

- **Funnel:** `122` scenes -> `49` clear days -> `27` mid-tide (`~1/wk`)
- **`15 cm` Lock:** `26/26` CubeSats aligned to city streets
- **`96%` Split:** Separates city roofs & boulders from sand

![Funnel & Quality Checks](../../Modelo v3/Maps/nature_edition/fig4b_multisensor_image_funnel_nature.png)

<!--
[Time: 5:45 – 7:45]
Before we ever opened the field GPS files, our scripts ran every image through strict quality checks and two simple filters.

Look at the image funnel in the center across our seven-month test season. We started with one hundred twenty-two satellite scenes in the cloud: fifty-six from PlanetScope, forty from Sentinel-2, and twenty-six from Landsat.

First, our cloud filter threw out foggy and stormy passes, leaving sixty-one clear passes across forty-nine unique days—about seven clear views every month. Second, our mid-tide filter kept only passes near Mean Sea Level: ten from PlanetScope, sixteen from Sentinel-2, and five from Landsat. Together, that gave us twenty-seven clean mid-tide days—roughly one every single week—without needing any beach-slope math!

Meanwhile, every kept image had to prove its own quality on the left. All twenty-six clear CubeSat strips locked onto fixed city streets within fifteen centimeters, removing nearly two meters of camera wobble. And our neural network separated bright city roofs and dark boulders from beach sand with ninety-six percent accuracy—all while code locks kept the GPS survey files completely hidden.

Transition: Once those checks passed, we unlocked the 3D GPS beach profiles—and the results explained everything.
-->

---

## Checking at the photo's real water height proves 4-to-6-meter accuracy on 3-m imagery.

- **Mid-Tide:** PlanetScope `3.9 m` (~1 car) · `6.1 m` overall
- **Beats Public:** Outperforms Sentinel-2 (`10.9 m`) & Landsat (`15.1 m`)
- **Low-Tide Check:** Apr 02 drops `36.4 m` to `8.95 m`

![Direct Validation & Near-MSL](../../Modelo v3/Maps/nature_edition/fig5_multisensor_direct_vs_mhw_and_msl_nature.png)

<!--
[Time: 7:45 – 10:15]
Earlier in the quarter, our three-day CubeSat error looked disappointing—over sixteen meters off! Why? Because one of our April photos happened at a very low tide, when the ocean pulled far out across a flat underwater sandbar.

Look at the aerial map on the left from April second. When we used the old method—drawing a straight-line slope to guess where high tide would sit—that straight line overshot the flat sandbar and missed by thirty-six meters! Those orange squares sit way out in the surf.

Now look at the blue dots on the exact same photo. When we check our satellite line against the 3D GPS beach profile at the real height of the water that morning, our error drops to under nine meters! Our line was sitting right on the water's edge the whole time. The old slope math created twenty-eight meters of fake error.

Across the whole season on the right, three-meter PlanetScope places the waterline within about four meters near mid-tide—roughly one car length—and six meters across all tides. That beats ten-meter Sentinel-2 at eleven meters and fifteen-meter Landsat at fifteen meters, especially along the narrow rock walls.

Transition: So how do we use these three satellites together over time without needing beach-slope math?
-->

---

## Combining all three satellites tracks El Niño beach loss almost weekly — with zero slope math.

- **`27` Mid-Tide Dates:** `~1/wk`, `-45%` tide noise
- **`30 m` Storm Loss:** Caught weeks before GPS walk
- **Capstone Next:** Sandbar physics for extreme tides

![Multi-Sensor El Niño Timeline](../../Modelo v3/Maps/nature_edition/fig6_multisensor_complementarity_elnino_timeline.png)

<!--
[Time: 10:15 – 12:30]
This timeline shows why combining three satellite fleets is so powerful in practice. Because a satellite flies over Oceanside every few days, we can afford to be picky. We simply keep photos taken near mid-tide—within half a meter of Mean Sea Level—and skip extreme high and low tides.

Look at the bottom schedule first. Each colored dot is a clean mid-tide photo; the faint gray ticks are extreme tides we skipped. Landsat alone gives only five mid-tide dates in seven months. Sentinel-2 gives sixteen. PlanetScope adds ten more. Together, they give us twenty-seven mid-tide shorelines—almost one every single week—and cut tide noise nearly in half.

Now look at the middle wave chart and the top beach chart on northern Oceanside beach. In October and November, before winter storms arrived, the beach was over eighty meters wide. Both satellites and the yellow GPS diamonds agree.

Then, right at New Year's, giant El Niño swells over three meters tall hit the coast, followed by February storms. Notice how PlanetScope on January first and Sentinel-2 on January eighth caught that thirty-meter drop in beach width weeks before the GPS crew could walk the beach on January twenty-fifth!

In cloudy February, the three fleets passed the baton day by day—Landsat on the fourteenth, PlanetScope on the fifteenth, and both Sentinel-2 and Landsat within about one meter of each other on the twenty-second. And on March eighth, Sentinel-2 measured 55.4 meters while the GPS walk measured 55.3 meters!

Those faint gray ticks we skipped at extreme low tide? Making those useful requires modeling curved sandbars—which is the exact starting line for my upcoming Capstone project.

Transition: Let's wrap up with what building this tool taught me in GIST 250.
-->

---

## Course workflows turned cloud satellite archives and Python scripts into a tested coastal tool.

- **Cloud + ML:** Tiny beach clips (`0` giant downloads)
- **Plan First:** `16` code checks sync database, slides & map
- **Capstone Ready:** Waterlines solved -> sand physics next

Visual Evidence Spec: Synthesis cards & Capstone bridge.

<!--
[Time: 12:30 – 14:00]
Stepping back, three habits from this course turned raw satellite archives into a tool anyone can inspect and reuse.

First, cloud clipping and camera-matched machine learning: Google Earth Engine let us cut tiny two-square-kilometer beach strips in the cloud instead of downloading hundreds of megabytes per photo, while matching our models to each camera's light sensors.

Second, writing and reviewing a clear design plan before coding: testing our plan up front caught subtle bugs early, and sixteen automated software checks now verify that our database, charts, slides, and live web map all report the exact same numbers.

Third, keeping our goal focused and honest: locking away the GPS answers until the end—and checking our lines right where the water met the sand—let us finish this course with a clean, proven waterline tool, ready to tackle sandbar physics and sand volume in the Capstone.

Thank you very much—I would love to take your questions!
-->
