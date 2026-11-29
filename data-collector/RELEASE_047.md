# Collector 0.4.7 — targeted service documents and illustrations

Extract into a new directory. Keep prior release as fallback. Close VIDA and Workbench, disconnect car, leave SQL Server running. No new live collection logic; the existing 0.4.6 SQL queries are retained. Run `START_SERVICE_RESEARCH.bat --allow-bundled-script` to gather the 29-dataset service research (including optional service metadata). Import into Workbench 0.1.36 and choose an actual VCC from the catalog.

New launcher (SQLCMD only):

    EXTRACT_SERVICE_DOCUMENTS.bat --vcc VCC-123-1

The reference above is a fictional example. Replace it with the actual VCC from your own catalog. Multiple explicit `--vcc` flags or `--graphic` flags are supported (up to 12 targets total). `--graphic 0900c8af12345678` is an example of an explicit illustration reference, not a verified graphic. Use `--output "E:\private-documents.zip"` to specify an unused output filename. Existing files will not be overwritten.

Uses Windows integrated authentication, local SQL instance (default `.\VIDA`), and the existing SQLCMD executable on PATH. No PowerShell policy change or administrator privileges requested. Only fixed SELECT queries; numeric chunk offsets; strictly validated VCC/graphic IDs. The document query requires an XC90 model and 2007 year association through DocumentProfile; engine/transmission/market/chassis are not verified. Duplicate/missing matches are held, not selected arbitrarily. ImageRepository graphics are only retrieved by explicit ID, with no assumed locale or vehicle association; duplicate records fail. Assumes ServiceRep's documented XmlContent and LocalizedGraphics columns, not yet confirmed on your own SQL installation. No mass extraction or search by wildcard; 2 MiB/item and 16 MiB aggregate binary limits. Chunks are size/index validated, then zipped with SHA-256 per binary item. Status and bounded error text retained for each failed item. Archive verification does not validate document content or source authenticity.

    EXTRACT_SERVICE_DOCUMENTS.bat --check "E:\private-documents.zip"

This offline check reports integrity and successful/failed counts, without reading XML content or printing document text. Exit status 0 complete, 2 partial, 1 invalid/error (when running Python script directly; launcher pauses). Separate archive format `xc90-service-documents-1`, import with Workbench 0.1.36 Private service library, not the normal diagnostic SQL importer. `CHECK_ARCHIVE.bat` remains for diagnostic capture and SQL metadata ZIPs. The new command is not part of a full sanitized archive pipeline. Keep private service archives, proprietary manufacturer content, and local database out of GitHub; share only non-sensitive metadata/status when appropriate.

The binary extractor was tested with mock SQLCMD rows and an end-to-end synthetic compressed XML export. Actual ServiceRep and ImageRepository execution still pending. If extraction fails, retain the service metadata archive and error messages for troubleshooting. Do not reinstall or modify SQL Server to address a query error.
