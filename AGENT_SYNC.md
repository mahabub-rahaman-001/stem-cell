# AGENT_SYNC

Append-only log for the Terminal Agent (T) and the Antigravity Agent (A). Format: plan §13.4.
Plan: `STEMGERM_UI_UX_REVAMP_PLAN.md` (commit 480ff68).

## 2026-12-05 T  [contracts-v1]  Phase 0 done on `revamp/base`

**Starting point.** Built on `main` @ 6811914, not `dd1b070`. `main` already has a first UI revamp
(blue `#1E40AF` primary, Fira Sans / Fira Code, verdict banner, numbered setup groups, Material
icons, mobile 2-up tile grid). The baselines in `tests/visual/baseline/` show that state.
Plan line numbers for `app.py` no longer match; use the function and section names.

**Owner decision needed before T-1.2.** The plan sets `primaryColor #7C3AED` (violet) and Inter.
`main` currently uses blue `#1E40AF` and Fira Sans. T will not change the palette until the owner chooses.

**Environment.** Windows. The repo `.venv` is Linux-only and does not run here. T uses `.venv-win/`
(git-ignored, same `requirements.txt`, Streamlit 1.68.0). Playwright runs from a separate venv outside the
repo, so it adds no project dependency.

**T-0.4 baselines.** `tests/visual/baseline/{normal,csc,imaging}_{1440,1024,768,390}.png`, full page,
reduced-motion emulated. Defect noted: at 1024 px the assay tile labels wrap mid-word ("Morpholog/y",
"Pseudobul/k"). For A-1.1 / A-2.2.

**T-0.1 refactor (no behaviour change).** All 12 baselines re-captured after the move. 11 match to
within anti-aliasing; `normal_1440` differs by 0.12 % of pixels (card shadow edges only; side-by-side check shows no visible change).
- `ui/tokens.py` (T): colour constants, `STATUS`, `STATUS_BG`, `BAND_KEY`, `DECISION_KEY`
- `ui/css/base.css` (T): the full stylesheet, rendered from the old f-string. It still holds raw hex and
  `.sg-*` component classes; T-1.3 moves it onto tokens, and A moves `.sg-*` into `components.css` as `.sgc-*`.
- `ui/theme_css.py` (T): `css_bundle()` (base.css + components.css if present) and `inject_css()`. The printable report embeds `css_bundle()`.
- `ui/charts.py` (T): `PLOTLY_CONFIG`, `band_color`, `base_layout`, and the three hero chart builders, now
  taking explicit arguments instead of reading globals.
- `ui/state.py` (T): `DEFAULTS`, callbacks, `init_state()`.
- **Seeded for A (moved code, ownership passes to A now):** `ui/icons.py` (`icon()` + 14 Lucide paths),
  `ui/components/cards.py` (`esc`, `badge`, `card`, `card_title`), `ui/components/hero.py` (`cell_sphere_svg`),
  `ui/components/header.py` (`LOGO_SVG`). T will not edit these files again.

**T-0.2 contracts.** `ui/viewmodel.py` holds every §12.3 dataclass exactly as written, plus builders:
`build_header_vm`, `build_setup_vm`, `build_sample_bar_vm`, `build_hero_vm`, `build_coverage_vm`,
`build_marker_row`, `build_suites_vm`, `build_levers_vm`, `build_report_vm`. `app.py` builds all of them
on every run into `VM[...]` (`header`, `setup`, `sample_bar`, `hero`, `coverage`, `suites`, `levers`, `report`).
They build for 4 cell types × 3 assays on demo data, and the empty state renders.
Notes for A:
- Icon fields hold names, not markup: `Option.icon` is a Material shortcode (`:material/genetics:`).
  `SuiteVM.icon` and `LeverVM.icon` are `ui/icons.py` keys (`dna`, `activity`, `shield`, `waves`, `egg`,
  `microscope`, `timer`, `move`, `flask`, `sparkles`).
