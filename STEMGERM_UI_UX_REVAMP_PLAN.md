# Stemgerm UI/UX Revamp Plan

**Audience:** the two implementing agents (a Terminal Agent and an Antigravity Agent) and the project owner who reviews their work.
**Scope:** frontend UI/UX only. `predictor.py`, the GEO loader, the scoring maths, model loading and every exported data format stay exactly as they are.
**Status of this document:** a plan only. It changes nothing. It was written on 2026-12-05 against commit `dd1b070`.

---

## 0. How to read this plan

| Tag | Meaning |
|---|---|
| **[EXISTING]** | Behaviour that is in the code today, with file and line references |
| **[PROPOSED]** | New UI behaviour or a new visual. No predictor change is needed |
| **[FIX]** | A defect in the current UI (contrast, misleading chart, wrong label) |
| **[VERIFY]** | An API detail the implementer must confirm in Streamlit 1.68 before relying on it |
| **T-x / A-x** | Task IDs for the Terminal Agent (T) and the Antigravity Agent (A). See §13 |

Line numbers refer to `app.py` and `predictor.py` at commit `dd1b070`.

### 0.1 Inputs and their limits (please read)

1. **Screenshots.** The two screenshots mentioned in the brief never reached the planning session. No image file is attached and none is in the repository. §3 therefore rebuilds the rendered screen from the code. Every pixel value in it (heights, colours, font sizes, column ratios) comes from `app.py`'s CSS and layout calls, so it is exact for what the code produces. Task **T-0.4** captures real baseline screenshots before any change, and those replace the reconstruction as the visual reference.
2. **Skills.**
   - `ui-ux-pro-max` is installed at `~/.claude/skills/ui-ux-pro-max`. I ran its design-system generator and 13 domain searches (style, colour, typography, chart, UX). The results are cited inline as *(uupm)*.
   - `awesome-design-md` and `react-bits` are **not installed**. I checked `~/.claude/skills`, `~/.agents/skills` and the plugin registry. Instead I read their public documentation: github.com/VoltAgent/awesome-design-md together with the Linear, Stripe, Vercel and Supabase DESIGN.md analyses on getdesign.md, and github.com/DavidHDev/react-bits together with reactbits.dev. Results are cited as *(adm)* and *(rb)*. React Bits' per-component peer dependencies were not verified (they are listed per component on each Code tab). Its licence is **MIT + Commons Clause**: components may be used and adapted inside an app, but not resold or redistributed as components.
3. **App launch.** The repository's `.venv` was built on Linux/WSL (`bin/`, `python3.14`), and the Windows Python on this machine has no Streamlit installed. Installing packages was out of scope, so the app was not run during planning. T-0.4 runs it.

---

## 1. Verified technology stack (answers to questions a–i)

All of the following was confirmed from project files: `requirements.txt`, `.streamlit/config.toml`, `app.py`, and `../.venv/lib/python3.14/site-packages`.

| Question | Verified answer | Evidence |
|---|---|---|
| a) Framework / version / build tool | **Streamlit 1.68.0** (Python). There is **no JS build tool**: no `package.json`, Vite, webpack or Node project anywhere in the repo. The app runs with `streamlit run app.py` | `streamlit-1.68.0.dist-info` in venv; `requirements.txt: streamlit>=1.50` |
| b) Language | **Python 3.14.** The UI is Python plus HTML/CSS strings passed to `st.markdown(..., unsafe_allow_html=True)`. There is **no TypeScript and no JavaScript** in the repo | `app.py` |
| c) UI component libraries | **Only Streamlit's built-in widgets** (BaseWeb/React under the hood, not editable): `st.popover`, `st.button`, `st.tabs`, `st.selectbox`, `st.pills`, `st.slider`, `st.radio`, `st.file_uploader`, `st.dataframe`, `st.metric`, `st.expander`, `st.toggle`, `st.multiselect`, `st.download_button`, `st.progress`, `st.image`. No shadcn, MUI or other library | `app.py` |
| d) Styling | **Plain CSS** in one f-string named `CSS` (`app.py:61–346`). It targets Streamlit's `data-testid` attributes and `.st-key-*` classes. Inter is loaded through a Google Fonts `@import`. The Streamlit theme lives in `.streamlit/config.toml` (`primaryColor #10B981`, light base). There is no Tailwind, CSS Modules or styled-components, so there is no "version" | `app.py:61`, `.streamlit/config.toml` |
| e) Animation | **CSS only.** Two keyframes (`sg-nav-enter`, `sg-tab-arrive`) plus hover `transform`/`box-shadow` transitions. A global `prefers-reduced-motion` kill switch exists (`app.py:214`). No Motion, GSAP or React Bits | `app.py:98, 135–216, 302` |
| f) Charts / visualisation | **Plotly 7.2.0** (`plotly.graph_objects`): Scatter (spline, lines and markers), Bar, Scatterpolar (radar), Heatmap, and Barpolar (petal). The hero "cell sphere" is a **hand-written inline SVG** (`cell_sphere_svg`, `app.py:389`). Altair and pydeck come bundled with Streamlit but are unused. No ECharts, D3 or Three.js | `app.py:23, 824–928, 1054–1310` |
| g) Tables / state / data | Tables use `st.dataframe` with `st.column_config` (`ProgressColumn`, `NumberColumn`) over pandas 3.1.2 and numpy 2.5.5. State is **`st.session_state`** (the `DEFAULTS` dict, `app.py:457`) plus `@st.cache_data`/`@st.cache_resource`. No external state library | `app.py:457–580, 1037` |
| h) Backend link | Out of scope by owner decision. The UI calls only `P.analyse_csv`, `P.prioritise`, `P.optimization_plan` and related helpers. **This plan never changes `predictor.py`** | — |
| i) Deployment target | Desktop-first responsive web app with proper tablet and mobile support. This drives §10 | Owner answer |

### 1.1 What this means for Motion, GSAP and React Bits (the key decision)

Motion (Framer Motion), React Bits and React Three Fiber are **React libraries**. Stemgerm has no React layer you can edit, so none of them can be dropped in. There are three ways forward:

| Path | What it is | New dependencies | Verdict |
|---|---|---|---|
| **A. Streamlit-native premium** | Rebuild the visuals with design-token CSS, inline SVG, upgraded Plotly figures, and **`st.components.v2`** micro-components written in plain HTML/CSS/JS strings. That API ships in 1.68 (`streamlit/components/v2/__init__.py:243`, `component(name, html=, css=, js=, isolate_styles=True)`). React Bits effects are **ported** as CSS or vanilla JS, adapted from the MIT + Commons Clause source with credit | **None.** No pip package, no npm, no build step | **Recommended.** Used for every phase in this plan |
| B. Packaged React component | One Streamlit component package (React + Vite, `asset_dir` in `pyproject.toml`) for the hero only, which would let it use Motion or React Bits verbatim | Node toolchain, npm deps, build pipeline | Optional Phase 5 only, if Path A's hero still feels insufficient |
| C. Rewrite in React/Next.js | Port the whole UI to a JS front end | Full rewrite plus an API layer over `predictor.py` | **Rejected.** It needs backend/API work, which the owner ruled out, and it throws away 1,383 working lines |

GSAP is framework-agnostic, so it *could* run inside a components-v2 module. But every motion in this plan is a ≤600 ms transition, which CSS and the Web Animations API handle without a library. **GSAP is therefore not added.**

---

## 2. Existing project analysis

### 2.1 Files

| File | Role | Touch in this revamp? |
|---|---|---|
| `app.py` (1,383 lines) | The whole UI: CSS, header, tiles, analysis call, hero, tabs, report | **Yes.** It is decomposed into a `ui/` package (§12) |
| `predictor.py` (1,676 lines) | Parsing, scoring, GEO loader, report payloads, demo data | **No** |
| `.streamlit/config.toml` | Theme and server config | Yes, for theme tokens and fonts (T-1.2) |
| `tests/test_predictor.py` (21 tests) | Predictor tests | Run unchanged. Must stay green |
| `README.md` | Docs | Update its "What's on the page" table at the end (T-5.3). It is already out of date: it mentions a sidebar, gauges and a vision banner that `app.py` no longer renders |
| `archive/oncostem_dark/`, `longevity/` | Separate legacy and demo apps | **No** |

### 2.2 Page flow (top to bottom, `app.py`)

1. `set_page_config(layout="wide", sidebar collapsed)`. The CSS removes the sidebar entirely. **[EXISTING]**
2. **Header** (`589–659`): logo SVG, title and subtitle on the left. On the right are three `st.popover`s:
   - **📁 Data:** uploader, Normal SC and Cancer SC presets, per-cell-line demo, template download, clear.
   - **🌐 GEO:** accession input, suggested-series pills, Fetch.
   - **⚙️ Settings:** passage slider, |z| threshold slider, scoring-engine radio, model upload or path.
3. GEO fetch runs after the header with an `st.progress` bar (`524–550`). Errors use `st.error`.
4. **Seven pastel tiles** (`675–696`): four cell lines (`ct`) and three assays (`assay`), all `st.button`s. The active one is marked through the CSS key class `tile_active_*`.
5. **Empty state** (`704–714`) when no data is loaded, with three start buttons.
6. **Guards** (`719–744`): assay/data mismatch notes, then the analysis call `run_analysis` (cached).
7. **Sample selector and source chips** (`755–786`). The selectbox label is hidden, and by default it selects the highest-risk sample. Chips show the source, the engine and the first 8 characters of the MD5.
8. Model note and **missing-marker warning** (`788–799`), with the coverage-based "confidence".
9. **Hero** (`934–979`), three columns:
   - the cell sphere SVG;
   - three stat boxes: active sample, molecular culture age, transplant decision with rank;
   - a column holding two stat boxes (key drivers, reference and confidence) above a **Tumorigenicity KPI card with a spline chart**.
10. **KPI row** (`982–1008`): a Longevity card (bars) and a Proliferation & marker-profile card (line chart).
11. **Tabs** (`1014`):
    - **Candidates & Comparison:** ranking `st.dataframe`, grouped-bar "matrix", and single-cell metrics.
    - **Biomarkers & Pathways:** marker alert cards by suite, expression vs control, pathway radar with overlays, and an expander holding the driver table, z-heatmap and full table.
    - **Optimization & Report:** −pts headline with petal chart, top recommendations, before/after bars, QR verification, the report expander, and four downloads.

### 2.3 Data the UI already has (it can be shown without new computation)

| Value | Where it comes from | Shown today? |
|---|---|---|
| `res.proliferation_score`, `res.risk_score`, `res.risk_label`, `res.pathways` | `P.analyse_csv` | Yes |
| `rank_df` (rank, decision Advance/Review/Exclude) | `P.prioritise` | Yes |
| `out["z"]` (all markers × all samples) | `P.analyse_csv` | Partly (heatmap in the expander) |
| `out["transform"]` (normalisation note) | `P.analyse_csv` | **No** (JSON export only). See [PROPOSED] provenance panel |
| `geo["title"]`, `geo["summary"]`, `geo["url"]`, `geo["note"]`, `geo["files"]` | GEO fetch | **No** (JSON export only) |
| `out["shape"]`, `out["present"]` | `P.analyse_csv` | **No** |
| `P.driver_contributions(z, ...)` | predictor | Raw table only |
| `P.CELL_TYPES[ct]["reference"]`, `["detail"]`, `P.ASSAYS[a]["detail"]` | predictor constants | **No** |
| `P.GENE_INFO[g]` (alias, compartment, explainer) | predictor constants | Explainer is truncated with an ellipsis |
| `P.GEO_SUGGESTED` notes | predictor constants | Only in the pills' `help` |

