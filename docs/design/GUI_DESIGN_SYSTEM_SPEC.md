# GUI design system specification (Workbench 0.1.60 / Collector 0.7.2)

Claude, 2026-12-12. Implementation guidance for the owner-approved Tk/ttk modernization; builds on
`docs/design/GUI_REDESIGN_PROPOSAL.md` (PR #12) without repeating it. Baseline: `cf1a290`.
Standard library and Tk/ttk only; no new dependency; transitional Python 3.8 grammar (no `match`, no
`X | Y` annotations, no walrus in shared modules unless the grammar check allows it). Synthetic examples only.

**Out of scope for this milestone:** sidebar shell, controllers, new windows, transport or service changes,
PySide6. The design system must be usable by the *existing* screens first.

## 1. Current state this replaces

- Two independent theme implementations with duplicated hex values: `workbench/xc90/integrated.py:56`
  (`apply_theme`) and `data-collector/research_center.py:286` (`theme()`).
- Fonts hard-coded in many places ("Segoe UI" in Workbench; `TkDefaultFont` in Collector).
- Canvas graphs choose their own colours (`timeline_ui.py`, `graph_ui.py`, `ui.py` live graph).
- Status meaning carried by ad-hoc strings and colours (yellow banner, red/grey voltage text).

## 2. Files

| File | Contents | Imports |
|---|---|---|
| `shared_core/modules/design_tokens.py` (shared, mirrored) | Token dictionaries for both themes, typography scale, spacing, sizes, provenance model and `present()` | **none** (pure data + functions) |
| `shared_core/modules/tk_design.py` (shared, mirrored) | Font resolution, scaling, `apply(root, theme, scale)`, ttk style definitions, small widgets (§5) | `tkinter`, `design_tokens` only |
| `shared_core/tests/test_design_tokens.py` | Contrast, completeness, provenance rules | stdlib only (runs without Tk) |
| `shared_core/tests/test_tk_design.py` | Style/font/widget construction | `tk_test_support` (skips without Tk) |
| `workbench/xc90/integrated.py`, `data-collector/research_center.py` | `apply_theme`/`theme()` become thin calls to `tk_design.apply` | — |
| `tools/release/layout.json` | New files inventoried (and R59-01 unlisted-file check active first) | — |

Add `design_tokens.py` to the import-boundary test as "imports nothing"; add `tk_design.py` as "imports only
`tkinter` and `design_tokens`". Neither may import transport, session, service, catalog or evidence modules.

## 3. Theme tokens

Contrast ratios (WCAG 2.x) were computed for every text-bearing token against both `surface` and `bg`. All meet
**AA ≥ 4.5:1**; body text exceeds AAA. One change from the earlier proposal: `status.live` (light) darkened from
`#1E7B34` (5.0:1 on bg) to `#1A6B2D` (6.1:1).

| Token | Light | Dark | Min. contrast (light / dark) | Use |
|---|---|---|---|---|
| `bg` | `#F5F7F9` | `#161B22` | — | window background |
| `surface` | `#FFFFFF` | `#1F2630` | — | panels, tables, cards, canvases |
| `surface.alt` | `#EEF2F5` | `#252D38` | — | zebra rows, headers |
| `border` | `#C5CED6` | `#3A4553` | — | panel borders |
| `separator` | `#DCE2E7` | `#2C3542` | — | rules, grid lines |
| `text` | `#14212E` | `#E6EDF3` | 15.2 / 12.9 | primary text |
| `text.muted` | `#4A5A6A` | `#A9B6C3` | 6.6 / 7.4 | secondary text, units |
| `text.disabled` | `#7C8A97` | `#6E7B88` | ≥ 3:1 (non-essential) | disabled labels only |
| `accent` | `#0B5F86` | `#4FB3E0` | 6.5 / 6.4 | links, primary buttons |
| `focus` | `#0B5F86` | `#7FD0F5` | ring ≥ 3:1 vs neighbours | 2 px focus ring |
| `selection.bg` | `#CDE4F5` | `#315A75` | text on it ≥ 7:1 | table/list selection |
| `status.success` | `#1A6B2D` | `#62C878` | 6.1 / 7.3 | OK states |
| `status.warning` | `#7A4B00` | `#E8B44C` | 6.9 / 8.0 | advisories |
| `status.error` | `#B3261E` | `#FF7B72` | 6.1 / 6.0 | refusals, failures |
| `prov.live` | `#1A6B2D` | `#57C46F` | 6.1 / 6.9 | LIVE |
| `prov.replay` | `#6B4FB3` | `#A994E8` | 5.8 / 5.9 | REPLAY |
| `prov.historical` | `#8A5A00` | `#E0B24F` | 5.5 / 7.7 | HISTORICAL |
| `prov.synthetic` | `#5A6570` | `#9AA6B2` | 5.5 / 6.1 | SYNTHETIC |
| `prov.unverified` | `#9C3D00` | `#F08A4B` | 6.3 / 6.1 | UNVERIFIED |
| `prov.unknown` | `#4A5A6A` | `#A9B6C3` | 6.6 / 7.4 | UNKNOWN / missing |
| `banner.sim.bg` / `.fg` | `#FFF0C2` / `#5C3D00` | `#3D3010` / `#F2D38A` | ≥ 7:1 | simulator / safety banners |
| `graph.grid` | `#DCE2E7` | `#2C3542` | — | grid (solid, never stipple) |
| `graph.axis` | `#4A5A6A` | `#A9B6C3` | 6.6 / 7.4 | axes, tick labels |
| `graph.series` | `#0B5F86`, `#9C3D00`, `#6B4FB3`, `#1A6B2D` | `#4FB3E0`, `#F08A4B`, `#A994E8`, `#62C878` | ≥ 5:1 | up to 4 series; also distinguished by marker shape ● ■ ▲ ◆ |
| `graph.gap` | `#B3261E` | `#FF7B72` | ≥ 6:1 | gap markers (small ✕ on the axis), never a line |

Rule: a test in `test_design_tokens.py` recomputes every contrast pair above, so palette edits can't silently
regress readability.

## 4. Typography, scale and accessibility

**Font resolution** (after the Tk root exists, once):

```python
PREFERENCE = ('Atkinson Hyperlegible', 'Atkinson Hyperlegible Next', 'Segoe UI', 'Noto Sans', 'DejaVu Sans')
families = {f.casefold(): f for f in tkinter.font.families(root)}
body_family = next((families[p.casefold()] for p in PREFERENCE if p.casefold() in families), None)
# None -> configure Tk named fonts only (TkDefaultFont keeps the platform default)
```

- Never bundle or require a font; record the chosen family in the About/Settings view.
- Monospace for raw hex/trace: `Cascadia Mono`, `Consolas`, `Noto Sans Mono`, `DejaVu Sans Mono`, then `TkFixedFont`.
- Reconfigure Tk's named fonts (`TkDefaultFont`, `TkTextFont`, `TkHeadingFont`, `TkMenuFont`, `TkFixedFont`)
  and create `XC90Body`, `XC90Small`, `XC90Heading`, `XC90Title`, `XC90Value` (tabular large value), `XC90Mono`.
  Widgets reference named fonts only, so a scale change re-renders everything.

**Type scale** (points at 100 %): small 10, body 11, heading 14 bold, title 18 bold, value 20 bold.

**Text scale:** a user setting from 100 % to 200 % in 25 % steps, stored per user. Font size =
`round(base_pt × scale)`. Treeview `rowheight` = `font.metrics('linespace') + round(8 × scale)`; padding and
spacing tokens multiply by the scale.

**High DPI on Windows:** before creating the root, optionally declare per-monitor DPI awareness through
`ctypes.windll.shcore.SetProcessDpiAwareness(2)`, falling back to `user32.SetProcessDPIAware()`, both in
`try/except`. Then set `tk scaling` from `root.winfo_fpixels('1i') / 72`. This only changes how Windows scales
the process window: no registry or system setting. Verify in the Windows 10 1809 VM at 100 % / 125 % / 150 %.
If it misbehaves, ship with the OS bitmap scaling (current behaviour) and the text-scale setting.

**Laptop layout:** design for 1366×768 and 1280×720 at 100 %, and 1920×1080 at 150 %. Minimum window
1024×640; tables and text areas take the remaining space with `grid` weights; no fixed pixel `wraplength`
(bind to `<Configure>`).

**Keyboard and focus:**
- every interactive widget is in the tab order;
- a 2 px `focus` ring via `ttk.Style.map(..., focuscolor=…)` and `highlightthickness`/`highlightcolor` for
  classic widgets;
- `Return` triggers the primary button, `Escape` closes panels and cancels jobs;
- `Ctrl+F` focuses table search;
- mnemonics (`underline=`) on primary buttons.

**Dyslexia-friendly text:**
- left-aligned body text, line length ≤ 90 characters in prose areas;
- no italics or all-caps for body text (badges may use short uppercase words);
- 1.4 line spacing in text widgets (`spacing1/spacing3`).

## 5. Provenance model

Model provenance as **independent dimensions**, not one enum; derive the badges from them.

```python
# design_tokens.py (pure, Python 3.8 grammar)
ORIGINS = ('live', 'replay', 'historical', 'synthetic', 'unknown')        # where the value came from
FRESHNESS = ('fresh', 'stale', 'not_applicable', 'unknown')              # only meaningful for live
VERIFICATION = ('verified', 'unverified', 'withheld', 'unknown')         # decoder/identity qualification
AVAILABILITY = ('value', 'missing', 'not_supported', 'not_interrogated', 'withheld')

def provenance(origin, freshness='not_applicable', verification='unknown', availability='value',
               reason='', observed_utc=None, source_ref=None): ...   # validates against the tuples

def present(value, unit, prov):
    """Return a display model: text, badges (ordered), tooltip, accessible_text.
    Rules (all tested):
    - availability != 'value' or value is None -> text '—', never 0; reason shown and spoken.
    - origin 'synthetic' -> 'SYNTHETIC' badge always first and never suppressed.
    - origin 'live' + freshness 'stale' -> 'STALE' replaces 'LIVE'.
    - verification 'unverified' adds 'UNVERIFIED' to any origin (e.g. HISTORICAL + UNVERIFIED).
    - verification 'withheld' -> text '—' with the withholding reason.
    - origin 'unknown' -> 'UNKNOWN' badge; value text still shown only if availability == 'value'.
    """
```

| Example | Badges | Text |
|---|---|---|
| Live PID 0x42 read 1.2 s ago | `LIVE` | `12.4 V` |
| Same value after 30 s | `STALE` | `12.4 V` |
| D904 from a saved Workbench report, catalog-qualified | `REPLAY` `UNVERIFIED` | `52 °C` |
| VIDA SQL freeze frame | `HISTORICAL` | raw value as exported |
| Simulator RPM | `SYNTHETIC` | `800 rpm` |
| DA07 | — | `—` "not decoded: payload shape unresolved" |
| CEM in a session where it wasn't queried | — | `—` "not interrogated" |

Badges: text label + shape glyph (● LIVE, ◐ STALE, ▶ REPLAY, ▲ HISTORICAL, ◇ SYNTHETIC, ◆ UNVERIFIED, ? UNKNOWN)
+ colour token. The accessible text spells the state out ("historical, unverified, 52 degrees Celsius").

## 6. Reusable components (`tk_design.py`)

| Component | API sketch | First adoption (0.1.60 / 0.7.2) | Notes |
|---|---|---|---|
| `apply(root, theme, scale)` | styles every ttk class, classic widgets via option DB, Text/Canvas defaults | Workbench and Collector start-up; theme toggle | replaces both existing theme functions |
| `Badge(parent, display_model)` | label with glyph + text + colour | voltage cards, offline TCM dashboard, timeline | never colour-only |
| `ValueCard(parent, title)` with `.update(display_model)` | title, value (XC90Value), unit, badges, reason line | Workbench voltage cards (replace two `tk.Label`s) | `—` for missing |
| `StatusLine(parent)` | icon + message with severity token | Research Center status, offline form | replaces ad-hoc `StringVar` labels |
| `InlineError(parent)` | `show(message)`, `clear()`, accessible | offline review form, Collector forms | only messages from a safe list |
| `ValidationPanel(parent)` | list of (state, message) rows: ✓ / ⚠ / ✕ | Collector task forms (inputs present, output path new) | no pop-ups |
| `JobProgress(parent, on_stop)` | determinate/indeterminate bar, message, Stop | offline review form; Collector run | wraps `OfflineJob` events |
| `EvidenceSelector(parent, label, filetypes, required)` | entry + Browse + validation state | offline review form; Collector file fields | consistent required/optional marking |
| `SearchableTable(parent, columns)` | Treeview + filter entry + sort on header + zebra rows | Workbench readings table, Collector task history | keeps Treeview; no new widget toolkit |
| `EmptyState(parent, title, reason, action=None)` | centred message + optional button | timeline "no qualified values", empty tables | distinguishes empty vs unavailable |
| `graph_style(theme)` | returns grid/axis/series/gap colours and fonts | `timeline_ui.py`, `graph_ui.py`, live graph | solid grid lines; gaps break lines and get ✕ markers |

Incremental adoption rules:
1. Each component is introduced together with **one** existing screen that uses it; no global rewrite.
2. Public behaviour of existing workflows (buttons, enable/disable rules, exports) is unchanged and covered by the
   existing tests.
3. Components never call transport, session or service code; they receive display models.

## 7. Theme-aware graphs

- Background `surface`; grid `graph.grid` (solid 1 px); axes and tick labels `graph.axis`; title `text`.
- Series colours from `graph.series[i]` **and** distinct marker shapes; a legend whenever there is more than one
  series.
- Gaps: break the line, draw a small `graph.gap` ✕ on the x-axis at each gap, and show "n gaps" in the caption.
  Never interpolate.
- The x-axis label states the time basis ("Sweep-start elapsed (s)" or "Sample time (UTC)").
- Missing series: `EmptyState` with the reason; no empty axes.
- Redraw on theme or scale change (bind to a virtual event `<<XC90ThemeChanged>>`).

```
┌ Oil temperature (D904) ─ REPLAY ◆UNVERIFIED ─────────────────────────────── synthetic example ┐
│ 60 ┤                      ■──■                                                                │
│ 50 ┤   ■──■──■     ■                     ■──■                                                 │
│ 40 ┤                                                                                          │
│    └──────┬─────────✕──────────────┬────────────✕─────────────┬──────── Sweep-start elapsed (s) │
│           0                        60                         120          2 gaps · 38 of 42   │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

## 8. Collector workflow grouping (0.7.2)

**UI change:** a left list of groups; selecting a group shows its tasks as a list with one-line descriptions; the
existing per-task form renders on the right unchanged. An **"All tasks (legacy)"** group keeps today's flat
alphabetical list. The existing `TASKS` dictionary, `build_args`, the run pipeline and presets are unchanged.

| Group | Tasks (exact existing names) |
|---|---|
| Capture | Live capture · Associate Workbench exports · Build unified session |
| Verify | Check capture / SQL archive · Check service archive · Check associated exports · Check unified session · Environment health |
| VIDA SQL | VIDA SQL research · Service documents · Service title search · Extract referenced illustrations |
| Research | SQL-backed diagnostic intelligence · Volvo fault coverage · Body variant review · Coverage review · Trace index · Discover service dependencies · Recorded REM / DIM |
| Compare | VIDA readout comparison · Post-drive / service readiness · Compare service evidence |
| Transmission | *(view of)* SQL-backed diagnostic intelligence — transmission dashboard and timeline output |
| Service evidence | Manufacturer service evidence · Service recovery review · ECM candidate audit acceptance · Review active service audit · Build active service bundle · Service operation plan · DIM service reminder research · Guided measurement worksheet · Verify completed worksheet |
| Export | Sharing summary |

Data structure (new module `data-collector/task_groups.py`, Collector-only, no Tk):

```python
GROUPS = (
    ('Capture', ('Live capture', 'Associate Workbench exports', 'Build unified session')),
    # … as in the table …
)
ALIASES = {'Transmission': ('SQL-backed diagnostic intelligence',)}   # shown in more than one group
LEGACY = 'All tasks (legacy)'
```

**Task-mapping regression test** (`test_task_groups072.py`, no Tk):
- every key of `research_center.TASKS` appears in exactly one primary group (aliases excluded);
- no group names an unknown task;
- the legacy group lists exactly `sorted(TASKS)`;
- group order and names are stable (snapshot);
- the transport-free rule: `task_groups.py` imports nothing.

Collector checklist panel (capture status) is **not** part of 0.7.2; grouping first, checklist later.

## 9. Static examples (synthetic)

**ValueCard (light theme, 125 % scale):**

```
┌ Adapter supply ─────────────────────┐   ┌ ECM supply (PID 42) ──────────────────┐
│ 12.4 V                              │   │ —                                     │
│ ● LIVE · 1.2 s ago                  │   │ ? UNKNOWN · not sampled this session  │
└─────────────────────────────────────┘   └───────────────────────────────────────┘
```

**Offline review form with InlineError, ValidationPanel and JobProgress:**

```
┌ Offline transmission review ───────────────────────────────────────────────────────┐
│ VIDA log or Collector ZIP *  [ D:\Evidence\synthetic-session.zip      ] [Browse…]  │
│ VIDA SQL ZIP *               [                                        ] [Browse…]  │
│ Workbench JSON (optional)    [ D:\Evidence\synthetic-report.json      ] [Browse…]  │
│ Log session  [1]   Complete readout [1]   SQL readout ID (optional) [  ]           │
│ ✕ VIDA SQL ZIP is required for the transmission review.                            │
│ ✓ Source file found   ✓ Session and readout are positive integers                  │
│ ▓▓▓▓▓▓░░░░░░  Validating catalog dataset 7/31                        [Stop]        │
│                                                    [Analyze (Enter)] [Close (Esc)] │
└────────────────────────────────────────────────────────────────────────────────────┘
```

**Collector grouped navigation:**

```
┌ XC90 Data Collector 0.7.2 ─────────────────────────────────────────────────────────┐
│ Groups            │ Research                                                       │
│  Capture          │  ▸ SQL-backed diagnostic intelligence  — offline catalog …     │
│  Verify           │    Volvo fault coverage                — semantic fault …      │
│  VIDA SQL         │    Body variant review                 — …                     │
│ ▸Research         │ ───────────────────────────────────────────────────────────── │
│  Compare          │ (existing task form, unchanged)                                │
│  Transmission     │                                                                │
│  Service evidence │                                                                │
│  Export           │ ✓ Ready                                        [Run selected]  │
│  All tasks (legacy)                                                                │
└────────────────────────────────────────────────────────────────────────────────────┘
```

## 10. Tests and acceptance for this milestone

| Test | Runs without Tk | Checks |
|---|---|---|
| `test_design_tokens.py` | yes | both themes define identical keys; all contrast pairs ≥ thresholds; `present()` rules (unknown never 0, synthetic always badged, stale replaces live, historical+unverified) |
| `test_tk_design.py` | skips | `apply()` for both themes and 100/150/200 % scale; named fonts exist; rowheight grows with scale; fallback when no preferred family |
| `test_task_groups072.py` | yes | mapping rules in §8 |
| existing suites | — | unchanged results; counts updated only by new tests |
| release builder | yes | new files inventoried; R59-01 unlisted-file rule passes |

Manual Windows acceptance:
- both themes at 100 % and 150 % text scale;
- keyboard-only walkthrough of the offline review form and Collector groups;
- the font actually chosen;
- DPI behaviour at VM scaling 100 % / 125 %.