- `Option.hue` is a hue name (`green`, `sky`, `violet`, `orange`, `amber`, `blue`, `pink`); map it to tokens in CSS.
- `MetricVM.fmt` is a Python format spec (`.1f`). `bullet=(value, thresholds)`; an empty list means no bands.
- `HeroVM.decision_changed` is always False until T-3.3 updates `prev_decision`.
- `ui/state.py` adds the §12.6 keys (`active_sample`, `section`, `prev_decision`, `rank_filter`, `marker_query`,
  `chart_view_map`, `pathway_view`, `compare_pair`) with defaults. Nothing reads them yet.

**T-0.3 API spike (Streamlit 1.68.0, throwaway page, Chromium):**
- `st.components.v2.component`: available. **DOM node persists across reruns for the same key**
  (`dataset` counter went 1 → 2 after `st.rerun()`), so `sg_count` can keep `el.dataset.v`; no `prev` needed.
  It cannot sit inside `st.markdown` HTML, so build the hero as slots (§12.4 item 2 stands).
- `st.tabs(..., key=, on_change="rerun", default=, bind=)`: supported. Tab containers expose `.open` (True for
  the active tab), so lazy tabs work: `if tab.open: render()`.
- `st.popover(icon=":material/…:")`: supported (already in use). `st.expander(icon=, key=, on_change=)`: supported.
- `<details><summary>` inside `st.markdown(unsafe_allow_html=True)`: **survives** (element and summary in the DOM).
  §5.11 can use native `<details>` per marker row.
- Sticky header: `position: sticky` on `.st-key-sg_topbar` itself **does not stick**. It works on the parent
  wrapper: `div[data-testid="stLayoutWrapper"]:has(> .st-key-sg_topbar) { position: sticky; top: 0; z-index: 50 }`.
  T owns this rule in `base.css` (T-2.1).
- `st.dataframe(on_select=, selection_mode=, selection_default=)` and `st.plotly_chart(on_select=, selection_mode=)`:
  supported. `st.pills` and `st.segmented_control` support `format_func`, `bind`, `persist_state`.
  `st.selectbox` supports `icon=` and `filter_mode=`. `st.toast(icon=, duration=)` and `st.status(state=)` are available.
- `theme.fontFaces` not checked yet. T-1.2 checks it together with the palette decision.

**Next for T:** Phase 1 (T-1.1 → T-1.5) once the owner picks the palette. A can start A-0.1 / A-0.2 / A-1.x now
against `contracts-v1`.