### 2.4 Defects found in the current UI (fixes need no predictor change)

| # | Defect | Where | Fix |
|---|---|---|---|
| D1 | **Contrast failures.** `LIGHT_MUTED #9CA3AF` is used for *text* (stat labels, KPI subtitles, chart ticks) at about 2.5:1 on white. Status text `#059669` (about 3.8:1) and `#D97706` (about 3.2:1) fall below 4.5:1 at the 12 px badge size. `INDIGO #6366F1` text is about 4.5:1, which is borderline | `app.py:42, 51, 259, 271` | Token split: text uses the 700 shades, fills use the 600 shades (§6.2). T-1.1 adds an automated contrast test |
| D2 | **Misleading line charts.** `risk_spline_chart` draws a smoothed spline through *unrelated categories* (Wnt, Notch, MYC, Prolif, Risk), and `trajectory_line_chart` draws a filled line across genes. A line implies continuity or order that does not exist. The trajectory chart also plots missing genes as 0 | `824–928` | Replace with categorical bullet bars and a z-deviation lollipop (§5.6, §5.7) |
| D3 | **Fabricated decomposition.** For single-sample data, `longevity_bar_chart` shows "Safety / Prolif Fit / Coverage / Pathway / Overall" as if they were the longevity components. "Pathway balance" is computed only in the UI and is not part of `P.longevity_potential` | `876–881` | Show only the real composite, with its formula in a tooltip |
| D4 | **Wrong reference in the report.** The Proliferation row uses risk bands for its flag and "<35% safe growth" as its reference. The predictor defines bands for *risk* only | `1355` | Show proliferation as informational: reference "—", flag "Info" |
| D5 | **Units.** "▲ 12.3% above 35% limit" is a difference in *percentage points* | `968` | Write "pts" |
| D6 | **The "Matrix" is not a matrix.** "Proliferation vs Tumorigenicity Matrix" is a grouped bar chart | `1053` | Use a true 2-D risk map (§5.10) |
| D7 | **Emoji as icons** in tiles, popovers, tabs, suites, levers and buttons. *(uupm anti-pattern: "No emojis as icons, use SVG")* They render differently on each OS and have no accessible names | throughout | Use Material Symbols in widgets (Streamlit's built-in `:material/…:` and `icon=`), and inline Lucide-style SVG in HTML (§6.6) |
| D8 | **Colour used as decoration.** There are 7 tile pastels, a 3-colour nav, 3 tab pastels and a fuchsia gradient on the active tab. These compete with the semantic safe/caution/risk colours | `110–116, 139–151, 191–201` | One neutral surface system. Hue is kept only as a small identity chip (§6.2) |
| D9 | **Selection is not exposed to assistive tech.** The active tile is shown only by a CSS border. Buttons carry no pressed state | `686–696` | Phase 1 adds a text cue. Phase 3 adds the `sg_choice_group` radiogroup (§5.2) |
| D10 | **The sample selector has no visible label** (`label_visibility="collapsed"`), and the default (highest-risk) choice is not explained | `758` | Visible label plus helper text |
| D11 | **Hidden settings change results invisibly.** Passage and the |z| threshold live inside the Settings popover, and their current values are never shown | `643–644` | Context chips in the header |
| D12 | **Stray mixing of engines.** The what-if tab subtracts a *mock-heuristic* counterfactual gain (`optimization_plan` always uses `mock_scores`) from a score that may have come from a *trained model* (`opt_tumor = tumor - total_gain`, `1252`). This is a display honesty issue | `1250–1254` | UI disclosure only: when `res.runtime == P.RUNTIME_TRAINED`, show a notice that what-if values come from the mock heuristic. Calculations are unchanged |
| D13 | **The tab selection indicator is hidden.** Streamlit's native sliding indicator `.react-aria-SelectionIndicator` is set to `display:none` | `204–206` | Re-enable it and style it. This gives an animated tab indicator for free |
| D14 | **Many 12 px labels** (`.74–.78rem`), and the tile titles are 12.5 px | CSS | Type scale with a 12 px floor (§6.3) |
| D15 | Wording: "Transplant Decision" overstates what a research-only heuristic can say | `945` | Use "QC decision (research use)" |

---

## 3. Screenshot analysis (rebuilt from code; replace with T-0.4 captures)

The brief describes two screenshots. Based on the page flow, **Screen 1** is the top of the page (header to KPI row) and **Screen 2** is the analysis tabs. The table maps every visible component to its purpose and to the redesign section that covers it.

### Screen 1: workspace overview

| # | Visible component | Purpose | Current look (from code) | Problems | Redesign |
|---|---|---|---|---|---|
| 1 | Logo, "Stemgerm" and subtitle | Brand | 38 px orange bar-chart logo, 28 px/800 navy title, 13.4 px grey subtitle | Subtitle is long; the orange logo is the only warm hue on the page | §5.1 |
| 2 | Data, GEO and Settings buttons | Data in, config | Three 54 px pastel buttons (yellow, cyan, lavender) with emoji, 15.4 px/700, and an entrance animation | Three loud colours for equal-rank actions; emoji | §5.1 |
| 3 | 7 tiles | Choose cell line and assay | 110 px pastel buttons, emoji, 12.5 px text, all seven in one row | Two different questions with no group labels; small text; at mobile widths they stack into 7 full-width buttons (about 800 px of scrolling) | §5.2 |
| 4 | Sample selector | Pick the active sample or track | Selectbox with no label | D10 | §5.3 |
| 5 | Source, engine and MD5 chips | Provenance | 12 px pills, right-aligned | Useful; settings values are missing | §5.1 |
| 6 | Missing-marker banner | Data-quality guard | Amber box with code chips | Good content; "confidence" really means *coverage* | §5.4 |
| 7 | Cell sphere | Visual anchor | 215 px SVG with three colour states | Decorative; shows only the band | §5.8 |
| 8 | Stat boxes (Active Sample, Molecular Culture Age, Transplant Decision, Key Drivers, Reference & Confidence) | Key facts | Bordered boxes, 12 px labels in `#9CA3AF` (D1), 16 px values with ellipsis truncation | **The decision, the app's main output, is a small text box** | §5.5 |
| 9 | Tumorigenicity KPI and spline | Main risk score | 33 px number, delta in "%", rose spline | D2, D5 | §5.5, §5.6 |
| 10 | Longevity card and bars | Safe-expansion heuristic | Lavender bars, purple for the active sample | D3; the heuristic is not labelled | §5.7 |
| 11 | Proliferation & marker profile line | Marker levels | Indigo filled line over genes | D2 | §5.7 |

### Screen 2: analysis tabs

| # | Visible component | Purpose | Current look | Problems | Redesign |
|---|---|---|---|---|---|
| 12 | Tab bar | Section switch | Three 54 px pills, each a different pastel; the active one is a violet-fuchsia gradient | D8, D13 | §5.9 |
| 13 | Candidate ranking table | Rank candidates, lowest risk first | `st.dataframe` with three progress columns | Cannot select a row to make it the active sample; the decision is plain text | §5.10 |
| 14 | Proliferation vs Tumorigenicity "matrix" | Compare samples | Grouped bars with dotted 35/65 lines | D6 | §5.10 |
| 15 | Single-cell metrics | scRNA-seq quality control | Three `st.metric`s and a % expressing bar | Fine; restyle | §5.10 |
| 16 | Biomarker suite cards | Per-marker status | Rows with the same emoji per suite, truncated explainers, status badges | Repeated icons; truncated text; the z value is text only | §5.11 |
| 17 | Expression vs control | Marker level vs reference ± SD | Horizontal bars plus a reference tick and SD | Good chart; colour by alert level | §5.11 |
| 18 | 360° pathway radar | Pathway shape vs control | Three-axis radar with overlays | Three axes make a triangle; *(uupm: radar needs 5–8 axes)* | §5.11 |
| 19 | Driver, heatmap and full-table expander | Explainability | Raw contribution table, heatmap, full table | The contribution table is unreadable as numbers | §5.12 |
| 20 | Optimisation headline and petal chart | What-if risk reduction | 41.6 px "−x pts" and a Barpolar petal | Petal duplicates the recommendations; D12 | §5.13 |
| 21 | Top recommendations | Actions | Emoji icon, lever, share %, action | Good content | §5.13 |
| 22 | Before vs after | Counterfactual | Grouped horizontal bars | Use a dumbbell | §5.13 |
| 23 | QR verification, report and downloads | Provenance and export | QR image, report in an expander, four buttons | D4; the report is hidden until expanded | §5.14 |

"Research comparison sections" in the brief maps to items 13–14 (sample comparison), 18 (radar overlays) and 19 (heatmap). §8 proposes a dedicated compare view.

---

## 4. Design direction: "Stemgerm Lumen"

**One sentence:** a calm, instrument-grade light workspace (white surfaces, navy ink, hairline borders) where colour is reserved for **meaning**: violet means "selected or brand", and green, amber and rose mean safe, caution and risk. A single luminous schematic of a cell is the one expressive element.

How the direction was derived:
- *(uupm)* `--design-system` for "biotech research lab quality control dashboard scientific" returned the **App-Shell pattern** (top nav, filter strip, KPI strip, data table, detail panel), **Swiss Modernism 2.0** (grid, rational spacing), a **Research Lab palette** (institutional navy `#1E3A5F`, blue secondary, high-contrast neutrals), and the anti-patterns "low hierarchy" and "cluttered visuals". I **keep its pattern and grid, and reject its serif pairing** (EB Garamond / Crimson Text). Serif body text costs scan speed in dense numeric UI, and Stemgerm's identity is already built on Inter.
- *(adm)* Linear contributes a four-step **surface ladder, hairline borders, a quiet violet primary** and 4 px spacing. Stripe contributes **navy-tinted layered shadows**, `tnum` tabular numbers and pill tags. Vercel contributes **mono eyebrows** and 12 px card radius. Supabase contributes using **accent hues only for charts and status**.
- **Identity preserved:** the navy `#1B2149` ink, violet `#7C3AED` brand, the orange bar-chart logo, Inter, the safe/caution/risk triad, and the existing layout order (header → setup → sample → verdict → evidence → tabs). The scientific workflow does not change.

What it is not: no dark "sci-fi" theme, no neon, no glass on data surfaces, and no infinite decorative motion *(uupm: "Continuous animation: use for loading indicators only")*.

---

## 5. Component-by-component redesign

Each entry lists: **Change → Look → Tech → Motion/interaction → Why → Owner task**.

### 5.1 Header and navigation (`app.py:589–659`)
- **Change:** Make the header a sticky top bar. Left: logo, "Stemgerm", and a short subtitle ("Stem-cell & IVG safety QC"), followed by a persistent **"Research use only"** pill. Right: three **equal neutral buttons** (`Data`, `GEO`, `Settings`) using Material icons `:material/upload_file:`, `:material/cloud_download:` and `:material/tune:`. Below the bar is a **context chip row**: source (with a demo/real dot), engine, `P{passage}`, `|z| ≥ {z_thr}`, `MD5 abcd1234`. The chips move here from the sample row. **[PROPOSED]** The popovers' contents are unchanged. **[EXISTING]**
- **Look:** height 64 px. Background `rgba(255,255,255,.82)` with `backdrop-filter: blur(12px) saturate(140%)` and a 1 px `--sg-border` bottom edge. This is the **only glass surface** in the app *(uupm glassmorphism: navigation and overlays; text contrast must stay ≥4.5:1, which it does over a white page)*. Buttons are 40 px tall (44 px on touch), radius 10, white, 1 px border, 14/600 text. Hover: `--sg-surface-2` background and elevation 1. The Settings button gets a small violet dot when non-default settings are active.
- **Tech:** `st.container(key="sg_topbar")` with CSS `position: sticky; top: 0; z-index: 50`. **[VERIFY]** that sticky works inside Streamlit's main scroll container in 1.68. If not, fall back to a non-sticky bar. Button icons use `st.popover(label, icon=":material/…:")` **[VERIFY]** that `icon=` is supported on popover; it is supported on button (`button.py:176`).
- **Motion:** remove the `sg-nav-enter` entrance on every rerun. Streamlit reruns on every interaction, so the entrance replays constantly, which is noise. Keep only hover (120 ms) and press (scale .98, 80 ms).
- **Mobile (<768 px):** title plus three icon buttons with visible 12 px labels underneath. The context chips collapse into a single "Context" popover.
- **Why:** equal-rank actions should look equal. Settings that change scores must be visible (D11). The research-only status should always be on screen.
- **Owner:** A-2.1 (markup and CSS), T-2.1 (chip data from session state).

### 5.2 Cell line and assay selection cards (`675–696`)
- **Change:** Split the seven tiles into a **"Setup" card** with two labelled groups:
  - **1 · Cell line** with 4 options. Subtitles come from `P.CELL_TYPES[k]["detail"]`.
  - **2 · Assay** with 3 options. Subtitles come from `P.ASSAYS[k]["detail"]`.

  Both groups keep their callbacks (`select_cell_type`, `select_assay`) and their demo-reload behaviour. **[EXISTING]** Add a "**Loaded data**" badge on the assay matching `st.session_state.data_kind`. Assays that are incompatible with the loaded data get a muted caption ("Loaded file is RNA-seq") so users learn *before* clicking. The current guard notes (`723–736`) stay. **[PROPOSED]** When a demo reloads, show `st.toast("Loaded PGCLC demo dataset")`. **[PROPOSED]**
- **Look:** tiles are 76 px tall and left-aligned. Each has a 32 px icon chip carrying its identity hue at 12 % tint (pluripotent green, MSC sky, CSC violet, PGCLC orange, bulk amber, sc blue, imaging pink, reusing today's hues as tints only), a title at 14/600, and a subtitle at 12/500 in `--sg-text-muted`, clamped to 1 line. Inactive tiles are white with a 1 px border. The **active tile** gets a 2 px `--sg-brand` ring, a `--sg-brand-50` background and a check icon at top-right. The group label is a 12/600 uppercase eyebrow. A vertical divider separates the groups (grid `4fr 3fr`).
- **Tech, Phase 1:** restyle the existing `st.button`s with CSS under the existing `st-key-tile_*` classes. Labels use Material icon shortcodes instead of emoji. The active state also appears in the label text ("✓ Selected" as a second line) so it is not conveyed by colour only (D9).
- **Tech, Phase 3:** `sg_choice_group`, a components-v2 radiogroup:
  - `role="radiogroup"`, with arrow-key and Home/End navigation and `aria-checked`;
  - it returns the selection through `setStateValue`; Python then calls the same callbacks;
  - **React Bits port:** *SpotlightCard*. A radial highlight follows the pointer through CSS variables `--mx` and `--my` updated on `pointermove`. It is off on touch devices and under reduced motion.
- **Motion:** hover lift is a 1 px shadow change (no translate in a dense grid). Selection uses a 160 ms ring and background crossfade.
- **Responsive:** desktop uses one row (4 | 3). Tablet uses two rows (cell lines 4-up, assays 3-up). Mobile uses a 2×2 grid for cell lines and a 3-up icon-first compact row for assays (64 px tall, 44 px minimum hit area). The CSS override on the keyed container is `[data-testid="stColumn"] { min-width: calc(50% - 8px) }`.
- **Why:** these are two different questions, and grouping removes the ambiguity. Real subtitles teach the domain. Mobile scroll drops from about 800 px to about 260 px.
- **Owner:** A-2.2 (Phase 1 CSS), A-3.2 (component), T-3.2 (Python wiring and state).

### 5.3 Sample selector (`755–765`)
- **Change:**
  - Add a visible label, "Active sample / track", with the helper text "Defaults to the highest-risk sample".
  - Use `format_func` so each option reads `#3 · iPSC_line_C_p42 · Exclude · 72.4%`, with rank and decision taken from `rank_df`.
  - Add **previous/next buttons** (`:material/chevron_left:` / `chevron_right`) that walk the samples in rank order.
  - For **≤12 samples**, add a band-coloured **sample strip** using `st.pills`. Each pill shows the name, a band dot and a text cue. It is synced with the selectbox through one session key, `active_sample`.
  - The selection is also set from the ranking table and the risk map (§5.10).
- **Look:** a full-width row inside a light card. The selectbox is 40 px; the pills are 32 px with mono 13 px names.
- **Tech:** `st.session_state["active_sample"]` becomes the single source of truth. **[PROPOSED]** All three inputs (selectbox, pills, table/map selection) write to it through callbacks. This lives in `ui/state.py`.
- **Why:** moving between candidates is the core research loop. Today it takes three clicks per sample and gives no rank context.
- **Owner:** T-2.2.

### 5.4 Missing-marker guard (`788–799`)
- **Change:** keep the message. Add a **coverage meter**: N segments for the core panel (present segments filled, missing ones hatched), with "9/12 detected". Rename "confidence" to "**Marker coverage: High/Moderate/Low**" and add the tooltip "Share of core panel present; not a statistical confidence". A "What happens to missing markers?" `st.expander` explains that missing markers are imputed at baseline (z = 0), as the code does (`predictor.py:494`).
- **Look:** `--sg-caution-50` background, a `--sg-caution-700` 16 px alert icon and 14 px text. Missing genes appear as mono chips.
- **Why:** this is honest about what the number means and is visual at a glance.
- **Owner:** A-2.4 (HTML), T-2.4 (data and viewmodel).

### 5.5 Diagnostic decision card and metric cards (hero, `934–979`)
- **Change:** replace the stat-box cluster with one full-width **Decision Hero** card (grid `5fr 7fr` on desktop).

  **Left: verdict block** **[PROPOSED layout, EXISTING data]**
  - Eyebrow: `QC DECISION · RESEARCH USE` (12/600 mono uppercase).
  - Decision word: **Advance**, **Review** or **Exclude** at 36/700, in the band's 700 colour, led by a 28 px icon: `check_circle`, `error`/`warning`, or `block`.
  - One sentence: "`iPSC_line_C_p42` ranks **3 of 3** · Tumorigenicity **72.4 %** (High Risk band, ≥ 65 %)."
  - **Risk band scale (risk indicator):** a 12 px track split 0–35 / 35–65 / 65–100 with labelled zones ("Safe growth", "Moderate", "High risk"). A 16 px marker shows this sample; 8 px ghost ticks show the other samples (from `results`). Thresholds come from `P.RISK_BANDS`. This is a bullet indicator *(uupm chart: "Performance vs Target → Bullet Chart; label every range and target with text")*.
  - Key-driver chips (data from `top_drivers`, `809–818`), for example `c-MYC ▲ +2.1σ`, `p53 ▼ −1.4σ`. Each chip has its explainer from `P.GENE_INFO` as a tooltip. Clicking a chip sets `st.session_state["section"]="Biomarkers"` and scrolls there (§5.9).

  **Right: four metric cards** (2×2)

  | Card | Value | Secondary line | Tag |
  |---|---|---|---|
  | Tumorigenicity | `tumor` % | "+37.4 pts above 35 safe limit" (D5) | band badge |
  | Proliferation / growth | `prolif` % | "Informational" (no safety band, see D4) | — |
  | Longevity potential | `longevity` % | "vs 70 % target" | **Heuristic** pill. Tooltip with the formula from `predictor.py:860` |
  | Molecular culture age | `P{molecular_passage}` | "Actual P{passage} · Δ {delta}p" | **Heuristic** pill |

  Each card has:
  - a label at 12/600 uppercase in `--sg-text-muted`;
  - a value at 32/700 tabular (`font-variant-numeric: tabular-nums`) in `--sg-ink`;
  - a delta chip with an arrow and text (never colour alone);
  - a 4 px micro-bullet bar along the bottom edge.

  A "Reference: {cell line} · {P.CELL_TYPES[ct]['reference']}" footnote sits under the grid.
- **Tech:** the cards are HTML from `ui/components/hero.py` and the band scale is pure CSS. Phase 3 adds **CountUp**, a React Bits *Count Up* port as a components-v2 module (§7.3). It animates numbers from the previous to the new value (600 ms, ease-out) when the active sample changes. Under reduced motion, or on first paint, it shows the final value immediately.
- **Motion:** on decision change, a **one-shot animated border** sweeps once (1.2 s) around the hero card in the band colour. This is a *StarBorder* port: a conic-gradient mask with `@property --angle`. Then it stops. It never loops.
- **Responsive:** tablet stacks the verdict above a 2×2 card grid. Mobile is the same, with cards at 2 columns and 28 px values (single column below 360 px).
- **Why:** the decision is the product's answer and should be the first thing read. The current layout spreads it across five boxes.
- **Owner:** A-2.5 (layout and CSS), A-3.3 (CountUp, border), T-2.5 (viewmodel fields).

### 5.6 Risk spline (`824–867`) → Pathway & score bullets [FIX D2]
- Replace it with horizontal **bullet bars** for `res.pathways` (Wnt, Notch, MYC targets for RNA-seq; Growth kinetics, Nuclear morphology, Motility for imaging). The scale is 0–100 with a **reference tick at 50** ("50 = reference baseline", which is the definition in `predictor.py:523`) and value labels. Proliferation and Risk are *not* mixed in, because they already appear in the metric cards.
- **Tech:** Plotly `go.Bar(orientation="h")` with a shape at x = 50 and `texttemplate`.
- **Owner:** T-2.6.

### 5.7 Longevity bars and marker-profile line (`870–928`) → evidence row [FIX D2, D3]
- **Marker deviation lollipop** replaces the line. Core markers go on the y-axis, grouped by `P.GENE_CATEGORY` with category separators. The x-axis is z-score −4…+4, with a shaded `±z_thr` band and a 0 line. Each marker gets a stem and dot. Dot colour comes from `P.marker_alert_level`, and dot **shape** from the status (▲ up, ▼ down, ● normal, ○ missing at 0, labelled "imputed"). Imaging uses the same chart over `P.IMAGING_KEYS`. *(uupm: never colour alone; Plotly symbol per status.)*
- **Longevity:** with ≥2 samples, a horizontal sorted bar per sample with the active one highlighted, a dashed target line at 70, and value labels. With a single sample, **only** a bullet (value vs 70). The fabricated decomposition is removed (D3).
- **Owner:** T-2.6.

### 5.8 Cell visualisation (`389–448`) → schematic cell glyph [PROPOSED]
- **Change:** make the sphere **data-driven and explicitly schematic**. It is labelled "Schematic: encodes the scores above, not a micrograph".
  - Membrane ring colour = risk band.
  - Three (RNA) or three (imaging) **receptor arms**, one per entry in `res.pathways`. Arm length maps 0–100 to 40–90 % of the radius. A dashed circle marks the 50 reference.
  - Nucleus: radius fixed for RNA. For imaging, it scales with the `nc_ratio` z (clamped), and the membrane wobble amplitude follows `−circularity` z.
  - Small cytoplasm dots carry no data and are marked `aria-hidden`.
- **Look:** 240 px on desktop and 180 px on mobile. Soft radial gradients reuse today's violet palette. Glow is a CSS `drop-shadow` in the band colour at 25 %. This draws on React Bits *Orb* as a look, done with static radial gradients, **not WebGL**.
- **Interaction:** hover or focus on an arm (each arm is a focusable `<g tabindex=0>` with `aria-label="Wnt signalling 62 of 100"`) shows a tooltip. Values tween over 400 ms when the sample changes. There is no idle animation.
- **Tech:** a components-v2 module `sg_cell_glyph` that takes data `{band, pathways:{name:value}, imaging:{nc_z, circ_z}|null}`. It is pure SVG and JS. **Three.js/R3F is rejected** for this (§9): there is no 3-D data to encode, it costs WebGL and accessibility, and it adds dependencies.
- **Placement:** the left column of the Decision Hero on desktop; hidden on mobile under 480 px (the metric cards carry the same data).
- **Why:** it keeps the product's visual signature and makes it *true*.
- **Owner:** A-3.4.

### 5.9 Tabs (`1014–1018`) [FIX D8, D13]
- **Change:** use one neutral segmented track (`--sg-surface-2`, radius 12, 4 px padding). Tabs are 40 px with 14/600 labels and Material icons (`:material/leaderboard:` Candidates, `:material/genetics:` Biomarkers, `:material/insights:` Optimisation & report). The active tab is a white pill with elevation 1 and `--sg-ink` text. Re-enable and style **`.react-aria-SelectionIndicator`** (do not hide it) so the indicator *slides* between tabs, which is a native animated tab. The panel content fades in over 200 ms (`opacity` and `translateY(4px)`). Add **count badges** to labels where cheap ("Candidates · 3").
- **Lazy rendering and deep links [PROPOSED]:** Streamlit 1.68 `st.tabs(..., key="section", on_change="rerun")` runs **only the selected tab's body**. The docstring says: "To enable lazy execution where only the selected tab's content runs, use `on_change="rerun"` … Each tab's `.open` property indicates whether it [is open]". It also supports `bind="query-params"`. Wrap each tab body in `if tab.open:`. Effects:
  1. Far fewer Plotly figures are built per rerun, which is a performance gain.
  2. Driver chips can switch tabs through `st.session_state["section"]`.
  3. The URL holds the open section.

  **[VERIFY]** the exact `bind=` value and the `.open` semantics in 1.68 with a 10-line spike (T-0.3).
- **Owner:** A-2.6 (CSS), T-2.7 (lazy, state, deep link).

### 5.10 Candidates & comparison (`1020–1099`)
- **Ranking table:**
  - **Row selection** uses `st.dataframe(..., on_select="rerun", selection_mode="single-row", key="rank_tbl")`, which is supported (`arrow.py:193`). The selected row sets `active_sample`. **[PROPOSED]**
  - Columns: Rank, Sample (pinned via `column_config` `pinned=True`, supported at `column_types.py:332`), Decision as a `TextColumn` with a text glyph (`✓ Advance`, `! Review`, `✕ Exclude`), and the three existing progress columns.
  - Add **decision filter pills** (Advance / Review / Exclude, multi-select) above the table, and a search box when there are more than 20 rows.
  - `st.dataframe` is a virtualised canvas grid that handles thousands of rows, so **TanStack Table is not needed**.
- **Risk map [FIX D6]:**
  - Scatter with x = proliferation and y = tumorigenicity, both 0–100.
  - Horizontal background **band rectangles** at 0–35 / 35–65 / 65–100 with left-edge text labels.
  - Marker **symbol by decision** (circle / diamond / x) and colour by band. The active sample gets a ring and a label.
  - Hover template: rank, decision, longevity.
  - Clicking a point selects that sample via `st.plotly_chart(..., on_select="rerun", selection_mode="points")` (`plotly_chart.py:158`).
  - Switch to `go.Scattergl` above 500 points (imaging tracks) *(uupm: <500 SVG, 500–5000 canvas)*.
  - A segmented "Map | Bars" toggle keeps the old grouped bars available.
- **Single-cell metrics:** three metric cards in the §5.5 style. "% of cells expressing" becomes horizontal bars sorted descending, with value labels.
- **Owner:** T-2.8 (table and map logic), A-2.8 (card shells and filter-pill styling).

### 5.11 Biomarkers & pathways (`1101–1224`)
- **Suite cards:**
  - Each suite is one card. The header holds a Lucide icon (unique per suite, no emoji), the suite name, "vs {cell line} baseline", and a **summary chip** ("2 flagged").
  - Each row is 48 px, with **no translateY on hover**, only a background tint:
    - alias at 15/600, with the HGNC symbol in mono 12 `--sg-text-muted`;
    - an **inline z mini-bar** (−4…+4 track, centre line, dot);
    - the text "log2 8.12 · z +1.40";
    - a status badge with arrow icon and text.
  - The explainer (`GENE_INFO[...][2]`) is **no longer truncated**. It sits in a native `<details>` disclosure per row along with compartment and baseline median ± SD. **[VERIFY]** that `<details>` survives `st.markdown(unsafe_allow_html=True)` in 1.68; if not, use one `st.expander` per suite.
  - A **marker search** input filters the rows. **[PROPOSED]**
- **Expression vs control:** keep the chart (it is correct). Colour bars by alert level, label z at the bar end, and add category separators. Keep the "Core markers only" toggle. **[EXISTING]**
- **Pathway view:** the default is grouped **bullet bars** (pathway index, reference 50) for the active sample plus up to 3 overlays. The radar stays behind a "Shape view" toggle, because 3 axes is below the 5–8 axes a radar needs *(uupm)*. Overlays keep `max_selections=3`, **[EXISTING]**, and get distinct **dash styles** as well as colours.
- **Owner:** A-2.9 (suite card HTML/CSS), T-2.9 (charts).

### 5.12 Explainability expander (`1226–1247`)
- Driver contributions become a **waterfall** (`go.Waterfall`): the top 10 |contribution| markers plus "Other", rising and falling from a baseline logit. Signed values are labelled, with ▲/▼ text and colour *(uupm: waterfall, signed values and icons, not red/green alone)*. The caption says "logit contributions under the mock heuristic". These are the exact numbers from `P.driver_contributions`, re-plotted.
- **Heatmap:**
  - a colour-blind-safe diverging scale (`#2166AC → #F7F7F7 → #B2182B`);
  - a colour bar titled "z-score";
  - **cell text values** when cells ≤ 300;
  - an outline shape around the active sample's column.
- Every chart in this expander gets a "View data" toggle showing the underlying table, which is the accessibility fallback *(uupm)*.
- Optional, Phase 4: a **Sankey** (`go.Sankey`, built into Plotly) of marker → `GENE_CATEGORY` → risk contribution. It aggregates existing contribution values and nothing more.
- **Owner:** T-4.2.

### 5.13 Optimisation (`1249–1310`)
- Remove the petal chart, because it duplicates the recommendations. Use instead:
  - a headline "−{total_gain} pts potential risk reduction" with "{tumor}% → {opt_tumor}%";
  - a **ranked lever list**, one row per lever: icon, name, share of gain, a horizontal gain bar, and "−x pts". Each row expands to show its genes and action (from `plan`);
  - a **dumbbell** "current → optimised" for Tumorigenicity and Longevity.
- **Always-visible caveat:** "Counterfactual under the mock heuristic: each lever's markers set to reference (z = 0). Not a treatment prediction." When the trained engine is active, an extra notice explains D12.
- Optional Phase 4 **[PROPOSED]**: lever toggles (multi pills) that recompute a custom what-if by calling the *existing public* `P.mock_scores` on a copied z-series in the UI. This makes no predictor change. Do it only if the owner approves (§11).
- **Owner:** A-2.10 (lever rows), T-2.10 (dumbbell, caveat logic).

### 5.14 Report, verification and export (`1312–1383`)
- The card has a QR on the left. On the right, a **report preview** is visible by default as a scaled card summary (sample, decision, three results), with "Open full report" as the expander. Export is a button group with icons: CSV, JSON, QR PNG, and **Printable** (primary). Labels move from emoji to `icon=":material/download:"`.
- **[FIX D4]** Report row "Proliferation / Growth": the reference becomes "—" and the flag becomes "Info".
- **[FIX D15]** "Transplant decision" becomes "QC decision (research use)" everywhere in the UI. The JSON keys are unchanged.
- The printable HTML keeps embedding `CSS`, so it must embed the **new** stylesheet. T-1.3 exposes `ui.theme_css.css_bundle()` for that.
- **Owner:** A-2.11 (report card visuals), T-2.11 (report text fixes, export wiring).

### 5.15 Empty, loading and error states
- **Empty state [EXISTING → restyle]:** three start cards (Normal iPSC demo, CSC demo, Fetch GSE75748), each with an icon, a one-line description and a button, plus an upload dropzone hint.
- **Analysis skeleton [PROPOSED]:** before `run_analysis`, put `ph = st.empty()`, render a hero-shaped skeleton (shimmer 1.2 s, aria-busy), and call `ph.empty()` afterwards. The cache usually makes this instant. The skeleton must not flash for very short waits: show it through a CSS `animation-delay: 300ms` on its opacity.
- **GEO fetch [PROPOSED]:** replace `st.progress` with `st.status("Fetching GSE…", expanded=True)`. It writes the existing progress-callback messages as steps, and when finished becomes `state="complete"` or `"error"`. The first download takes up to 3 minutes (README), so step text matters.
- **Errors:** keep the `st.error` text and add a "What to check" list based on the existing parser messages.
- **Owner:** A-2.12 (visuals), T-2.12 (wiring).

---

## 6. Design system

### 6.1 Tokens live in one place
`ui/tokens.py` holds a Python dict that is the single source of truth. It emits:
1. a CSS `:root{--sg-*}` block;
2. `.streamlit/config.toml` values, mirrored by hand and checked by a test;
3. Plotly constants for `ui/charts.py`.

No component may contain a raw hex value (enforced by T-5.1's grep test).

### 6.2 Colour

| Token | Value | Use | Contrast on white (approx.) |
|---|---|---|---|
| `--sg-ink` | `#1B2149` | headings, key numbers (existing NAVY) | 15+:1 |
| `--sg-text` | `#111827` | body | 17:1 |
| `--sg-text-2` | `#374151` | secondary body | 10:1 |
| `--sg-text-muted` | `#5B6475` | labels, captions, axis ticks (**replaces `#9CA3AF` for text**) | about 6:1 |
| `--sg-text-faint` | `#9CA3AF` | **non-text only** (dividers, disabled icons) | 2.5:1 |
| `--sg-bg` | `#F7F8FB` | page canvas (a very light cool grey, so white cards separate from it) | — |
| `--sg-surface` | `#FFFFFF` | cards | — |
| `--sg-surface-2` | `#F3F5F9` | tab track, hover rows | — |
| `--sg-surface-3` | `#E9EDF4` | pressed, skeleton base | — |
| `--sg-border` | `#E4E8EF` | hairlines (slightly stronger than today's `#ECEFF5`) | — |
| `--sg-border-strong` | `#CBD3DF` | inputs, focus-adjacent | — |
| `--sg-brand` | `#7C3AED` | selection, primary action, active series | 5.7:1 |
| `--sg-brand-700` | `#6D28D9` | brand text on tints | 7:1 |
| `--sg-brand-50` | `#F5F1FF` | selected tile bg | — |
| `--sg-focus` | `#4F46E5` | 3 px focus ring, 2 px offset (keep the existing pattern) | — |
| `--sg-safe-600` / `-700` / `-50` | `#059669` / `#047857` / `#ECFDF5` | fill / **text** / bg | 700: about 5.5:1 |
| `--sg-caution-600` / `-700` / `-50` | `#D97706` / `#B45309` / `#FFFBEB` | fill / **text** / bg | 700: about 5:1 |
| `--sg-risk-600` / `-700` / `-50` | `#E11D48` / `#BE123C` / `#FFF1F2` | fill / **text** / bg | 700: about 6:1 |
| `--sg-neutral-700` / `-50` | `#4B5563` / `#F3F4F6` | missing / NA | — |
| `--sg-logo` | `#EA580C` | logo only | — |
| `--sg-z-neg` / `--sg-z-mid` / `--sg-z-pos` | `#2166AC` / `#F7F7F7` / `#B2182B` | diverging z scales | — |
| Series (overlays) | `#7C3AED` (active), `#475569` (solid), `#0E9F7E` (dash), `#B45309` (dot) | comparison lines | each also gets a dash style |
| Identity tints (tiles only) | today's 7 pastel hues as 32 px icon-chip backgrounds | identity, never status | — |

The contrast figures are approximate. **T-1.1 adds `tests/test_ui_tokens.py`**, which computes WCAG ratios for every text/background pair in the token map and fails below 4.5:1 (3:1 for ≥24 px or bold ≥18.66 px).

### 6.3 Typography
*(uupm typography "Dashboard Data": mono for data, sans for labels. Keep Inter for identity; add a mono.)*
- **Sans:** Inter 400/500/600/700 (existing). Use `font-feature-settings: "tnum" 1, "cv11" 1` for numbers and `ss01` off.
- **Mono:** **JetBrains Mono** 400/500 for gene symbols, sample IDs, MD5s, accession IDs and eyebrows (an *adm* Vercel "mono eyebrow" pattern). Set `font-variant-ligatures: none`.
- **Loading:** self-host both as WOFF2 under `static/fonts/`. Enable `[server] enableStaticServing = true` and declare `[[theme.fontFaces]]` in `.streamlit/config.toml` (confirmed in Streamlit's config, `config.py:2332–2359`). This removes the per-rerun Google `@import`, which blocks rendering and reaches out to Google. **[VERIFY]** the exact `fontFaces` keys against `config.py`.

| Role | Size / weight / line-height | Tracking | Use |
|---|---|---|---|
| display | 36 / 700 / 1.1 | −0.02em | decision word |
| h1 | 24 / 700 / 1.2 | −0.02em | app title |
| h2 | 18 / 600 / 1.3 | −0.01em | section and card group titles |
| h3 | 15 / 600 / 1.35 | 0 | card titles |
| metric-xl | 32 / 700 / 1.1 tabular | −0.02em | metric values (28 on mobile) |
| body | 15 / 400 / 1.55 | 0 | text |
| body-sm | 13 / 500 / 1.45 | 0 | secondary, table cells |
| eyebrow | 12 / 600 / 1.3, uppercase, mono | +0.06em | labels |
| caption | 12 / 500 / 1.4 | 0 | chart notes. **12 px is the floor** |

### 6.4 Space, radius, elevation, layout
- **Spacing** (4 px base, density 7 per *uupm*): 4, 8, 12, 16, 20, 24, 32, 48. Card padding is 20 (16 on mobile). Gap between cards is 16, and 32 between sections.
- **Radius:** 6 (chips inside cards), 10 (buttons, inputs), 14 (cards, reduced from 16 for a crisper feel), 999 (pills).
- **Elevation** (navy-tinted, *adm* Stripe):
  - e0: border only.
  - e1: `0 1px 2px rgba(27,33,73,.06), 0 1px 1px rgba(27,33,73,.04)`.
  - e2: `0 8px 24px rgba(27,33,73,.08), 0 2px 6px rgba(27,33,73,.04)` (hover, popovers).
  - e3: `0 16px 48px rgba(27,33,73,.12)` (dialogs).
- **Grid:** container max-width 1360 px (from 1260). The hero uses a 12-column mental grid (5/7). Tabs content is 7/5 or 6/6.

### 6.5 Plotly chart theme (`ui/charts.py: base_layout`)
- Font is Inter 12 in `--sg-text-2`. Ticks are 11 px in `--sg-text-muted`, a fix for today's `#9CA3AF`.
- Gridlines are `#EEF1F5` and the zero line is `--sg-border-strong`.
- The hover label keeps the navy background with white Inter 12 text, plus `hoverlabel.align="left"` and richer `hovertemplate`s.
- Modebar is shown on hover and limited to `toImage` with `toImageButtonOptions={"format":"svg","filename":...}`, which gives **publication-quality SVG export**. **[PROPOSED]**
- Margins come from tokens. Height presets are S 180, M 280 and L 360, and a chart's height depends on its row count.

### 6.6 Icons
- **Widgets** (buttons, popovers, tabs, toasts) use Streamlit's built-in Material Symbols (`icon=":material/…:"` or the `:material/name:` shortcode in labels). This adds no dependency.
- **HTML snippets** use about 20 inline SVG paths copied from **Lucide** (ISC licence) into `ui/icons.py`, at a 1.75 stroke on a 24 grid with `aria-hidden="true"` and adjacent text. The needed set: check-circle, alert-triangle, octagon-x, dna, microscope, flask, layers, activity, git-branch, shield, zap, timer, search, download, qr-code, info, chevrons, upload, cloud-download, sliders.
- Emoji are removed everywhere except the `page_icon` (or replace that with the logo SVG through `st.set_page_config(page_icon=...)`).

---

## 7. Animation and interaction specification

### 7.1 Principles
*(uupm: context-aware timing, motion conveys meaning, exit faster than enter, no infinite decorative loops, respect reduced motion)*

- Streamlit **reruns the script on every interaction**, and CSS entrance animations replay on every rerun. **Rule: no load/entrance animation on elements that re-render on each rerun.** Animations go only on: hover, focus, or press; explicit state *changes* detected in JS components (which compare against the previous value); and loading states.
- The existing global reduced-motion rule (`app.py:214–216`) is **kept**. JS modules also check `matchMedia('(prefers-reduced-motion: reduce)')` and jump to final values.

### 7.2 Timing tokens
| Token | Duration | Easing | Use |
|---|---|---|---|
| `--sg-dur-1` | 120 ms | `cubic-bezier(.2,0,0,1)` | hover colour, bg |
| `--sg-dur-2` | 180 ms | same | elevation, ring, press |
| `--sg-dur-3` | 240 ms | `cubic-bezier(.2,.8,.2,1)` | panel fade, tab indicator |
| `--sg-dur-4` | 600 ms | `cubic-bezier(.16,1,.3,1)` | number count, glyph tween |
| `--sg-dur-5` | 1200 ms | linear | one-shot border sweep |

### 7.3 Where each technique is applied (and where it is not)

| Technique | Apply to | Do NOT apply to | Implementation |
|---|---|---|---|
| Hover effects | tiles, header buttons, metric cards (shadow e1→e2), marker rows (bg tint), lever rows, export buttons | chart areas, tables (they have their own hover) | CSS |
| Spotlight hover (React Bits *SpotlightCard*) | setup tiles only (Phase 3) | metric cards, tables | `sg_choice_group`, `pointermove` → CSS vars |
| Animated border (React Bits *StarBorder*) | Decision Hero, **once** per decision change; GEO Fetch button while fetching (a loading indicator) | anything permanent | `@property --sg-angle` conic gradient, 1 iteration |
| Number counters (React Bits *Count Up*) | four hero metric values; optimisation headline | table cells, chart labels, report | `sg_count` component (§12.4) |
| Progressive chart rendering | none by default. Plotly figures are replaced on each rerun, so the existing `layout.transition` does not tween across reruns **[VERIFY]**. Use a 200 ms container fade instead | — | CSS `.stPlotlyChart{animation: sg-fade 200ms}`, but only on tab-panel open, never on every rerun |
| Interactive tooltips | every chart (rich `hovertemplate`), driver chips, heuristic pills, cell-glyph arms, coverage meter | — | Plotly hover; `help=` on widgets; a CSS tooltip on focusable `<span tabindex=0 aria-describedby>` |
| Expandable panels | marker row details, lever details, "What happens to missing markers", full report, explainability | the decision and metric cards (always visible) | `<details>`, `st.expander` |
| Animated tabs | the tab bar: native sliding indicator (D13) plus panel fade | — | CSS on `.react-aria-SelectionIndicator` |
| Loading skeletons | the hero during uncached analysis, with a 300 ms delay | instant cached reruns | CSS shimmer, `aria-busy` |
| Toasts | demo reload, GEO success, export done | errors (use inline) | `st.toast` |
| Glass | sticky header only | cards, charts, tables | `backdrop-filter` |
| Gradients | brand mark, cell glyph, primary button (subtle `#7C3AED → #6D28D9`) | data surfaces, status | CSS |
| 3-D | cell-glyph *shading* only (radial gradients) | — | SVG |

React Bits effects reviewed and **rejected** as noise for a QC instrument: Particles, Aurora, Iridescence, Threads, Beams, Grid Distortion, Click Spark, Decrypted Text, Glitch Text, Magnet, Dock, Tilted Card. Shiny Text and Gradient Text are allowed only for the brand word in the empty state, if at all.

---

## 8. Functionality improvements and research features

All of these are UI-only and use data the app already computes (§2.3). They are ranked by value.

| # | Feature | Type | Value | Data source | Phase |
|---|---|---|---|---|---|
| F1 | One `active_sample` synced across the selector, pills, table and risk map | [PROPOSED] | Core loop speed | session state | 2 |
| F2 | Context chips for passage, threshold and engine | [PROPOSED] | Transparency of what changes scores | session state | 2 |
| F3 | **Provenance & methods panel**: source, GEO title/summary/link/note/files, normalisation (`out["transform"]`), matrix shape, reference dataset, engine, thresholds, MD5, plus a "Copy methods text" block | [PROPOSED] | Reproducibility and paper writing | `geo`, `out`, `P.CELL_TYPES` | 4 |
| F4 | Deep links: section and sample in `st.query_params` | [PROPOSED] | Share an exact view with a colleague | session state | 4 |
| F5 | SVG export on every chart | [PROPOSED] | Figures for reports and papers | Plotly config | 1 |
| F6 | **Compare drawer**: choose 2 samples to get a per-marker z dumbbell and pathway differences | [PROPOSED] | Research comparison | `out["z"]`, `res.pathways` | 4 |
| F7 | Decision filter and search on the ranking table | [PROPOSED] | Large tracking files | `rank_df` | 2 |
| F8 | Marker search in biomarkers | [PROPOSED] | Find a gene fast | `gm` | 2 |
| F9 | "View data" table under each chart | [PROPOSED] | Accessibility and exact values | figure data | 4 |
| F10 | Flag count at the current |z| threshold, shown in the threshold chip | [PROPOSED] | Sensitivity awareness | `z_series`, `z_thr` | 2 |
| F11 | Custom lever what-if (§5.13) | [PROPOSED, needs owner OK] | Exploration | `P.mock_scores` | 4 |

Explicitly **not proposed**: any new scoring, statistics, p-values or "AI confidence" numbers; any claim of clinical validity; new data sources.

---

## 9. Technology evaluation (existing stack first)

| Option | Fit with Streamlit 1.68 | Value for Stemgerm | Verdict |
|---|---|---|---|
| **Streamlit built-ins** (tabs lazy and key, dataframe and plotly `on_select`, `pinned`, pills, segmented_control, status, toast, Material icons, `fontFaces`) | Native | High: most of the redesign needs nothing else | **Use** |
| **`st.components.v2`** (inline HTML/CSS/JS, shadow-DOM style isolation, `setStateValue`/`setTriggerValue`) | Native in 1.68 | Counters, choice group, cell glyph | **Use** for 4 small modules |
| **Plotly 7.2** (existing): Bar, Scatter/Scattergl, Heatmap, Waterfall, Sankey, shapes, Indicator | Native | Covers every chart in this plan | **Keep and extend** |
| Apache ECharts | Needs the `streamlit-echarts` pip dependency, or a hand-built component | Nicer default animation, but duplicates Plotly | **Reject** (unnecessary dependency) |
| D3.js | Only inside a custom component | Plotly already covers it | **Reject** |
| Cytoscape.js | Only inside a custom component | A marker-pathway network has 29 nodes, which Plotly Sankey handles | **Reject**, revisit if a real interaction network is added |
| TanStack Table | React only | `st.dataframe` already virtualises, sorts, pins and selects | **Reject** |
| Motion / Framer Motion | React only | — | **Reject** under Path A; available under Path B |
| React Bits | React only (source is portable) | Effects are portable as CSS/JS | **Port 3 effects** (SpotlightCard, StarBorder, Count Up) with credit in code comments; MIT + Commons Clause allows this |
| GSAP | Vanilla, would work in a v2 module | CSS and the Web Animations API cover every spec in §7 | **Not needed** |
| Rive | Needs a runtime and authored `.riv` assets | No data-driven need | **Reject** |
| Three.js / React Three Fiber | WebGL in a component | No 3-D data; accessibility and performance cost | **Reject** (SVG glyph instead) |
| Altair / pydeck (bundled) | Native | Not needed | Leave unused |
| Streamlit `AppTest` (`streamlit.testing.v1`) | Native | UI smoke tests | **Use** for tests |
| Playwright (already in the venv: `playwright` dist-info) | Dev tool | Screenshot baselines and visual regression | **Use** for QA only; no runtime dependency |

**Net result: zero new runtime dependencies.** The only new assets are two self-hosted font families.

---

## 10. Responsive strategy (desktop-first)

| Breakpoint | Layout |
|---|---|
| **≥1440** (desktop) | Max-width 1360. Header one row. Setup 4\|3 in one row. Hero 5/7 with the glyph in the verdict column. Evidence row 7/5. Tabs content in two columns |
| **1024–1439** (laptop) | Same structure. The glyph shrinks to 200 px and the metric grid stays 2×2 |
| **768–1023** (tablet) | Header: chips wrap to a second row. Setup in two rows. The hero stacks (verdict, then a 2×2 grid). The evidence row stacks. Tables and charts go full width. Tab labels keep their icons and text |
| **<768** (mobile) | Header: title and three labelled icon buttons, with chips in a "Context" popover. Setup: 2×2 and 3-up compact. Sample row: selector and prev/next buttons. Hero: verdict, then 2×2 cards with 28 px values; the glyph is hidden below 480. Tabs scroll horizontally only if the labels overflow (icon-only below 400). Charts: L 360 becomes M 280, and legends move below. Heatmap: horizontal scroll inside its card (an accepted exception for dense matrices). Table: Sample is pinned |

Rules:
- Streamlit stacks columns below about 640 px. Where 2-up is wanted on mobile, override with keyed container CSS.
- Touch targets are ≥44 px, with ≥8 px gaps *(uupm)*.
- Never set fixed px widths on containers. The page must not scroll horizontally.
- Test widths: 1440, 1280, 1024, 834, 768, 414, 375, 360.

---

## 11. Accessibility, performance, reuse and complexity

- **Accessibility:**
  - token contrast test (T-1.1);
  - status always shown as colour, icon and text;
  - focus rings kept (`app.py:162–165, 203`) and extended to all custom controls;
  - radiogroup semantics for setup (Phase 3);
  - visible labels on every input;
  - charts get `View data` tables and one-line text summaries ("Highest pathway: MYC targets 71/100");
  - reduced motion respected in CSS and JS;
  - 12 px text floor.
- **Performance:**
  - lazy tabs (§5.9) cut figure builds per rerun from about 10 to about 4;
  - remove the Google font `@import`;
  - keep the CSS injected once per run as one `<style>` block (no per-component style tags);
  - Scattergl above 500 points;
  - heatmap text only at ≤300 cells;
  - components-v2 modules are registered **once at module import** (not per call), as the API docs warn.
- **Reuse:** every visual is a pure function `render_x(vm) -> None` or `html_x(vm) -> str` in `ui/components/` that takes **view-model dataclasses** (§12.3), never `st.session_state` directly.
- **Owner decisions needed:** F11 (custom what-if), F4 (deep links change URLs), and the hiding of the cell glyph on small phones.

---

## 12. Target architecture and shared contracts (frozen in Phase 0)

### 12.1 File layout (new files are marked +)
```
app.py                      # orchestration only: state → analysis → view models → render calls
predictor.py                # UNCHANGED
ui/ +
  __init__.py
  tokens.py                 # T  colour/type/space/motion tokens (dict) + css_vars()
  theme_css.py              # T  css_bundle(): base.css + components.css + tokens; inject_css()
  css/base.css              # T  Streamlit overrides: layout, tabs, buttons, inputs, popovers, dataframe
  css/components.css        # A  .sgc-* classes for HTML components
  icons.py                  # A  icon(name, size=16, label=None) -> str  (Lucide paths)
  viewmodel.py              # T  dataclasses below + build_* functions from existing values
  state.py                  # T  session keys, callbacks, active_sample sync, query params
  charts.py                 # T  all Plotly builders + base_layout + PLOTLY_CONFIG
  components/ +
    header.py               # A  render_header(HeaderVM, actions: Callable)  (popover bodies via callback)
    setup.py                # A  render_setup(SetupVM, on_cell_type, on_assay)
    sample_bar.py           # A  render_sample_bar(SampleBarVM)  (markup) ; T wires callbacks
    hero.py                 # A  render_hero(HeroVM)
    cards.py                # A  metric_card_html(MetricVM), badge(), chip(), callout()
    markers.py              # A  render_marker_suites(list[SuiteVM])
    levers.py               # A  render_levers(list[LeverVM])
    report.py               # A  report_html(ReportVM) -> str   (also used by printable export)
    states.py               # A  empty_state(), skeleton(), coverage_meter(CoverageVM)
  web/ +                    # A  components-v2 modules (plain JS/CSS strings)
    count.py                #    sg_count(value, fmt, key)
    choice_group.py         #    sg_choice_group(options, value, key) -> str
    cell_glyph.py           #    sg_cell_glyph(GlyphVM, key)
static/fonts/ +             # T  Inter + JetBrains Mono woff2
tests/test_predictor.py     # UNCHANGED
tests/test_ui_tokens.py +   # T  contrast + no-raw-hex checks
tests/test_ui_app.py +      # T  AppTest smoke tests (all cell types × assays × demo data)
tests/visual/ +             # A  Playwright screenshot scripts + baselines
AGENT_SYNC.md +             # both: contract change log & handoffs (§13.4)
```

### 12.2 CSS ownership contract
- `base.css` (T) styles **Streamlit internals only**: `[data-testid=…]`, `.st-key-*`, tabs and dataframe.
- `components.css` (A) styles **only `.sgc-*` classes** that A's HTML emits.
- Neither file may use the other's selectors. Both use only `var(--sg-*)` tokens; raw hex appears only in `tokens.py`.
- Keyed-container class names, which are the bridge between the two, are fixed in §12.5.

### 12.3 View-model contracts (`ui/viewmodel.py`, T writes, A consumes)
```python
from dataclasses import dataclass, field
from typing import Literal, Optional
Band = Literal["safe", "caution", "risk", "neutral"]

@dataclass(frozen=True)
class Chip:            label: str; value: str; tone: Band = "neutral"; mono: bool = False; tooltip: str = ""
@dataclass(frozen=True)
class HeaderVM:        title: str; subtitle: str; chips: list[Chip]; settings_modified: bool
@dataclass(frozen=True)
class Option:          key: str; title: str; subtitle: str; icon: str; hue: str; selected: bool; badge: str = ""; disabled_hint: str = ""
@dataclass(frozen=True)
class SetupVM:         cell_lines: list[Option]; assays: list[Option]
@dataclass(frozen=True)
class SampleOption:    name: str; rank: int; decision: str; risk: float; band: Band
@dataclass(frozen=True)
class SampleBarVM:     options: list[SampleOption]; active: str; show_strip: bool
@dataclass(frozen=True)
class MetricVM:        key: str; label: str; value: float; unit: str; fmt: str; delta_text: str; delta_tone: Band; tag: str = ""; tooltip: str = ""; bullet: Optional[tuple[float, list[float]]] = None  # (value, thresholds)
@dataclass(frozen=True)
class DriverChip:      gene: str; label: str; z: float; tone: Band; tooltip: str
@dataclass(frozen=True)
class BandScaleVM:     value: float; others: list[float]; thresholds: tuple[float, float] = (35.0, 65.0)
@dataclass(frozen=True)
class GlyphVM:         band: Band; pathways: dict[str, float]; imaging: Optional[dict[str, float]] = None
@dataclass(frozen=True)
class HeroVM:          sample: str; decision: Literal["Advance", "Review", "Exclude"]; band: Band; band_label: str; rank: int; n: int; risk: float; band_scale: BandScaleVM; metrics: list[MetricVM]; drivers: list[DriverChip]; reference_note: str; glyph: GlyphVM; decision_changed: bool
@dataclass(frozen=True)
class CoverageVM:      present: int; total: int; level: str; missing_labels: list[str]; is_imaging: bool
@dataclass(frozen=True)
class MarkerRowVM:     key: str; title: str; symbol: str; desc: str; value_text: str; z: Optional[float]; status: str; tone: Band; compartment: str; baseline_text: str
@dataclass(frozen=True)
class SuiteVM:         name: str; icon: str; baseline_label: str; flagged: int; rows: list[MarkerRowVM]
@dataclass(frozen=True)
class LeverVM:         name: str; icon: str; genes: str; action: str; gain: float; share: float
@dataclass(frozen=True)
class ReportVM:        # all fields currently interpolated in app.py:1341–1365, as plain values
    report_id: str; sample: str; cell_line: str; assay: str; source: str; passage_text: str; generated: str
    prolif: float; risk: float; band_label: str; band: Band; longevity: float
    marker_rows: list[MarkerRowVM]; missing: list[str]; runtime: str; md5: str; qr_b64: str; barcode_uri: Optional[str]; is_imaging: bool
```
**Rule:** view models contain display-ready values only. All numbers are computed in `viewmodel.py` from the *existing* `app.py` expressions, moved and not changed. Components never import `predictor`.

### 12.4 Components-v2 module contract (A writes, T calls)
```python
# ui/web/count.py  (registered once at import)
import streamlit as st
_COUNT = st.components.v2.component(
    "stemgerm.count",
    html="<span class='v' aria-live='polite'></span>",
    css=".v{font:700 var(--size,32px)/1.1 Inter,system-ui;font-variant-numeric:tabular-nums;color:var(--ink,#1B2149)}",
    js="""
export default function({ data, parentElement }) {
  const el = parentElement.querySelector('.v');
  const to = Number(data.value), dec = data.decimals ?? 1, unit = data.unit ?? '';
  const from = Number(el.dataset.v ?? to);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fmt = v => v.toFixed(dec) + unit;
  if (reduce || from === to) { el.textContent = fmt(to); el.dataset.v = to; return; }
  const t0 = performance.now(), d = 600, ease = x => 1 - Math.pow(1 - x, 4);
  const step = now => { const p = Math.min((now - t0) / d, 1);
    el.textContent = fmt(from + (to - from) * ease(p)); if (p < 1) requestAnimationFrame(step); else el.dataset.v = to; };
  requestAnimationFrame(step);
}""",
)
def sg_count(value: float, *, decimals: int = 1, unit: str = "%", key: str):
    return _COUNT(data={"value": value, "decimals": decimals, "unit": unit}, key=key)
```
**[VERIFY]** in spike T-0.3:
1. Does the DOM node persist across reruns for the same `key`? `el.dataset.v` relies on it. If it does not, T passes `prev` in `data` from session state.
2. Can a v2 component be placed *inside* an HTML card? It cannot be nested inside `st.markdown` HTML. The hero must therefore be built as `st.container` blocks with HTML fragments around the components. A designs the hero as **slots** (`hero_top_html`, then the metric value slot as a component, then `metric_footer_html`).

The same pattern applies to `sg_choice_group` (returns the selected key through `setStateValue("value", key)`) and `sg_cell_glyph` (display only).

### 12.5 Keyed container names (stable CSS hooks)
`sg_topbar`, `sg_context`, `sg_setup`, `tile_<key>` / `tile_active_<key>` (existing, kept), `sg_samplebar`, `sg_hero`, `sg_hero_verdict`, `sg_hero_metrics`, `sg_evidence`, `section` (tabs key), `sg_rank`, `sg_map`, `sg_suites`, `sg_explain`, `sg_opt`, `sg_report`, `sgcard_*` (existing pattern; replace the global counter with explicit keys for stable CSS).

### 12.6 Session-state keys (T owns `ui/state.py`)
Existing keys are unchanged: `cell_type`, `assay`, `csv_bytes`, `source`, `data_kind`, `geo`, `geo_error`, `geo_input`, `upload_v`, `fetch_now`, `passage`, `z_thr`, `runtime_choice`, `model_path_input`.
New keys: `active_sample`, `section`, `prev_decision` (for the one-shot border), `rank_filter`, `marker_query`, `chart_view_map` (Map/Bars), `pathway_view` (Bullets/Radar), `compare_pair`.

---

## 13. Two-agent execution plan

### 13.1 Roles

| | **Terminal Agent (T)** | **Antigravity Agent (A)** |
|---|---|---|
| Strength used | Python, refactoring, state, Plotly, tests, git integration | Visual and HTML/CSS/JS craft, with Antigravity's built-in browser for live visual checks |
| Owns files | `app.py`, `ui/tokens.py`, `ui/theme_css.py`, `ui/css/base.css`, `ui/viewmodel.py`, `ui/state.py`, `ui/charts.py`, `.streamlit/config.toml`, `static/fonts/`, `tests/test_ui_*.py`, `README.md` (final) | `ui/css/components.css`, `ui/icons.py`, `ui/components/*`, `ui/web/*`, `tests/visual/*` |
| Never edits | A's files | T's files, `predictor.py`, `tests/test_predictor.py` |
| Both | append-only entries in `AGENT_SYNC.md` | same |

### 13.2 Branching and merge protocol
- Phase 0 happens on `revamp/base` (T only). It is merged to `revamp/integration` and tagged `contracts-v1`.
- T works on `revamp/t-*` and A on `revamp/a-*`, both branched from `contracts-v1`. Use separate git worktrees (`git worktree add ../sg-a revamp/a-phase1`).
- **T integrates.** At each phase gate, T merges A's branch and then T's branch into `revamp/integration`, runs all tests, and records the result in `AGENT_SYNC.md`.
- **Contract change:** the requesting agent appends a `CR-n` entry (field, reason). T applies it in `viewmodel.py` / `state.py` and bumps the tag (`contracts-v2`). A rebases. Neither agent edits the other's files to "fix it quickly".
- A works against **fixture view models** (`ui/components/_fixtures.py`, A-owned): hand-built `HeroVM` and similar for the four demo cell types (safe, caution and risk cases). A can therefore build and screenshot every component in a scratch page (`ui/components/_gallery.py`, run with `streamlit run ui/components/_gallery.py`) without waiting for T's wiring.

### 13.3 Task board

**Phase 0: foundations (T alone; A starts A-0.x in parallel on fixtures)**

| ID | Owner | Task | Done when | Blocks |
|---|---|---|---|---|
| T-0.1 | T | Create the `ui/` package skeleton. Move `CSS` into `ui/css/base.css` verbatim, and move `badge`, `band_color`, `base_layout`, `card`, `cell_sphere_svg` and the chart builders into their target modules **without behaviour change** | The app renders identically, and `pytest tests/test_predictor.py` passes | all |
| T-0.2 | T | Write `ui/viewmodel.py` (§12.3) and `ui/state.py` (§12.6), with `build_*` functions that use today's `app.py` expressions | Unit tests build every VM from demo data for 4 cell types × 3 assays | A-2.x wiring |
| T-0.3 | T | **API spike** (throwaway script) to confirm the §12.4 [VERIFY] items, `st.tabs(on_change="rerun", key, .open, bind)`, `popover(icon=)`, `fontFaces` keys, sticky header, `<details>` in markdown, and dataframe/plotly `on_select` | Results recorded in `AGENT_SYNC.md` | 5.9, 5.1, 5.11 |
| T-0.4 | T | Run the app under Linux/WSL with the existing venv. Capture Playwright baselines at 1440/1024/768/390 for 3 states (normal demo, CSC demo, imaging demo) into `tests/visual/baseline/` | PNGs committed, and they replace §3 as the visual reference | visual QA |
| T-0.5 | T | Freeze contracts: tag `contracts-v1` | Tag exists | phase 1 |
| A-0.1 | A | `ui/icons.py` (about 20 Lucide icons), plus `_fixtures.py` and `_gallery.py` scaffolding | The gallery renders icons | A-2.x |
| A-0.2 | A | Read §4–§7 and write a `components.css` skeleton with `.sgc-card`, `.sgc-chip`, `.sgc-badge`, `.sgc-eyebrow` using `var(--sg-*)` | Gallery shows the primitives | A-2.x |

**Phase 1: design-system quick wins (parallel)**

| ID | Owner | Task | Done when |
|---|---|---|---|
| T-1.1 | T | `ui/tokens.py` (§6.2–6.4, §7.2) plus `tests/test_ui_tokens.py` (contrast ≥4.5:1, no raw hex outside `tokens.py`) | Tests green |
| T-1.2 | T | Self-hosted fonts, `config.toml` theme (primaryColor `#7C3AED`, bg `#F7F8FB`, border `#E4E8EF`, font Inter), remove the Google `@import` | Fonts load offline |
| T-1.3 | T | Rewrite `base.css` against tokens. Covers: tabs (§5.9, re-enable the indicator), buttons, popovers, inputs, dataframe, removing the nav entrance animation, the 12 px floor. `css_bundle()` is used by the printable report too | Visual check against the baseline |
| T-1.4 | T | `charts.py: base_layout` theme (§6.5) and SVG export config (F5) | All existing charts restyled |
| T-1.5 | T | Copy fixes: D5 "pts", D15 wording, D4 report proliferation row, "Marker coverage" | AppTest asserts the strings |
| A-1.1 | A | Phase-1 restyle of tiles via `st-key-tile_*` (§5.2 look, label text with ✓ Selected) | Gallery and live check |
| A-1.2 | A | Replace emoji with Material shortcodes in **A-owned** markup. Give T the label/icon list for widget labels (T applies it in `app.py`) | No emoji remain except `page_icon` |
| **Gate 1** | T | Merge; all tests pass; screenshots at 4 widths; owner review | — |

**Phase 2: layout and component redesign (parallel, biggest phase)**

| ID | Owner | Task |
|---|---|---|
| A-2.1 / T-2.1 | A / T | Header and context chips (§5.1). A: `render_header`. T: `HeaderVM`, popover bodies passed as a callback, sticky CSS in `base.css` |
| A-2.2 | A | Setup card markup and CSS, group labels, badges (§5.2) |
| T-2.2 | T | Sample selection state: `format_func`, prev/next, pills sync, `active_sample` (§5.3, F1) |
| A-2.4 / T-2.4 | A / T | Coverage meter and missing callout (§5.4) |
| A-2.5 / T-2.5 | A / T | Decision Hero with band scale, metric cards and driver chips (§5.5), static numbers for now |
| T-2.6 | T | Pathway bullets, deviation lollipop, longevity bars/bullet (§5.6–5.7, D2/D3) |
| A-2.6 / T-2.7 | A / T | Tab styling / lazy tabs, `section` key, chip-to-tab jump (§5.9) |
| T-2.8 / A-2.8 | T / A | Ranking selection, filters, risk map / card shells, filter pill styles (§5.10, F7) |
| A-2.9 / T-2.9 | A / T | Marker suite rows, details, search (F8) / expression and pathway charts (§5.11) |
| A-2.10 / T-2.10 | A / T | Lever rows / dumbbell and engine caveat (§5.13, D12) |
| A-2.11 / T-2.11 | A / T | Report card and `report_html` / export wiring, printable CSS (§5.14) |
| A-2.12 / T-2.12 | A / T | Empty state and skeleton visuals / skeleton placement and `st.status` GEO (§5.15) |
| **Gate 2** | T | Merge; AppTest matrix (4 cell types × 3 assays × demo, plus GEO-mock data loaded from a fixture CSV) passes; Playwright screenshots; keyboard-only walkthrough by A in the Antigravity browser |

**Phase 3: motion and custom components (parallel)**

| ID | Owner | Task |
|---|---|---|
| A-3.1 | A | `ui/web/count.py` (§12.4) |
| A-3.2 / T-3.2 | A / T | `sg_choice_group` with spotlight / swap the tiles to it and keep the callbacks (§5.2) |
| A-3.3 / T-3.3 | A / T | One-shot border CSS / `prev_decision` detection, setting `HeroVM.decision_changed` |
| A-3.4 / T-3.4 | A / T | `sg_cell_glyph` / `GlyphVM` from `res.pathways` and imaging z (§5.8) |
| A-3.5 | A | Hover, focus and press polish; reduced-motion audit in the browser with emulation |
| **Gate 3** | T | Merge, tests, and a performance check (rerun time on CSC demo before vs after; target ≤ baseline) |

**Phase 4: research features (parallel)**

| ID | Owner | Task |
|---|---|---|
| T-4.1 / A-4.1 | T / A | Provenance and methods panel: data and methods text / card design (F3) |
| T-4.2 | T | Waterfall, heatmap upgrade, optional Sankey, "View data" toggles (§5.12, F9) |
| T-4.3 | T | Query-param deep links (F4, owner OK required) |
| T-4.4 / A-4.4 | T / A | Compare drawer: data and dumbbell / drawer layout (F6) |
| T-4.5 | T | Threshold flag count chip (F10) |
| T-4.6 | T | Custom what-if (F11), **only with owner approval** |
| **Gate 4** | T | Merge, full tests |

**Phase 5: hardening (both)**

| ID | Owner | Task |
|---|---|---|
| T-5.1 | T | Lint gates: no raw hex outside tokens, no emoji, no `predictor.py` diff (`git diff --exit-code contracts-v1 -- predictor.py`) |
| A-5.2 | A | Final visual regression at 8 widths; accessibility pass (axe in browser, keyboard, 200 % zoom) |
| T-5.3 | T | Update README "What's on the page"; remove the gallery from the production path (keep it under `ui/components/_gallery.py`) |
| T-5.4 | T | Final integration to `main` **only when the owner asks**: a PR, with no direct push |

### 13.4 `AGENT_SYNC.md` format (append-only)
```
## 2026-12-06 T  [contracts-v1]  Phase 0 done. Spike results: tabs lazy=OK (bind="query-params"), popover icon=OK, <details>=stripped → use st.expander
## 2026-12-06 A  CR-1  HeroVM needs `risk_delta_pts: float` for chip text. Reason: avoid string parsing.
## 2026-12-06 T  CR-1 accepted → contracts-v2
## 2026-12-07 A  HANDOFF A-2.5 ready on revamp/a-phase2 @<sha>; gallery screenshots in tests/visual/gallery/
```

### 13.5 What can run fully in parallel
- After T-0.5, every A task works only against fixtures and the gallery. T's wiring tasks use the fixed VM contracts. The only true sync points are the four gates and CRs.
- Critical path: T-0.1 → T-0.2 → T-0.5 (about 1 day), then Phase 2 (the longest, about 3–4 days with both agents), then Phase 3 (about 2 days), then Phase 4 (about 2–3 days). These are rough estimates for agent-paced work, to be adjusted after Gate 1.

---

## 14. Prioritised recommendations

Scores run 1–5. Priority = (impact + usability) × feasibility ÷ effort, rounded into tiers.

| Tier | Recommendation | Visual impact | Usability | Feasibility | Effort | Phase |
|---|---|---|---|---|---|---|
| **P0** | Token system and contrast fixes (D1) | 4 | 5 | 5 | S | 1 |
| **P0** | Decision Hero, metric cards and band scale (§5.5) | 5 | 5 | 4 | M | 2 |
| **P0** | Replace misleading charts (D2, D3, D6) | 4 | 5 | 5 | M | 2 |
| **P0** | Emoji → icons and neutral nav/tabs (D7, D8, D13) | 4 | 3 | 5 | S | 1 |
| **P0** | Scientific label fixes (D4, D5, D12, D15) | 1 | 4 | 5 | XS | 1–2 |
| P1 | Active-sample sync across selector, table and map (F1) | 2 | 5 | 4 | M | 2 |
| P1 | Grouped setup card (§5.2) | 4 | 4 | 5 | S | 1–2 |
| P1 | Lazy tabs (performance and jump) | 1 | 3 | 4 | S | 2 |
| P1 | Context chips (D11) | 2 | 4 | 5 | S | 2 |
| P1 | Marker suite redesign (§5.11) | 4 | 4 | 4 | M | 2 |
| P2 | CountUp, one-shot border, spotlight tiles | 4 | 2 | 4 | M | 3 |
| P2 | Schematic cell glyph | 5 | 2 | 3 | M | 3 |
| P2 | Provenance/methods, SVG export, deep links | 2 | 4 | 5 | S–M | 1, 4 |
| P3 | Compare drawer, waterfall, Sankey, custom what-if | 3 | 4 | 4 | M–L | 4 |
| — | Path B React component | 4 | 1 | 2 | L | only if requested |

---

## 15. Definition of done (whole revamp)

1. `pytest -q tests` passes. `tests/test_predictor.py` is unchanged and green. `git diff contracts-v1 -- predictor.py` is empty.
2. The AppTest matrix renders without exceptions for 4 cell types × 3 assays on demo data, the empty state, and an uploaded CSV fixture.
3. Every existing feature still works: upload, presets, template download, clear, GEO fetch with error display, settings (passage, threshold, engine, model upload/path), all three tabs' content, all four downloads, and the printable report.
4. Token tests pass. There is no raw hex outside `tokens.py` and no emoji icons.
5. Playwright screenshots at 1440/1024/768/390 are reviewed and approved by the owner. Pages do not scroll horizontally on mobile.
6. Keyboard-only: every control is reachable, with a visible focus ring. The reduced-motion emulation shows no animation.
7. Rerun time on the CSC demo is no slower than the T-0.4 baseline.
8. There are no new runtime dependencies in `requirements.txt`.

---

# PART 1: TERMINAL AGENT BRIEF

> Read §1, §2, §6, §9, §12 and §13 first. You are the **integrator** and the owner of contracts.

**Your files:** `app.py`, `ui/__init__.py`, `ui/tokens.py`, `ui/theme_css.py`, `ui/css/base.css`, `ui/viewmodel.py`, `ui/state.py`, `ui/charts.py`, `.streamlit/config.toml`, `static/fonts/`, `tests/test_ui_tokens.py`, `tests/test_ui_app.py`, `README.md`, `AGENT_SYNC.md` (you create it).
**Never touch:** `predictor.py`, `tests/test_predictor.py`, `archive/`, `longevity/`, and anything under `ui/components/`, `ui/web/`, `ui/icons.py`, `ui/css/components.css` or `tests/visual/`.

**Environment:** the repository venv is Linux/WSL (`../.venv/bin/python`). Run `../.venv/bin/python -m pytest -q tests` and `../.venv/bin/streamlit run app.py`. Install nothing. Playwright is already in the venv.

**Ordered steps**
1. **T-0.1** Create the `ui/` skeleton. Move code without changing behaviour. After moving, the page must render exactly as before; verify with T-0.4 screenshots taken before and after.
2. **T-0.4** Capture baseline screenshots (1440/1024/768/390 × normal, CSC and imaging demo) into `tests/visual/baseline/`. Do this **before** any visual change; do it first if T-0.1 risks a visual diff.
3. **T-0.2** `viewmodel.py` and `state.py` exactly as in §12.3 and §12.6. Every `build_*` reuses the current `app.py` expressions and does no new maths. Unit-test that each VM builds for 4 cell types × 3 assays.
4. **T-0.3** API spike and write the results in `AGENT_SYNC.md`. Then tag `contracts-v1` and post "contracts-v1 ready" in `AGENT_SYNC.md`. **This unblocks the Antigravity Agent's wiring.**
5. **Phase 1:** T-1.1 → T-1.5 (tokens and contrast test, fonts and theme, `base.css` rewrite with tabs/buttons/popovers/dataframe, Plotly theme with SVG export, copy fixes D4/D5/D15).
6. **Gate 1:** merge `revamp/a-phase1`, then yours, into `revamp/integration`. Run the full tests and screenshots, and log the result.
7. **Phase 2:** T-2.1, 2.2, 2.4–2.12 (VMs, state sync, all Plotly charts in §5.6, 5.7, 5.10–5.13, lazy tabs, GEO `st.status`, skeleton placement). Call A's render functions only through the §12 signatures.
8. **Gate 2:** run the AppTest matrix and screenshots, then ask A for a keyboard walkthrough.
9. **Phase 3:** T-3.2, 3.3, 3.4 (wire the choice group, `prev_decision`, `GlyphVM`). **Gate 3** includes the performance check.
10. **Phase 4:** T-4.1–4.5. Do T-4.3 and T-4.6 only after the owner approves.
11. **Phase 5:** T-5.1, T-5.3, and T-5.4 (a PR only when the owner asks; never push to `main`).

**Your rules**
- Contract changes go through a CR in `AGENT_SYNC.md`, which you apply and tag. Never change a VM field silently.
- `app.py` ends up as orchestration only: state → `P.analyse_csv` → view models → `render_*` calls.
- After every merge, run `git diff contracts-v1 -- predictor.py` and confirm it is empty.

---

# PART 2: ANTIGRAVITY AGENT BRIEF

> Read §3, §4, §5, §6, §7, §10, §12.2–§12.5 and §13 first. You own **everything the user sees inside HTML and custom components**. Use Antigravity's browser to check every component live.

**Your files:** `ui/icons.py`, `ui/css/components.css`, `ui/components/*.py` (including `_fixtures.py` and `_gallery.py`), `ui/web/*.py`, `tests/visual/*` (except `baseline/`, which belongs to T).
**Never touch:** `app.py`, `predictor.py`, `ui/tokens.py`, `ui/css/base.css`, `ui/viewmodel.py`, `ui/state.py`, `ui/charts.py`, `.streamlit/`, `tests/test_*.py`.

**How you work independently:** build every component against **fixture view models** in `ui/components/_fixtures.py`. Use the dataclasses from `ui/viewmodel.py` once T tags `contracts-v1`; before that, use local copies of §12.3 that you delete at the tag. Preview everything with `streamlit run ui/components/_gallery.py`. Show each component in its safe, caution, risk and missing states, at 1440 and 390 widths.

**Ordered steps**
1. **A-0.1 / A-0.2** (start immediately, no dependency): `icons.py` with about 20 Lucide SVG icons (§6.6), the gallery scaffold, and `components.css` primitives (`.sgc-card`, `.sgc-chip`, `.sgc-badge`, `.sgc-eyebrow`, `.sgc-callout`) using only `var(--sg-*)`.
2. **Phase 1:** A-1.1 (tile restyle through the existing `st-key-tile_*` classes and the "✓ Selected" text cue) and A-1.2 (emoji → icons in your markup; send T the list of widget labels and Material icons through `AGENT_SYNC.md`).
3. **Phase 2**, in this order of priority:
   1. A-2.5 Decision Hero (verdict, band scale, metric cards, driver chips), built as **slots** (§12.4, item 2);
   2. A-2.1 header and context chips;
   3. A-2.2 setup card;
   4. A-2.4 coverage meter;
   5. A-2.9 marker suites with row details and search box markup;
   6. A-2.10 lever rows;
   7. A-2.11 `report_html(ReportVM)` (it must also look right standalone in the printable export);
   8. A-2.8 card shells and filter pills;
   9. A-2.6 tab visuals (send CSS needs to T as a CR, because tabs live in `base.css`);
   10. A-2.12 empty state and skeleton.

   Hand each one off in `AGENT_SYNC.md` with a branch SHA and gallery screenshots.
4. **Gate 2 support:** do a keyboard-only walkthrough and a 200 % zoom check in the browser, then report the issues as CRs or fix them in your files.
5. **Phase 3:** A-3.1 `sg_count` (§12.4 code), A-3.2 `sg_choice_group` (radiogroup, arrow keys, spotlight via `--mx`/`--my`, off on touch and reduced motion), A-3.3 one-shot border (`@property --sg-angle`, 1 iteration, 1.2 s), A-3.4 `sg_cell_glyph` (§5.8; focusable arms with `aria-label`; no idle animation), A-3.5 motion polish against the §7.3 table.
6. **Phase 4:** A-4.1 provenance card and A-4.4 compare drawer layout.
7. **Phase 5:** A-5.2 visual regression at 8 widths and an axe audit.

**Your rules**
- No raw hex and no emoji. Status always uses colour, icon and text. Text is at least 12 px. Touch targets are at least 44 px.
- No entrance animations on anything that re-renders every rerun (§7.1). Every JS module honours `prefers-reduced-motion`.
- Components never import `predictor` or read `st.session_state`. They receive view models only.
- Register `st.components.v2.component(...)` once at module import, with names prefixed `stemgerm.`.
- Port React Bits effects (SpotlightCard, StarBorder, Count Up) as CSS or vanilla JS, with a credit comment (`// Adapted from React Bits <name>, MIT + Commons Clause`). Do not add npm, React or any other package.

---

# SHARED SYNC POINTS (both agents)

| When | Who waits | For what |
|---|---|---|
| Start | nobody | T begins T-0.1; A begins A-0.1 and A-0.2 on fixtures |
| `contracts-v1` tag | A's real wiring | T-0.2 and T-0.3 |
| Gate 1 / 2 / 3 / 4 | both | T merges A's branch, then T's, runs all tests, and logs in `AGENT_SYNC.md` |
| Any CR | requester | T accepts and re-tags; A rebases |
| Final PR | both | owner approval |
