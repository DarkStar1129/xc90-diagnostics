# October 29 evening capture findings

## Conditions supplied by James

Engine off; ignition position II; passenger door open; lower hatch open for charger access; charger connected; blower selected off. James reports similar conditions for almost all previous tests. Treat these as user-reported conditions, not decoded vehicle inputs. Do not retroactively label every older capture because "almost all" does not identify exceptions. Original uploads are unchanged.

## VIDA screenshots and cumulative logs

| Screenshot | Displayed field | Displayed value |
|---|---|---|
| TP Status.png | TP status ok | No |
| Start permitted.png | Immobilizer, start permitted | Start not approved |
| key number.png | Key number | 4 |
| Number of Keys(1).png | Number of keys | 4 |
| Key Type.png | Key type | Main key |

These are reference observations from separate screenshot times within one stable reported state. They are not a live Workbench decoder. Number of registered keys and number of the inserted key are distinct even though both show 4. Four registered entries do not mean four keys are in the owner's possession.

All six logs are exact byte prefixes of the next snapshot. The repeated request for these key observations is `000FFFFE CD40 A66C41010000`. Complete key replies remain `E66C411E234300`.

| Added snapshot | Newly completed key replies |
|---|---:|
| TP Status | 968 |
| Start permitted | 639 |
| Key number | 577 |
| Number of keys | 590 |
| Key type | 592 |
| Fault trace | 634 |
| Total without counting earlier snapshots twice | 4000 |

The first snapshot ends with an incomplete exchange that completes in the next snapshot. All files stop midway through a line; the inspector excludes the final unfinished line. It analyzes the full prefix to preserve message boundaries and then counts only newly completed events. The final snapshot contains 4000 complete matching key replies, not six independent sessions. Byte-length mismatches in other long debug messages remain rejected; this is a narrow key-exchange inspector, not a general transport decoder.

Adding fields did not introduce distinct key read identifiers in the appended segments. Recurring high-speed CEM reads `22 A45F` and `22 DD02` also appear; this analysis does not assign them key-field meanings. The final fault segment also records UEM requests beyond AE1B; they are inventoried offline and have not been added to live commands.

## Workbench 0.1.26 scan

All seven CEM/body operations recovered ECM communication, with RPM 0 and ECM voltage 12.011 V afterward. Every retained body frame is also present in Debug Workbench only.txt.

- CEM key block: E66C411E234300.
- Ignition block: E61A041E.
- CCM: CCM-00A1 returned.
- UEM: UEM-0004 returned.
- AUD: AUD-0002 returned.
- CEM and REM AE1B: validated empty replies for those requests.
- Body fault active/history status and raw counters remain undecoded. VIDA's fault list shows the same three body codes plus ECM-U012087 and ECM-P073768; the list is not evidence that every code is currently active.
- Seven early TCM identification request timeouts occurred. Later TCM identification, fault, and parameter reads succeeded. Missing early replies cannot establish module absence; the cause of the transient failure is unresolved.
- The JSON has 84 engine samples and no timed recordings. This batch does not test timed auto-completion.

## What changed in the development plan

Further identical engine-off captures are no longer requested. Missing information is the conversion from 6C41 bytes to the five displayed fields: offsets, masks, shifts and enumerated values. The single working key and stable key number/count cannot distinguish every candidate mapping. Door/hatch/blower conditions are recorded as possible context, without assigning them to any key-block bit. The observed engine-off labels alone do not establish a new no-start fault on a car whose original key works.

A future original-key idling reference may help test state-dependent candidates, but is optional and cannot replace conversion definitions. No additional scan is required tonight.