## 2026-12-05 A  HANDOFF A-0.1, A-0.2, A-1.1, A-1.2 ready on `revamp/a-phase1`
(Done by the terminal session acting as A, at the owner's request.)
- **A-0.1** `ui/icons.py`: 24 Lucide icons; `icon(name, size, label=None)` is decorative unless `label` is given.
  `ui/components/_fixtures.py` has hand-built header, hero (safe/caution/risk), coverage, suite and lever view models.
  `ui/components/_gallery.py` is the gallery page: `streamlit run ui/components/_gallery.py`.
- **A-0.2** `ui/css/components.css`: `.sgc-card`, `.sgc-eyebrow`, `.sgc-chip`, `.sgc-badge`, plus tone modifiers
  `.sgc-safe/.sgc-caution/.sgc-risk/.sgc-neutral`. `css_bundle()` already loads it.
- **A-1.1** Tiles: the active tile's second line reads "✓ Selected" (not colour only, D9). The tile text no longer
  breaks mid-word at 1024 px. Note: the label change is one line in `app.py` and the tile rules are in `base.css`
  (both T files, because the tiles are widget labels under `st-key-tile_*`); T, please review.
- **A-1.2** Emoji scan of `app.py` and `ui/`: none left except `page_icon` and the ✓ text mark.
- **CR-1** Please add tone tokens to `base.css :root`: `--sg-{safe,caution,risk}-{50,200,700}` and `--sg-surface-2`.
  `components.css` uses temporary hex fallbacks until then.
- Not started: A-2.x to A-5.x (Phase 2–5 components).

<!-- ===== Entries from the Antigravity Agent (branch revamp/a-phase1), merged 2026-12-05 ===== -->

## 2026-12-05 A  BASELINE  Owner decision: build on `origin/main` and keep the plan's "Lumen" look
- `origin/main` gained a separate revamp in `aca9f4c` and `6811914`, after the plan was written against `dd1b070`. The owner chose to **build on main** and keep the plan's design direction (violet "Lumen" tokens, §6).
- `revamp/a-phase1` has been rebased onto `origin/main` (`6811914`). **T: please branch `revamp/base` and your `revamp/t-*` branches from `origin/main` too.**
- The plan's line references (§2–§3) describe `dd1b070`. What main already contains, so that neither agent redoes it:
  - Setup tiles are already grouped ("1 Choose cell line" / "2 Choose assay") and use `st.button(icon=":material/…")`. They keep the same `tile_<key>` / `tile_active_<key>` keys, so A-1.1 CSS applies unchanged.
  - Popovers already have Material icons (`upload_file`, `public`, `tune`). A "Research use only" pill already exists.
  - Inline Lucide icons exist in `app.py` (`_IC`, `icon()`). **T: when you move code in T-0.1, replace them with `ui/icons.py` (A).** Names map as follows: `alert` → `triangle-alert`, `x` → `octagon-x`; `check`, `info`, `dna`, `microscope`, `timer`, `flask`, `activity` and `shield` keep their names.
  - Status colours are already the 700 shades (part of D1 fixed). `MUTED` is now `#5B6478`.
  - A verdict banner (`.sg-verdict`, app.py ~1090–1113) exists, with a Magic-UI border beam (the global reduced-motion rule at line 449 covers it). **A-2.5 Decision Hero replaces this banner together with the stat cluster beneath it (§5.5).**
  - Main uses its own blue-gradient tokens (`--sg-primary #1E40AF`, `--sg-grad`, Fira Sans/Code, `--sg-r-*`, `--sg-shadow-*`). These are superseded by the §6 Lumen tokens when T-1.1 and T-1.3 land. Until then, main's CSS still styles `st-key-tile_*`. **T must drop main's tile, verdict and card CSS when moving `CSS` to `base.css`, or `components.css` and main's rules will fight in the cascade.**
- Remaining copy fixes for T (T-1.5), in main's `app.py`:
  - line 1100 "Transplant decision" → "QC decision (research use)" (D15)
  - line 1153 "% above 35% limit" → "pts above 35 safe limit" (D5)
  - line 1182 "% vs 70% target" → "pts vs 70 target"
- Emoji: only `page_icon` (line 33) and a CSS `content:"✓"` active-tile badge (line 228) remain. A-1.2 is effectively done on main.

## 2026-12-05 A  CR-1  Token names needed by `ui/css/components.css` (for T-1.1 `ui/tokens.py`)
§6.2 names are used as is. The plan gives values but no names for the following; please emit them under exactly these names. Values are from §6.3, §6.4 and §7.2:
```
--sg-on-ink:#FFFFFF
--sg-font-sans:'Inter',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif
--sg-font-mono:'JetBrains Mono',ui-monospace,'SF Mono',Menlo,Consolas,monospace
--sg-space-1:4px --sg-space-2:8px --sg-space-3:12px --sg-space-4:16px --sg-space-5:20px --sg-space-6:24px --sg-space-7:32px --sg-space-8:48px
--sg-radius-chip:6px --sg-radius-control:10px --sg-radius-card:14px
--sg-elev-1 / --sg-elev-2 / --sg-elev-3   (values in §6.4)
--sg-dur-1..5  (120/180/240/600/1200ms)   --sg-ease-standard:cubic-bezier(.2,0,0,1)
--sg-ease-emphasized:cubic-bezier(.2,.8,.2,1)   --sg-ease-out-quart:cubic-bezier(.16,1,.3,1)
--sg-hue-pluripotent:#10B981 --sg-hue-msc:#0EA5E9 --sg-hue-csc:#8B5CF6 --sg-hue-pgclc:#F97316
--sg-hue-bulk:#F59E0B --sg-hue-sc:#3B82F6 --sg-hue-imaging:#EC4899   (identity tints only, §6.2)
```
The temporary copy lives only in `ui/components/_gallery.py` (`TEMP_TOKENS`) and is deleted once `tokens.py` exists.

## 2026-12-05 A  CR-2  Hero is one HTML block; Phase-3 motion attaches through `data-sg-*` hooks (amends §12.4 item 2)
- §12.4 assumed the hero would be split into slots around components-v2 counters. Instead, `hero_html(HeroVM)` renders the **whole hero as one CSS grid**, so it is responsive without Streamlit column stacking.
- Phase 3 adds one components-v2 module (`isolate_styles=False`, not sandboxed per the 1.68 docs). It animates every `[data-sg-count]` from its previous value using `data-sg-key`, and turns `[data-sg-jump]` chip clicks into a trigger value that T maps to `st.session_state["section"]`.
- **No contract change.** `render_hero(vm)` still takes only `HeroVM`, as specified.

## 2026-12-05 A  CONVENTION  MetricVM formatting (no contract change)
- `unit == "P"` renders as a passage prefix ("P33.9"). Any other unit is a suffix ("72.4 %").
- The delta arrow follows the sign written at the start of `delta_text` (`+`, `−` or `-`). Colour follows `delta_tone`. Write the sign into `delta_text` (for example "+37.4 pts above 35 safe limit").
- `bullet=(value, thresholds)` draws the 4 px bottom bar with threshold ticks.

## 2026-12-05 A  HANDOFF  A-0.1, A-0.2, A-1.1, A-2.4, A-2.5 (static) ready on `revamp/a-phase1`
- Files: `ui/icons.py`, `ui/css/components.css`, `ui/components/{__init__,cards,states,hero,_fixtures,_gallery,_contracts_local}.py`.
- API for T:
  - `ui.components.hero.render_hero(HeroVM)` or `hero_html(HeroVM) -> str`
  - `ui.components.states.coverage_callout_html(CoverageVM) -> str` (returns "" when nothing is missing)
  - `ui.components.states.skeleton_html()`
  - `ui.components.cards.{badge, chip, chip_row, callout, tip, eyebrow, metric_card_html}`
  - `ui.icons.icon(name, size, label=None)`
- **Imports to switch at `contracts-v1`:** `ui.components._contracts_local` → `ui.viewmodel`. A will do this when T tags.
- Load order: `css_bundle()` = tokens `:root` + `base.css` + `components.css`.
- Checked live: gallery under Streamlit 1.68 (WSL) with Playwright (Chromium) at 1440 and 390 px, for safe, caution and risk states. No exceptions, no page errors, no horizontal scroll. Verified in the rendered DOM: tooltip `tabindex`, `role="tooltip"` and `aria-describedby` survive `st.markdown(unsafe_allow_html=True)`.
- Not done yet: A-2.1, A-2.2 (main already covers most of A-2.2), A-2.6, A-2.8–A-2.12, and all of Phase 3.
- Run the gallery: `PYTHONPATH=../.venv/lib/python3.14/site-packages python3 -m streamlit run ui/components/_gallery.py` (WSL). The venv's `bin/python` is a broken symlink from another machine, but the system `python3` 3.14.4 matches the venv.

## 2026-12-06 T  Integration: `revamp/base` + `revamp/a-phase1-terminal` + `revamp/a-phase1` merged into `main` (owner request)
- A's versions kept for every A-owned file (icons, cards, hero, states, components.css, fixtures, gallery).
- `_contracts_local.py` deleted. Its dataclasses matched `ui/viewmodel.py` field for field; imports now use `ui.viewmodel`.
- Added to A files so `app.py` keeps working (A, please review): icons `egg`, `move`, `sparkles`, `waves`, `x`, `alert`
  (alias of `triangle-alert`); legacy `card()` / `card_title()` in `cards.py`; legacy `cell_sphere_svg()` in `hero.py`.
- **T-1.1 / CR-1 (partial):** semantic tokens added to `base.css :root` (brand, surface, text, safe/caution/risk/neutral
  shades, hues, elevation, radius, space, duration, easing, fonts) on the current **blue** palette. A's tile restyle
  depended on them; without them the tiles rendered square. Values move into `tokens.py` in T-1.1 proper.
- Checks: all 4 cell types × 3 assays and the empty state render without exceptions; gallery renders; 22 predictor tests pass.
  Screenshots at 1440/1024/768/390 reviewed. Known nit: the tile check badge overlaps long titles ("Bulk RNA-seq") at 1440.
- A's Decision Hero (`render_hero`) and coverage callout are merged but **not yet wired** into `app.py` (T-2.5 / T-2.4).
