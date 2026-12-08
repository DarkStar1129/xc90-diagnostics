# Using ChatGPT with this project

The rules are the same for every assistant: `AGENTS.md` at the repository root.

## ChatGPT with repository access (Codex, or ChatGPT with the GitHub connector)

Codex reads `AGENTS.md` automatically. With the GitHub connector, start the chat with:

> Read AGENTS.md, docs/agents/HANDOFF.md and docs/agents/LINUX_NATIVE.md in
> DarkStar1129/xc90-diagnostics before answering. The procedures in .claude/skills/*/SKILL.md
> apply to you too. End by giving me an updated HANDOFF.md section.

The skills are plain Markdown; ChatGPT can follow them as written. The new Windows target is Python 3.14 x86 for direct Mongoose Workbench, Python 3.14 x64 for Collector and offline Workbench CLI/testing. Legacy baseline: `4841391`. Start from current main; do not reapply old release patches.

## ChatGPT without repository access (plain chat)

1. Paste `AGENTS.md` (or attach it) and the current `docs/agents/HANDOFF.md`.
2. Share data only as helper output from `private/summaries/`. Run first:
   ```sh
   python3 tools/evidence/xc90_evidence.py scan-sensitive <file-you-plan-to-share>
   ```
   Exit code 1 means it found VIN-like strings, serial labels or emails (shown masked).
3. Don't upload raw capture ZIPs, driver logs, SQL research ZIPs, screenshots or service
   document bodies unless you've decided that specific file is OK to share. They contain your
   VIN and adapter serial.

## Splitting work between Claude and ChatGPT

- One assistant owns a branch or PR at a time; the other reviews it.
- Each session starts by reading `HANDOFF.md` and ends by updating it.
- Disagreements go into "Open questions for the owner" in `HANDOFF.md`; you decide.
- Claims about the vehicle, VIDA behaviour or J2534 timing need evidence (a summary file, a
  VCC document or a test). An unverified statement from either assistant isn't a source.
