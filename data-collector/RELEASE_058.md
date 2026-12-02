# Collector 0.5.8 — Manufacturer service research

Base: released Collector 0.5.7. Standard library, Python 3.8 grammar-compatible. No new vehicle requests, PowerShell or SQL query changes; existing SQLCMD default remains.

## Research Center

- Manufacturer service evidence: choose an original MonProJLR TXT log or finalized capture ZIP and a new JSON output. Detects the specific high-speed/low-speed DTC-clear and DIM SRI reset messages observed in VIDA, associates same-channel/target acknowledgments, counts pending replies, and flags missing/unconfirmed/negative responses. Inventory is counts by protocol, channel, CAN ID family and first recognizable service byte (unknown for unsupported raw framing). All non-allowlisted traffic is labeled write-class/unknown, not necessarily a write. No payload bytes, arbitrary CAN IDs, VIN or replay fixtures are exported. Request/response constants are recognition rules only. This is a private diagnostic summary, not a guaranteed anonymization boundary or full-bus capture.
- For ECM, AUD, CCM and UEM only, compares the matching pre/post fault-list reads within each service trace. Code absence is not repair; raw status/counter changes are detected but not decoded. Missing or incomplete replies remain unknown.
- VIDA readout comparison: choose explicit chronological readout IDs from one SQL ZIP or two ZIPs with the same recorded workshop and readout type. Lists before/after status and source mileage fields, not listed/still listed/newly listed. Same workshop is not authentication. A two-readout comparison cannot prove that a persistent fault reappeared; an intervening verified absence would be needed. A source mileage field of zero may be unavailable. SQL times are source-local, not assumed UTC.
- All checkpoints show the latest matching Mongoose debug log size and modification age. If no file was found or modification age exceeds 30 seconds, an advisory suggests checking debug logging while VIDA is communicating. At 24 MiB (or the configured capture limit if smaller), warn of tail-only risk. This is advisory, not proof of missing communication; inactive sessions and logging buffers may legitimately have no recent writes. Original capture logic and limits remain unchanged.

## CLI (Windows, change paths as needed)

```
py -3.8-32 manufacturer_service.py "E:\\private\\DTC-clear-capture.zip" --output "E:\\private\\clear-review.json"
py -3.8-32 readout_diff.py "E:\\private\\research.zip" --before-id 30 --after-id 31 --output "E:\\private\\diff.json"
```

The second command uses example readout IDs; inspect your SQL export to select the actual correct before/after IDs. Optional `--after` selects a distinct SQL ZIP. Outputs must not exist. Keep all capture files and outputs out of Git.

## Validation

75 tests passed on Linux/Python 3.13; Python 3.8 grammar checked. Real original logs: baseline no service operations, clearing 18 positive acknowledgments, SRI one positive acknowledgment. Pending PSM 26, SRS 178, ECM/BCM 1 each. Original capture ZIP results match. Older November SQL archive readouts 30 and 31 contained the same four listed codes; it is not the December service operation comparison. No physical Windows or live operation tests performed. No new raw evidence bundled. The scoped trace export allowlist remains unchanged and rejects the synthetic write requests in regression tests.
