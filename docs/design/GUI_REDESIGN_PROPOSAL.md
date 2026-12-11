# GUI redesign proposal: Workbench and Collector

Claude, 2026-12-11. Design recommendation only; it authorizes no implementation, dependency, transport
or vehicle operation. All values, codes and identities in wireframes are **synthetic** examples. Baseline reviewed: `d24e96e`
(Workbench 0.1.57, Collector 0.6.9).

## 1. Current interface assessment

Observed by launching both applications offline under Xvfb at 1366×768 with Python 3.14 and Tk 9.0, and by
reading the source.

**Workbench**
- One fixed main window (about 1060×668, not maximised) with a large header, a yellow mode banner, interface
  and bit-rate selectors, two voltage read-outs, five stacked status lines, and eight tabs (Engine readings,
  Engine codes, Volvo diagnostics, CEM/Body, Modules, Session review, Connection trace, Coverage).
- The "Session review" tab has grown into a button wall (about 40 actions in rows). An "Integrated workspace"
  window opens a second hub with about 18 more launchers.
- Across 22 modules the application creates **31 separate `Toplevel` windows**, **119 buttons** and **204
  modal dialog/messagebox call sites**. Recent features (fault coverage, TCM dashboard) are reached through
  chains of up to six modal dialogs.
- Fonts are hard-coded to "Segoe UI" in many places and fall back unpredictably on Linux; graph canvases use
  fixed colours and ignore the dark theme.
- Strengths worth keeping: explicit SIMULATOR/hardware banner, per-reading age and "Stale" state, absent
  values shown as unknown, controls disabled while busy or connected.

**Collector (Research Center)**
- One window: a drop-down of **32 tasks** in a flat list, a per-task form, an output log, Run, and five footer
  buttons (presets, history, archives, theme).
- The task names mix capture, verification, research, comparison and service-evidence concerns, so the user
  must already know which tool to pick.

**Root cause:** features are added as new buttons or windows instead of into a stable information
architecture. The fix is structural (navigation + controllers), not cosmetic.

## 2. Design principles

1. **One window, persistent navigation.** Workspaces replace pop-up windows; dialogs only for file pickers and
   explicit confirmations.
2. **Provenance on every value.** Each displayed value carries a source badge:

   | Badge | Meaning |
   |---|---|
   | `LIVE` | Read from the adapter in this connection, within its freshness window |
   | `STALE` | Live value older than its freshness window |
   | `REPLAY` | From a recorded replay or saved Workbench session |
   | `HISTORICAL` | From VIDA SQL / VIDA logs; operator-selected, not VIN-verified unless stated |
   | `SYNTHETIC` | Simulator or test fixture |
   | `UNVERIFIED` | Catalog-backed candidate without physical corroboration |
   | `—` (unknown) | Missing, not supported, not interrogated, or withheld; the reason is shown on hover/focus |

   Badges always combine **text + shape + colour**, never colour alone.
3. **"No faults" is a result, "not checked" is not.** Module rows show *Not interrogated*, *No response*,
   *No faults reported (mask XX)*, or *N faults*. Never blank.
4. **Never imply simultaneity.** Graphs label the time axis "sweep start (s)", break lines at gaps, and never
   interpolate.
5. **Restricted actions stay restricted.** Service actions live only in a separate, visibly gated area with the
   existing guards; the redesign adds no new route to them.
6. **Garage readability.** Large type, high contrast, generous targets, keyboard-first.

## 3. Workbench information architecture

The ten requested workspaces fit the code, with two adjustments: **Live Data** and **ECU Inventory** use the
existing transport/session features; **Session Review** and **Reports and Exports** absorb most of today's
button wall and the Integrated-workspace hub.

| # | Workspace | Absorbs today's features |
|---|---|---|
| 1 | Vehicle Overview | header, banner, voltage cards, latest session/fault summary |
| 2 | Diagnostics & Fault Codes | Engine codes, Volvo diagnostics, CEM/Body faults, fault investigation, fault coverage, post-drive recurrence |
| 3 | Live Data | Engine readings, recording setup, adaptive polling, graphs |
| 4 | Transmission (TF-80SC) | TCM temperature, TCM recording/compare, TCM parameter summary, offline TCM dashboard, timeline |
| 5 | ECU Inventory | Modules tab, network explorer, variant/catalog matching |
| 6 | Maintenance & Service History | maintenance center, reliability, service library/catalog, repair comparisons |
| 7 | Session Review | review/compare JSON, VIDA log inspection, debug logs, connection trace, coverage |
| 8 | VIDA Research | knowledge DB, SQL import/search/history, definition audit, measurement library |
| 9 | Reports & Exports | JSON/CSV export, saved summaries, acceptance summary |
| 10 | Settings & Adapter | interface/driver selection, bit rate, theme, scale, data locations, runtime preflight results |

