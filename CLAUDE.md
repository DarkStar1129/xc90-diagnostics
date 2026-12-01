@AGENTS.md

## Claude-specific notes

- Skills in `.claude/skills/` load on demand; invoke them by name (for example `/fault-history`).
- `.claude/settings.json` denies file reads of `private/inbox/**`. Treat that as a guardrail,
  not permission to reach the same files another way.
- Prefer the evidence helper's Markdown output over reading large files. Keep summaries short.
- When unsure whether a change touches a vehicle write path, stop and ask the owner.
