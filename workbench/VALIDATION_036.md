# Validation 0.1.36

- Linux Python unittest discovery: 388 tests passed (383 inherited + 5 new).
- Actual prior successful VIDA research archive imported in temporary database alongside a synthetic service archive.
- End-to-end mocked SQLCMD exporter -> service archive integrity check -> Workbench import -> text search passed. Synthetic XML was compressed inside ZIP; no Volvo document text was used.
- Tk private library and service catalog opened successfully under Xvfb with temporary database.
- New tests: nested XML and detected references, UTF-16/UTF-8 DTD rejection, item-size limit, duplicate import, exact raw preservation, search, checksum and unexpected member rejection, held malformed XML, image dimension bounds.
- Actual service database extraction and Windows 7 runtime not tested. See release notes for limitations.