A separate, collapsed **Service (restricted)** entry at the bottom of the sidebar shows the existing gated
emissions-clear flow and interlock status only. It is disabled with an explanation whenever the guard refuses.

### 3.1 Application shell (all workspaces)

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│ XC90 Workbench   ● REPLAY  session 2026-12-01 20:15 (saved file)     Adapter: not connected │
│                  Battery 12.6 V ▲HISTORICAL   Voltage guard: ✕ below 12.2 V   [Theme] [?]  │
├───────────────┬──────────────────────────────────────────────────────────────────────────┤
│ ▸ Overview    │                                                                          │
│   Diagnostics │                       (workspace content area)                           │
│   Live data   │                                                                          │
│   Transmission│                                                                          │
│   ECU inventory                                                                          │
│   Maintenance │                                                                          │
│   Session rev.│                                                                          │
│   VIDA research                                                                          │
│   Reports     │                                                                          │
│   Settings    │                                                                          │
│ ───────────── │                                                                          │
│   Service ⚿   │                                                                          │
├───────────────┴──────────────────────────────────────────────────────────────────────────┤
│ Ready · Background job: none · Last action: opened saved session (synthetic)  [Stop]       │
└──────────────────────────────────────────────────────────────────────────────────────────┘
```

- **Mode indicator** (top left) is one of `HARDWARE · CONNECTED`, `HARDWARE · DISCONNECTED`, `SIMULATOR`,
  `REPLAY`, `OFFLINE REVIEW`, with distinct shape + colour + text; it never disappears.
- **Status bar** shows the background job, progress and a single Stop. All long work (catalog loads, reviews,
  imports) runs on the worker thread and reports here instead of blocking the window.
- Sidebar items are focusable with arrow keys; `Ctrl+1…0` jumps to workspaces; `F6` cycles sidebar ↔ content
  ↔ status bar.

### 3.2 Vehicle Overview

```
┌ Vehicle ─────────────────────────────┐ ┌ Adapter & mode ─────────────────────────────────┐
│ 2007 XC90 3.2 AWD · B6324S · TF-80SC │ │ Mode   REPLAY (saved session)                   │
│ VIN   vin-sha256:3f9a…  ▲HISTORICAL  │ │ Driver monpj432.dll · x86 · process 32-bit      │
│ Profile user-selected (not verified) │ │ Link   not connected                            │
└──────────────────────────────────────┘ └─────────────────────────────────────────────────┘
┌ Battery & charging ──────────────────┐ ┌ Faults (latest readout) ────────────────────────┐
│ Adapter supply  11.8 V  ◇SYNTHETIC   │ │ ECM  U0000-00  recurring 2/3     ◇SYNTHETIC     │
│ ECM PID 42      11.9 V  ◇SYNTHETIC   │ │ UEM  0000      present           ◇SYNTHETIC     │
│ ✕ below service guard 12.2 V         │ │ TCM  —  no faults reported (mask 20)            │
│ Charging trend: [mini graph, gaps]   │ │ CEM  —  not interrogated in this session        │
└──────────────────────────────────────┘ └─────────────────────────────────────────────────┘
┌ ECU discovery ───────────────────────┐ ┌ Transmission ───────────────────────────────────┐
│ 17 exact · 2 unresolved (CEM) · 0 ⚠  │ │ ATF temp  52 °C  ◆UNVERIFIED candidate (D904)   │
│ [Open ECU inventory]                 │ │ Last recording run: none qualified              │
└──────────────────────────────────────┘ └─────────────────────────────────────────────────┘
┌ Maintenance ─────────────────────────┐ ┌ Recent sessions ────────────────────────────────┐
│ Next: ATF inspection  due 210 000 km │ │ 2026-12-08  Workbench export  synthetic sample  │
│ Last: battery check 2026-12-02       │ │ 2026-12-01  VIDA readout      historical        │
└──────────────────────────────────────┘ └─────────────────────────────────────────────────┘
```

Every card shows its source badge and timestamp; missing values show `—` with a reason, never zero.

### 3.3 Diagnostics & Fault Codes

```
┌ Filters: [All modules ▾] [Status: any ▾] [Source: all ▾] [Search code/description……] ─────┐
├ Modules ───────────────────────┬ Faults for ECM (0x10) ───────────────────────────────────┤
│ ECM  0x10  2 faults            │ Code      Description (synthetic)   Status   Seen  Source │
│ TCM  0x18  no faults (mask 20) │ U0000-00  Example communication     raw 00   2/3   SYN    │
│ CEM  0x40  not interrogated    │ P0000     (generic, mode 03)        stored   1/1   SYN    │
│ UEM  0x47  1 fault             ├──────────────────────────────────────────────────────────┤
│ DEM  0x1A  no response         │ Detail · U0000-00                                        │
│ …                              │  Recurrence: present day 1 · absent day 2 · present day 3│
│                                │  Freeze frame (historical, cross-checked): 6 parameters  │
│                                │  Status identifiers / counters: raw values, undecoded    │
│                                │  Evidence: VIDA log session 1 · SQL readout 5 (operator) │
│                                │  [Compare before/after]  [Open evidence]  [Export]       │
└────────────────────────────────┴──────────────────────────────────────────────────────────┘
```

- Module list states are exactly: *N faults*, *No faults reported (mask)*, *No response*, *Not interrogated*,
  *Withheld (reason)*.
- Generic (mode 03/07) and Volvo-specific records are separate columns of provenance, not merged.
- Before/after comparison opens in the same workspace as a split view, not a new window.

### 3.4 Transmission (TF-80SC)

```
┌ Identity: TCM 30774456 AB · SW 31216194 AB · variant 1323 ✓exact · config 971 ✓ ─────────────┐
├ Run: [Run 3 · 2026-12-02 · 42 sweeps ▾]  Compare with: [none ▾]   Parameters: [■D904 ■D905 □DA00]│
├ Latest qualified values ───────────────────────────────────────────────────────────────────────┤
│ ATF temperature    52 °C     ◆UNVERIFIED · sweep 118 · big-endian assumed (synthetic)         │
│ Output speed       —         not recorded in this run                                         │
│ Input speed        —         not recorded in this run                                         │
│ Actual ratio       —         withheld: all-ones value (meaning unresolved)                     │
│ Expected ratio     —         withheld: all-ones value (meaning unresolved)                     │
│ Expected gear      —         not recorded in this run                                         │
│ Converter slip     —         not decoded: DA07 payload shape unresolved                        │
├ Graph (x = sweep start, s; lines break at gaps; no interpolation) ────────────────────────────┤
│  60 ┤            ●──●                                                                         │
│  50 ┤   ●──●──●        ●   (gap)    ●──●                                                      │
│  40 ┤                                                                                         │
│     └──────────────────────────────────────────────────── 0 … 180 s                           │
├ Completeness: 42 sweeps · 38 with D904 · 4 missing · 0 duplicates removed · ring: 0 dropped ───┤
│ [Export report]   Limitations: candidates only; not simultaneous; not operating limits         │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

