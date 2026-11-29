# Collector 0.5.2 — Unified session bundles

Research Center > Build unified session: select a finalized original capture ZIP and up to four explicitly associated hardware-labeled Workbench JSON exports; choose a new destination. Check unified session verifies and recomputes review. Original capture and JSON bytes are preserved; SHA-256 detects changes but is not an authenticity signature. Original capture CRC and latest snapshot hashes are checked. Timestamps are compared with offsets; out-of-window associations are warnings. Missing CSV remains a warning: attaching CSV is not implemented. Existing SQL queries, capture logic and presets unchanged apart from version metadata. Bundles are private and unsanitized. Do not upload to GitHub.

CLI: BUILD_SESSION.bat "E:\capture.zip" --recording "E:\recording.json" --output "E:\session.zip"

Verify: BUILD_SESSION.bat --check "E:\session.zip"

Limits: capture 128 MiB compressed, each JSON 32 MiB, combined 192 MiB; existing nested capture inspection limit 256 MiB expanded. In-memory review may be demanding on the old 32-bit laptop; use small captures first. No auto association, CSV attachment, persistent Workbench session history or guided capture plans yet. Windows 7 acceptance pending.
