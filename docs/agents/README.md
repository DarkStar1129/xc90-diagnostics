# AI assistant kit

How Claude and ChatGPT work on this project without raw vehicle data leaving your control.

## What's here

| Path | Purpose |
|---|---|
| `AGENTS.md` | Shared rules for every assistant (read automatically by Claude Code via `CLAUDE.md`, and by Codex) |
| `CLAUDE.md` | Imports `AGENTS.md`, plus a few Claude-specific notes |
| `.claude/skills/` | Seven procedures: evidence summary, fault history, service docs, repair case, capture plan, code change, handoff |
| `.claude/settings.json` | Guardrails: Claude can't read `private/inbox/`, force-add or force-push |
| `tools/evidence/xc90_evidence.py` | Read-only helper that turns approved exports into sanitized Markdown |
| `docs/agents/HANDOFF.md` | Living state shared between assistants (committed; no private data) |
| `docs/agents/LINUX_NATIVE.md` | Plan and capability matrix for running Workbench natively on CachyOS |
| `docs/agents/CHATGPT.md` | How to use ChatGPT with the same rules |

## Data flow

```
Windows machine with VIDA + Collector          CachyOS laptop (this repo)
-------------------------------------          ------------------------------------------
Collector capture ZIP, SQL research ZIP,  -->  private/inbox/            (raw; git-ignored;
Workbench JSON, driver logs, printouts         (copy by USB/shared folder) assistants don't open)
                                                  |  you list approved files in
                                                  v  private/approved-inputs.txt
                                               tools/evidence/xc90_evidence.py
                                                  |  read-only, validates hashes,
                                                  v  hashes VINs, drops workshop IDs and traces
                                               private/summaries/*.md    (assistants read these)
                                                  v
                                               private/cases/*.md        (repair cases)
```

Nothing under `private/` is committed (`.gitignore`). Assistants work from summaries, and
the code changes they make are tested against synthetic fixtures.

## First-time setup on the CachyOS laptop

```sh
mkdir -p private/inbox private/summaries private/cases
printf '# One path per line, relative to the repo root.\n' > private/approved-inputs.txt
python3 tools/evidence/xc90_evidence.py --help
(cd tools/evidence && python3 -m unittest -v test_xc90_evidence)
```

For Workbench's GUI and GUI tests on CachyOS, install Tk:

```sh
sudo pacman -S --needed tk
```

## Typical sessions

- **After a VIDA session:** copy the exports to `private/inbox/`, add the ones to analyze to
  `approved-inputs.txt`, then ask: "use evidence-summary and fault-history on the new archive".
- **Before a capture:** "use capture-plan for <goal>".
- **Feature work:** "use workbench-change for <feature>"; the assistant finishes with `handoff`.

## Relationship to volvo-vida-claude

This kit adapts ideas from [tomekness/volvo-vida-claude](https://github.com/tomekness/volvo-vida-claude)
(MIT License, © 2026 tomekness): readouts as structured records, a per-code fault history,
document search before repair work, a repair log, and the rule that every vehicle fact needs a
source. No code was copied. It deliberately does **not** adopt that project's committing and
pushing of raw scans, screenshots and printouts; its driving of a VIDA VM by keystroke
injection; or its disabled SSH host-key checking. VIDA stays a separate Windows application
that you operate; the Collector gathers its outputs.
