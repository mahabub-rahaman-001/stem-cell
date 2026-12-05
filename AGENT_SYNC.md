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
