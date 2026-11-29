# GitHub findings and next features

Reviewed October 15, 2026 (America/New_York). The links below are primary
project sources. These findings identify useful leads; they do not certify
parameter compatibility with this exact XC90. No third-party code was copied.

## Highest-value lead: extracting the correct parameter definition

[Tigo2000/Volvo-VIDA](https://github.com/Tigo2000/Volvo-VIDA) explains how VIDA
logs identify database lookups, and includes SQL/PowerShell work to retrieve
parameter IDs, request types and conversion factors. Its documented setup is
a 2008 C30 T5 with VIDA 2014D, rather than this XC90 3.2.

Our next useful investigation is to match your TCM diagnostic identifier to
its own VIDA parameter definition and recorded response. This may reduce the
amount of manual traffic interpretation needed. The example C30 raw-CAN
requests must not be transplanted into the proven XC90 ISO15765 path.

No database export utility has been implemented or run in 0.1.9. Nothing needs
to be installed or changed on the VIDA laptop for the new log inspector.

## Projects and practical fit

| Project | Useful contribution | Fit/limit for Workbench |
|---|---|---|
| [OpenVIDA](https://github.com/kForth/OpenVIDA) | Parts catalogue and maintenance/repair-document access for Volvo models through MY2016 | Useful for a future reference/document feature. Its README describes a Flask web application, not a ready-made Mongoose diagnostic transport. |
| [vida_py](https://github.com/kForth/vida_py) | Python models/access for VIDA databases, including CarCom | Could help investigate metadata on a separate development system. Current README requires Python 3.13+, so it is not a drop-in dependency for our Python 3.8 target. Databases are supplied separately. |
| [v-link](https://github.com/BoostedMoose/v-link) | Live-data dashboard and vehicle-interface architecture | Primarily a Raspberry Pi OS application using a Pi and vehicle interface hardware. Useful design/reference material; importing the whole stack would change our Windows/Mongoose deployment. |
| [VolvoTools](https://github.com/prometey1982/VolvoTools) | J2534/UDS transport and logging implementation references | README documents a MongoosePro JLR problem when a channel is opened in one thread and used in another. This supports our existing single-worker design. Listed ECM/platform support does not prove support for this exact 2007 XC90 configuration. |
| [Volvo-P2-informer](https://github.com/drpioneer/Volvo-P2-informer) | Candidate ATF, DEM, CCM and other diagnostic parameters | Author reports testing on a 2011 XC90 2.5T and says other engines require changes. Candidates need matching module/request/scaling evidence before use on the 3.2. |
| [Volvo-CAN-Gauge](https://github.com/Alfaa123/Volvo-CAN-Gauge) | Protocol explanation and live-gauge concepts | Reference hardware is a 2011 C30 T5. Its README explicitly leaves other-vehicle compatibility uncertain. |

Source details used for this review:

- OpenVIDA README (retrieved through GitHub): blob
  `683992b78ed0880719a89353f60dac474a22fe47`; MIT stated in README.
- v-link README: blob `382f3bcd45e6d79a468cc2ad1f3392981f2ef6e9`;
  repository shows GPL-3.0.
- vida_py README: Python 3.13+ and BSD-3-Clause stated.
- Tigo2000/Volvo-VIDA repository shows GPL-3.0.
- Licensing and exact source revisions would be checked again before any actual
  source reuse. Current Workbench additions are independently implemented.

## Added now

0.1.9 adds a format-specific offline VIDA log inspector. It separates log
sessions and surfaces parameter-selection references, TCM access/profile
warnings and supported request/reply evidence. It neither accesses a database
nor activates any requests found in logs.

Using your cumulative vehicle log, it finds 56 target-18 read requests in the
first session, with 50 matching positive response headers and six decodes using
existing verified definitions. It finds no inspected target-18 reads in the
later two sessions. The distinction between requests, header matches and verified
payload decodes is intentional. Main VIDA.log contains database selection
references, which can guide a later targeted parameter-definition lookup.

## Useful features that need no new vehicle definitions

Status as of 0.1.10: items 1-3 below are now implemented. Item 4 remains future work.

1. Timed recording presets and session notes: capture for a chosen duration,
   label ignition/engine state, then export JSON with per-run metadata.
2. Custom selection of already supported engine PIDs: focus request capacity on
   a chosen troubleshooting group; measure actual rates rather than promise them.
3. Saved-data graph browsing: inspect recorded RPM, temperatures and fuel trims
   without connecting to the car, with explicit time gaps and clock warnings.
4. Offline decoder fixtures: turn each new verified request/reply into a
   regression fixture before enabling a new live parameter.

The first three use the current supported engine data; see README.md for use.
TCM temperature and further module-specific live values still need a verified
mapping; tomorrow's matched VIDA display/log capture remains the priority.