- Values from different DIDs in one sweep are shown with their own sweep numbers; no "snapshot" implies
  simultaneity.
- Unresolved parameters (DA07, D912, E310, DF04) are listed with their reason, not hidden and not zero.

### 3.5 Other Workbench workspaces (summary)

- **Live Data:** group picker, measurement table with age/state, one large graph with selectable series,
  recording controls in a toolbar; recording conditions in a side panel instead of a dialog.
- **ECU Inventory:** table of targets with identity requests, diagnostic part, classification
  (*exact / conflict / recorded fallback / near-match / unresolved*), and catalog candidates; fallback rows
  are visibly distinct and labelled "not an exact match".
- **Maintenance:** job list + detail form in one pane; linked evidence and repair comparisons as tabs.
- **Session Review:** file/session list on the left, rendered review on the right, compare as split view.
- **VIDA Research:** search box over imported metadata, import history, definition audit; long imports run
  as background jobs.
- **Reports & Exports:** one place for every export with destination, format and privacy check results.
- **Settings & Adapter:** driver list with registry view and architecture, preflight report, theme, text
  scale, data directories, and the read-only interlock status.

## 4. Collector information architecture

Keep the Collector an **evidence companion**: it gathers, verifies, researches and exports; it never becomes
a second diagnostic client.

