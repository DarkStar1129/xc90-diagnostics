---
name: handoff
description: Update docs/agents/HANDOFF.md so the next assistant (Claude or ChatGPT) or the owner can continue - what changed, what was verified, what is open, and owner decisions. Use at the end of every work session.
---

# Handoff

Edit `docs/agents/HANDOFF.md`. Keep it under about 150 lines: replace stale entries rather
than appending forever, and move finished items to "Recently done" (keep the last ~10).

Update these sections:

1. **Current milestone**, with its acceptance checks and which ones pass.
2. **Recently done**: date, assistant (Claude/ChatGPT), branch or PR, one line each.
3. **Verified vs unverified**: commands run and results. Separate "tested offline here" from
   "owner-reported vs logged Windows 10/11 Python 3.14 acceptance / CachyOS hardware / vehicle".
4. **Open questions for the owner**: decisions only the owner can make.
5. **Owner decisions**: approvals with date, quoted briefly. Required before any vehicle-write
   work (AGENTS.md rule 1).
6. **Next suggested step**: one small PR, with files and tests.

Never put VINs, serials, raw log excerpts, SQL rows or private file contents in this file. It
is committed to git. Refer to private material by summary filename only.
