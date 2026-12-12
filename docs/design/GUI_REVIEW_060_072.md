# GUI review: Workbench 0.1.60 / Collector 0.7.2

Claude, 2026-12-12. Graphical inspection under Xvfb with synthetic data only (the built-in simulator and
hand-made timeline runs). Screenshots were temporary and are **not** committed. Findings refer to commit `babdc45`.
Defect IDs (D-xx) match [`../agents/reviews/REVIEW_060_072.md`](../agents/reviews/REVIEW_060_072.md).

## 1. How it was inspected

| Setting | Values |
|---|---|
| Screens | 1366 × 768 (small laptop) and 1920 × 1080 |
| Interpreters | CPython 3.14.6 / Tk 9.0 (no Xft fonts, so fallback `helvetica`); CPython 3.12.3 / Tk 8.6 (Xft, `DejaVu Sans`) |
| Themes × scales | Light, Dark, Legacy × 100 / 150 / 200 % (and 125 / 175 % for dialog sizing) |
| Workbench | Main window after a simulator connect; viewport scrolled; Tab traversal; offline review form; timeline window with six synthetic runs |
| Collector | Research Center in each theme; group switching (VIDA SQL, Research, Service Evidence, All tasks) |
| Not available here | Windows rendering, Segoe UI / Atkinson Hyperlegible metrics, per-monitor DPI, screen readers (U) |

## 2. What works well

- One theme call styles both applications consistently; named fonts (`XC90Body`, `XC90Title`, …) and the Tk
  default fonts follow the text scale, and windows opened later inherit it (R: 22 px body font in a new `Toplevel` at 200 %).
- Treeview row height follows font metrics, so rows never clip at 200 %.
- Status colours carry text as well as colour (`SYNTHETIC · SIMULATED | …`, `? UNKNOWN · Not sampled`).
- Voltage cards read clearly: large value, small provenance line, `—` for "not sampled".
- Collector's two selectors are easy to understand, and the description and form update immediately.
- Timeline graph: grid is quiet, the series stands out, gaps are visible, and the theme switch redraws.
- Theme and scale persist (Workbench in the knowledge DB, Collector in `CenterSettings.json`).

## 3. Contrast (recomputed from the implemented tokens, WCAG relative luminance)

| Pair | Light | Dark | Legacy | Target |
|---|---|---|---|---|
| text / bg | 15.20 | 14.64 | 13.73 | 4.5 |
| muted / bg | 6.60 | 8.37 | 6.49 | 4.5 |
| disabled / bg | 3.29 | 4.00 | 3.24 | exempt (disabled) |
| text / selection | 12.44 | 7.79 | 11.44 | 4.5 |
| **selection / surface** | **1.31** | **1.65** | **1.31** | 3.0 for state (WCAG 1.4.11) |
| focus / bg | 6.53 | 10.09 | 6.41 | 3.0 |
| success / warning / error on bg | 6.14 / 6.90 / 6.09 | 8.28 / 9.11 / 6.86 | 6.03 / 6.78 / 5.98 | 4.5 |
| live / replay / historical / synthetic / unverified on bg | 6.14 / 5.76 / 5.52 / 5.54 / 6.35 | 7.85 / 6.66 / 8.77 / 6.98 / 6.95 | 6.03 / 5.66 / 5.42 / 5.44 / 6.24 | 4.5 |
| banner_fg / banner_bg (token) | 8.71 | 8.88 | 8.71 | 4.5 |
| series 0–3 / surface | 7.01 / 6.82 / 6.19 / 6.59 | 6.43 / 6.13 / 5.87 / 7.29 | as Light | 3.0 |
| grid / surface | 1.31 | 1.23 | 1.31 | decorative |
| **border / bg** (input outline) | **1.48** | **1.78** | **1.46** | 3.0 for input boundaries |
| Hard-coded module tags on Dark surface | — | **2.09 / 2.61** | — | 4.5 (D-01) |
| Hard-coded mode banners (`#664600/#fff0c2`, `#17466a/#dcecf8`) | 7.58 / 8.20 | same (not themed) | same | 4.5 |

Reading: text is excellent everywhere. Three non-text items are weak: the selected row against other rows, input
outlines, and the hard-coded module tags in Dark.

## 4. Findings with specific corrections

