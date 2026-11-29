# Workbench 0.1.43 — Definition and service validation laboratory

Open Integrated workspace → Definition / service validation lab with the vehicle disconnected. Import a SQL research archive and a private service archive using the existing import tools first. Four tabs:

- Field geometry: group REID by variant and normalized identifier, alternate blocks by variant, family and parent block. Show first six field ranges graphically and all metadata in details. Orange indicates any overlapping range, including possibly valid alternatives. No new decoding or live polling approval.
- Vehicle profile catalog: explicitly select one exported profile and search only directly linked documents. Exact membership is NOT complete applicability; general model/year procedures and other applicable profiles remain in the existing service catalog. Copy exact-profile extraction command for Collector 0.5.5.
- Document dependencies: select a locally imported document, review discovered graphic and VCC references, missing items and conflicting content hashes; open local reference search or copy missing graphic extraction command. Raw VCC references may include base-family/self references; not verified dependencies. No network access.
- Validation history: display previously saved manual comparisons and export private JSON (new file only). No automatic bulk worksheet associations, confidence scoring or approval.

The latest actual SQLCMD export has 36 successful datasets; profile_join_check failed. Catalog 7714, applicability 9300, profiles 53. The explicit North American B6324S TF-80SC AWD profile has two directly linked documents; do not restrict all repair searches to it. The prior successful PowerShell archive remains useful. 1041 field groups, 2809 rows (1909 REID + 900 alternate), 1079 rows with overlapping metadata ranges; not a wire-layout verdict. Two actual service documents import and five distinct graphic references discovered. No private archives, documents, new vehicle data, or newly extracted SQL rows included.

Install separately and back up the existing research.sqlite3. Additive/offline functionality; existing communication and requests unchanged. Physical Windows 7 acceptance pending. Persistent unified session library and worksheet bulk import deferred.
