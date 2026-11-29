# October 28 evidence update (0.1.19)

User-supplied number-of-keys screen shows 4 stored codes. VIDA description says
maximum 6; key number is a separate assigned identifier. Count does not identify
physical keys or establish enrollment of the user's spares.
Description defines TP status as registration + matching security code + communication,
and start permitted as ECM authorization. The negative flags must not be dismissed
solely because ignition is in position II. Engine-running comparison remains needed.
The two October 28 vehicle logs contain 1,611 successful identical 6C41 replies;
individual bit/field mapping remains unverified. No decoder or live key feature added.

# Key-system investigation: no key programming in 0.1.18

This release adds module fault reads only. No immobilizer/security-access,
credential extraction, key enrollment/removal, or remote pairing is implemented.
Keep the existing working key intact.

## Distinguish the questions

- Key/transponder family: D5T5 describes older P1/P2 keys as Megamos ID48. This is
  a platform-level lead, not identification of James's original or aftermarket
  keys. Key markings/part numbers and a compatible transponder reader can help
  establish the actual chip and preparation state. The Mongoose is a vehicle
  interface; our existing OBD reports do not contain a direct transponder scan.
- CEM hardware/software: already available from read-only module identity reads.
  These identifiers help narrow supported procedures, but are not secret PINs.
- Key-recognition/start-authorization state: useful future read-only diagnostics,
  if a labeled VIDA read and its exact request/reply can be established.
- Secret programming information: key family, key ID, module ID, CEM PIN, CEM
  IMMO PIN and remote seed are not interchangeable. Existing diagnostic logs
  do not establish a usable key-programming credential.
- Immobilizer enrollment for engine starting and remote-button pairing need
  separate compatibility and data checks. A missing remote seed is not resolved
  by merely identifying a transponder type.

## Current vendor documentation, checked 2026-10-19 UTC

D5T5's keys guide explicitly excludes XC90 3.2 from its usual P2 CEM IMMO PIN
decoding claim. Its separate CEM/ECM PIN guide says VDASH can decode CEM PINs
for some P2 3.2 vehicles. Those describe different credentials; neither establishes
that Workbench can obtain the IMMO data or program this car's spares. A precise
supported procedure for the recorded CEM variant is still needed.

Primary references:
https://d5t5.com/article/volvo-keys-and-vdash
https://d5t5.com/article/volvo-cem-pin-code

## Useful future evidence

At a convenient VIDA session, inspect the CEM parameter list for explicitly
labeled key/immobilizer/start-authorization measurements. Capture the labels,
values and corresponding VIDA vehicle log using the working key. Availability
of key count, key identifier, or authorization state is not yet established.
Do not use programming, erase-key, reset, or activation commands for this readout.

Photos of the spare-key markings and their supplied labels help separate remote
frequency/part-number compatibility from immobilizer-transponder compatibility.
This does not require dismantling or modifying the working key.