### 4.1 Theme gaps (D-01, D-10)

- `ui.py:688-689` module tags → use `palette(root)['success']` and `['warning']`, and re-apply them on
  `<<XC90ThemeChanged>>`. Test: on Dark, tag foreground contrast against `surface` ≥ 4.5.
- Mode banner (`ui.py:233,532-535`) → use `banner_bg`/`banner_fg` for the simulator, and add a `hardware_bg`/
  `hardware_fg` token pair. Keep the yellow simulator banner distinct from the hardware banner in every theme.
- Live readings canvas (`ui.py:301,1627-1665`) and `graph_ui.py`, `event_ui.py`, `reliability_ui.py`,
  `validation_lab.py`, `workspace_ui.py` canvases → read `graph_style(widget)` on draw and bind
  `<<XC90ThemeChanged>>`, exactly as `timeline_ui.py` now does. Replace `font=("Segoe UI", 10)` in canvas text with
  `XC90Small`. One module per commit; these are presentation-only.

### 4.2 Large text (D-03, D-08, D-11, header)

- **Offline review form at 175–200 %** is wider than a 1366 px screen. Correction: entry width
  `min(48, max(24, screen_chars))`, where `screen_chars` comes from `winfo_screenwidth()` and the `XC90Body`
  average width; allow the column to shrink (`columnconfigure(1, weight=1)` already present); clamp the
  `Toplevel` geometry to the screen and centre it on the parent. Test: at 200 % on a 1366 × 768 Xvfb screen,
  `winfo_reqwidth() ≤ screen width − 40` and every Browse button's right edge is on screen.
- **Workbench header at 150 %+**: "Integrated workspace", the CAN speed and "Export JSON report" move off-screen
  to the right in the 1060 px window and need horizontal scrolling. Correction: put the three header buttons on
  their own row below the title when `winfo_reqwidth()` exceeds the window width; let the Interface combobox
  shrink (`width=40` at ≥ 150 %).
- **Timeline at 200 %**: compute margins from font metrics (`left = max(80, width of widest y label + 16)`,
  `bottom = 2.5 × linespace`), and scale the default window to `800 × factor` limited to the screen.
- **Small hit targets**: scale `TCombobox` `arrowsize`, `Vertical/Horizontal.TScrollbar` `arrowsize` and
  `TCheckbutton`/`TRadiobutton` `indicatorsize` by the factor (clam supports these options).

### 4.3 Scrolling and focus (D-04)

- Add wheel scrolling to `ScrollViewport`: bind `<MouseWheel>` (Windows, macOS) and `<Button-4>/<Button-5>` (X11)
  on enter/leave of the canvas, and route the event to the innermost scrollable widget under the pointer first
  (Text, Treeview, Listbox, Canvas with a scrollregion). Only when that widget is already at its limit, or is
  not scrollable, scroll the viewport. This keeps nested tables usable.
- Bind focus reveal on `self.winfo_toplevel()`, not `_root()`, and remove the binding in a `<Destroy>` handler (or
  register once per toplevel and dispatch to live viewports).
- When the focused widget is taller than the view, scroll so its top edge is visible instead of doing nothing.
- Tests (all with Tk under Xvfb): wheel on the body scrolls the viewport; wheel over a full Treeview scrolls the
  Treeview first; reveal works inside a `Toplevel`; creating and destroying 20 viewports leaves the root binding
  unchanged.

### 4.4 Keyboard and focus visibility (D-11)

- Tab traversal in the main window reaches every control, and the viewport follows focus vertically (R). Make the
  focus visible: map `TButton`, `TCheckbutton`, `TCombobox` and `TEntry` `bordercolor`/`lightcolor` to the
  `focus` token in the `focus` state, with a 2 px border. The clam 1 px dotted ring is too faint, especially in Dark.
- Raise input outlines to ≥ 3:1: add a `field_border` token (Light `#7C8A97`, 3.3:1 on `#F5F7F9`; Dark `#6E7B88`,
  4.0:1 on `#161B22`) used only by `TEntry`/`TCombobox`.
- Selected rows: keep the current `selection` fill (text contrast is good), and add a `focus`-coloured left
  marker or bold text for the selected-and-focused row, so selection does not depend on a 1.3:1 fill alone.
