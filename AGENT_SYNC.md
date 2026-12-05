# AGENT_SYNC — Stemgerm UI/UX revamp

Append-only coordination log between the Terminal Agent (T) and the Antigravity Agent (A).
See `STEMGERM_UI_UX_REVAMP_PLAN.md` §12–§13 and PARTS 1–2. Newest entries at the bottom.

---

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
