---
name: capture-plan
description: Prepare a step-by-step checklist for a vehicle or VIDA capture session with the Data Collector (including sessions where VIDA performs a service action such as a DTC clear). Produces a plan; never operates the vehicle or VIDA.
---

# Capture plan

The owner runs every step; the assistant only writes the plan. Base it on
`data-collector/NEXT_TEST_SESSION.md` and the latest `docs/agents/HANDOFF.md`.

Always include:

1. **Goal and stop conditions.** One question the capture should answer. Stop on warnings,
   falling voltage, unexpected module behaviour, or a capture that is clearly not recording.
2. **Vehicle conditions.** Battery support, Park, parking brake, ignition state, engine
   running outdoors only, one diagnostic application at a time.
3. **Logging preflight.** Confirm the Mongoose driver debug log (`MonProJLR_*.txt`) grows once
   VIDA connects. If it doesn't, the capture holds no wire-level traffic.
4. **Collector checkpoints.** Start the Collector and wait for the baseline. Use `m <label>`
   right before and right after the action of interest, so it lands in its own small chunk.
   Files over 32 MiB are stored tail-only; keep a separate private copy of the driver log.
5. **Before and after evidence.** For anything that changes vehicle state (a VIDA clear, a
   reset), save a full VIDA readout with freeze frames and printouts **before** the action,
   do the narrowest scope VIDA offers, then do a fresh readout afterwards. Finish with one
   SQL research export so `fault-history readout-diff` can compare the two readouts.
6. **After the session.** `q`, then `CHECK_ARCHIVE.bat`; note tail-only or unstable warnings.
   Copy the outputs into `private/inbox/`, and add only the files to analyze to
   `private/approved-inputs.txt`.
7. **Sharing.** Run `scan-sensitive` on anything that might leave the machine. Capture ZIPs and
   driver logs contain VINs and adapter serials.

A capture of a service action is evidence. It doesn't approve adding that action to
Workbench; see AGENTS.md rule 1.