- Theme and Text size buttons should show their state: "Theme: Dark", "Text: 150 %". Better, a small menu with
  all values, so users don't cycle through 200 % to get back to 100 %.

### 4.5 Provenance display

- Do not rely on glyphs. `◇` did not render with the fallback font here; the word badge carried the meaning.
  Keep the words; treat glyphs as decoration.
- Show `UNVERIFIED` when verification is unknown for replay and historical values (D-07).
- A missing live reply currently reads "LIVE · ? UNKNOWN · missing". Prefer "NO REPLY" for live missing values so
  a missing reading is not visually tagged as live data.
- Severity must come from the view model (`low_supply_advisory: bool`), not from searching the reason text (D-12).

### 4.6 Collector usability

- At 100 % in the default 980 × 720 window, the action bar and the button row (presets, history, archives, Theme,
  Text size) sit at or below the fold. Move the button row above the log, and give the log `height=8` with
  `expand=True` so it absorbs spare space instead of pushing controls down.
- At 200 % the Browse buttons and the task combobox arrow are off-screen horizontally (the form grid uses fixed
  label widths). Let column 1 shrink and wrap labels at `wraplength = 0.35 × window width`.
- Keep "All tasks (legacy)" in the original 0.7.1 order (D-09).
- Show the primary group next to the task name in the legacy list ("Volvo fault coverage — Research"), so users
  learn the new grouping.
- Defer further grouping changes (sidebar, favourites, search) to the Collector shell milestone (0.7.4).

## 5. Design-system refinements

| Token / API | Change |
|---|---|
| `field_border` | New, ≥ 3:1 against `bg` and `surface` (values above) |
| `hardware_bg` / `hardware_fg` | New banner pair, ≥ 7:1 |
| `gap` | New graph token (Light `#7A4B00`, Dark `#E8B44C`), so missing data is not drawn in the `error` colour |
| `graph_style()` | Add `gap`, `label_font`, `margin_left/bottom` derived from font metrics |
| `apply()` | Scale `arrowsize`, `indicatorsize`; map focus border; return a `DesignState(theme, scale, family, mono)` instead of only the family |
| `ScrollViewport` | Wheel routing, toplevel-scoped reveal, cleanup on destroy |
| `ValueCard.show` | Accept an explicit `severity` |
| Tests | Contrast table test over all tokens with explicit thresholds (text 4.5, non-text state 3.0, decorative exempt) |

Atkinson Hyperlegible stays first in the preference list. It is not bundled, so on a stock Windows 10 VM the
family resolves to Segoe UI (S). That is a good fallback; do not bundle fonts without a separate licence and
inventory review.

## 6. Recommendations for the sidebar shell (0.1.62 / 0.7.4)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ XC90 Workbench 0.1.62     [ SIMULATOR — fictional data ]   Jobs: 1 running ▸ │  mode bar (always visible)
├───────────────┬──────────────────────────────────────────────────────────────┤
│ Overview      │  Overview                                                    │
│ Diagnostics   │  ┌ Adapter supply ┐ ┌ ECM supply ┐ ┌ Connection ─────────┐  │
│ Transmission  │  │ 13.90 V        │ │ —          │ │ Disconnected         │  │
│ Sessions      │  │ SYNTHETIC      │ │ NOT SAMPLED│ │ [Connect + identify] │  │
│ Offline       │  └────────────────┘ └────────────┘ └──────────────────────┘  │
│ research      │                                                              │
│ ───────────   │  (workspace content scrolls; mode bar and nav do not)        │
│ Legacy view ▸ │                                                              │
│ Settings      │                                                              │
└───────────────┴──────────────────────────────────────────────────────────────┘
```

- The mode bar and the job indicator never scroll away and are not inside the `ScrollViewport`.
- Each workspace gets its own `ScrollViewport` (which needs the D-04 fixes first).
- The sidebar collapses to icons plus tooltips below 1100 px of window width or above 150 % text.
- "Legacy view" opens the current notebook unchanged until 0.2.0 / 0.8.0.
- Service actions stay where they are today, behind the existing guard. The shell shows no new buttons for them.
- Collector shell: the eight groups become the sidebar; the task list stays a list (not a second sidebar level);
  "All tasks (legacy)" remains the last entry.