```
┌ XC90 Data Collector ─ ● CAPTURE RUNNING  checkpoint 7 · 00:12:41 · 48 files · 31.2 MiB ─────────┐
├───────────────┬────────────────────────────────────────────────────────────────────────────────┤
│ ▸ Capture     │ Session checklist                                     Output: D:\Evidence\…    │
│   Verify      │  ✓ Baseline checkpoint            ✓ Driver log growing (byte growth)          │
│   VIDA SQL    │  ✓ VIDA log found                 ⚠ Driver log 24 MiB — tail-only risk         │
│   Research    │  □ Workbench JSON associated      □ Workbench CSV associated                   │
│   Compare     │  □ Before readout marked          □ After readout marked                       │
│   Transmission│ ──────────────────────────────────────────────────────────────────────────────  │
│   Service ev. │ [Mark checkpoint…] [Screenshot in 5 s] [Note…]          [Finish & verify]      │
│   Export      │ Recent events: 20:13:44 checkpoint 7 "after clear" · 20:12:46 readout found    │
└───────────────┴────────────────────────────────────────────────────────────────────────────────┘
```

| Group | Tasks (from today's 32) |
|---|---|
| Capture | Live capture, Associate Workbench exports, Build unified session |
| Verify | Check capture / SQL archive, Check service archive, Check associated exports, Check unified session, Environment health |
| VIDA SQL | VIDA SQL research, Service documents, Service title search, Extract referenced illustrations |
| Research | SQL-backed diagnostic intelligence, Volvo fault coverage, Body variant review, Coverage review, Trace index, Discover service dependencies |
| Compare | VIDA readout comparison, Post-drive / service readiness, Compare service evidence |
| Transmission | Transmission timeline and TCM inventory (from SQL-backed intelligence) |
| Service evidence | Manufacturer service evidence, Service recovery review, ECM candidate audit acceptance, Review active service audit, Build active service bundle, Service operation plan, DIM service reminder research, Guided measurement worksheet, Verify completed worksheet, Recorded REM / DIM |
| Export | Sharing summary, sanitized evidence export, CANExplorer-compatible export (future) |

Each group page shows: inputs as one form, a **validation panel** (what will be read, privacy warnings),
progress, results with *actionable* warnings, and the output directory with "open folder".

## 5. Shared visual language

| Token | Light | Dark | Use |
|---|---|---|---|
| `bg` | #F5F7F9 | #161B22 | window |
| `surface` | #FFFFFF | #1F2630 | cards, tables |
| `text` | #14212E | #E6EDF3 | body text (≥ 7:1 on surface) |
| `muted` | #4A5A6A | #A9B6C3 | secondary text (≥ 4.5:1) |
| `accent` | #0B5F86 | #4FB3E0 | focus, selection, links |
| `live` | #1E7B34 ● | #57C46F ● | LIVE badge |
| `replay` | #6B4FB3 ▶ | #A994E8 ▶ | REPLAY |
| `historical` | #8A5A00 ▲ | #E0B24F ▲ | HISTORICAL |
| `synthetic` | #5A6570 ◇ | #9AA6B2 ◇ | SYNTHETIC |
| `unverified` | #9C3D00 ◆ | #F08A4B ◆ | UNVERIFIED |
| `danger` | #B3261E ✕ | #FF7B72 ✕ | guards, refusals |

- **Typography:** Atkinson Hyperlegible (OFL, designed for low-vision legibility and well suited to dyslexic
  readers) where installed; fall back to Segoe UI on Windows, Noto Sans on KDE, then the Tk default. Body
  11 pt, tables 11 pt with 1.4 row height, headings 14/18 pt; tabular figures for values; never all-caps body.
- **Spacing:** 8 px grid; 16 px panel padding; minimum target 32 px high.
- **Both applications** use the same tokens, badges, status bar and sidebar pattern; the Collector uses a
  different accent so the two are never confused.

## 6. Accessibility

- Keyboard: full tab order, visible focus ring, sidebar arrow navigation, `Ctrl+F` search in tables, `Esc`
  closes panels, `Ctrl+Enter` runs the primary action.
- Scaling: a user text-scale setting (100–200 %) and Tk scaling from the DPI on Windows (declare per-monitor
  DPI awareness before creating the root window — verify on Windows 10 1809).
- Colour: badges never rely on colour alone; contrast targets above; no information in tooltips only.
- Dyslexia: left-aligned text, short lines (≤ 90 characters in prose areas), no justified or italic body text.
- Errors: plain-language, specific, with the next action ("Choose a SQL research ZIP exported by the
  Collector").

## 7. Toolkit decision matrix

Rows assume the current constraint: **direct J2534 runs in a 32-bit Python 3.14 process** because the vendor
DLL is x86. Items marked *verify* need an owner/assistant check before any decision.

| Criterion | Tk/ttk refactor | ttkbootstrap | CustomTkinter | PySide6 (LGPL) | PyQt6 (GPL) | Local browser UI |
|---|---|---|---|---|---|---|
| Runs in 32-bit Python 3.14 | Yes (stdlib) | Pure Python over Tk; image support needs Pillow — *verify* 32-bit 3.14 wheel | Pure Python over Tk; *verify* deps | **No** (no 32-bit Windows Qt 6 builds) | **No** | Yes (stdlib server) |
| Windows 10 1809 | Yes | Yes | Yes | *verify* Qt version support | *verify* | Yes (browser) |
| Native CachyOS | Yes (`tk` package) | Yes | Yes | Yes | Yes | Yes |
| Licence | PSF | MIT | MIT | LGPL-3 (dynamic linking obligations) | GPL-3 or commercial | own code |
| Dependencies | none | 1–2 | 2–3 | large (~200 MB) | large | none to a JS bundle |
| Tables/trees | `ttk.Treeview` (adequate) | themed Treeview | **no table widget** | excellent (model/view) | excellent | good (HTML) |
| Graphing | custom Canvas (current) | same | same | QtCharts / custom | same | SVG/canvas |
| Accessibility | limited screen-reader support | same as Tk | same as Tk | good (platform a11y) | good | good (if built carefully) |
| Responsiveness | good with worker threads | same | same | good | good | good, extra process |
| Testability | Xvfb; modest | same | same | pytest-qt (extra dep) | same | HTTP-level tests |
| Packaging | trivial (current ZIP) | small | small | heavy; separate x64 runtime | heavy | trivial, but a local server is a new attack surface |
| Migration effort | low, incremental | low | medium (rewrite tables) | high | high | high |
| Long-term value | medium | medium | low | high | high (licence cost) | medium |

## 8. Recommendation

1. **Now (0.1.58 → 0.1.6x): refactor on Tk/ttk.** It is the only option that runs inside the 32-bit J2534
   process today with no new dependency. Build the shell (sidebar, mode indicator, status bar, badges,
   tokens) and move features into workspaces behind **controllers and view-models**. Do not adopt
   CustomTkinter (no table widget) and treat ttkbootstrap as optional cosmetics only after verifying its
   32-bit dependencies.
2. **Later (0.2.x): PySide6 x64 front end**, matching the owner's stated preference, **only after** two
   separately approved prerequisites: (a) the presentation layer depends only on controllers/view-models, and
   (b) an isolated x86 worker (design research approved; implementation not approved) owns the J2534 DLL.
   PySide6 cannot load in the 32-bit process, so it must never be introduced before (b).
3. **Not recommended:** PyQt6 (licence), a local browser UI (adds a network-facing server and a second
   technology stack for little gain over Qt).

This keeps today's transport behaviour unchanged and makes the eventual Qt step a view swap rather than a
rewrite.

## 9. Migration strategy

| Stage | Change | Rollback |
|---|---|---|
| G0 | Design tokens, font fallback, text scale, badge widget; no layout change | Revert one module |
| G1 | Extract controllers/view-models for Overview, Diagnostics, Transmission (no UI change yet) | Old UI still calls the same functions |
| G2 | New shell window with sidebar; existing tabs embedded as workspaces; legacy windows still reachable from "More" | Settings switch to legacy layout for one release |
| G3 | Replace pop-up windows/dialog chains workspace by workspace; background job runner | Per-workspace |
| G4 | Collector grouped navigation and capture checklist | Legacy task list behind "All tasks" |
| G5 | (separately approved) PySide6 x64 views over the same view-models, with the x86 worker | Tk build continues to ship |

## 10. Architectural risks

- Building a new UI before extracting controllers would duplicate logic and break the review path; G1 must
  precede G2.
- A Qt front end without an approved isolated worker is impossible for J2534 use and must not be attempted.
- Hidden coupling: `Application.finish()` sequences service flows; moving it must preserve the existing
  guards, confirmations and interlock checks exactly (protected files untouched).
- Background jobs must keep the single-worker rule for adapter access; offline analysis can use a separate
  job runner, but never the adapter.
