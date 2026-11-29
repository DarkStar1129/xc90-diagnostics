# Key evidence — updated for 0.1.27

The requested individual-field screenshots and cumulative Mongoose logs have now been supplied. They show the same 6C41 request and raw response across TP status, start permission, key number, stored key count and key type. See LATEST_FINDINGS.md for observations and LATEST_DEBUG_ANALYSIS.txt for the request inventory.

## Use the new tools offline

CEM / Body → **Inspect debug logs...** accepts up to 12 saved Mongoose text logs. Files are ordered by size solely to find exact prefix relationships. A verified shorter prefix is excluded from the longer snapshot's counts. Unrelated logs are reported independently, not treated as matching vehicles. This tool does not parse screenshots or infer field names from filenames, and does not replay imported traffic.

**Key evidence (saved)** continues to review Workbench JSONs. **Compare two JSONs** shows bit differences and body-fault changes. Historical VIDA values in the key evidence report are labeled as references, never current decoded values.

## Record conditions for future CEM/body reads

Choose **Capture conditions...** before live reads. Select ignition, engine state, passenger door, lower hatch, charger, and blower conditions. These default to unknown. They apply to subsequent CEM/body checks during this app run and must be updated if conditions change. Each check retains its own copy in exported JSON; older checks and files are not rewritten. Conditions are user-reported, separate from measured RPM and voltage. They do not yet apply to engine/TCM recordings.

## Remaining evidence gap

The next useful technical evidence is VIDA's conversion definition for each parameter: data identifier, byte offset, bit mask, shift, and value lookup. Human-readable descriptions explain semantics but usually do not give these numeric rules. Repeating an unchanged engine-off read will not identify them. An optional later idling capture with matched displayed labels can test hypotheses, but multiple bits changing together still prevents a unique mapping.

No second key, deliberate failed start, immobilizer component disconnection, or programming operation is needed. All current live requests remain read-only. More traffic is not a substitute for the missing conversion definitions, and these status captures do not establish a key-enrollment method.
