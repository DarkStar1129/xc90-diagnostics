# Local, fixed SELECT queries only. Windows PowerShell 2 compatible.
# Schema references: VolvoDiagToolkit scripts/carcom-module.ps1 (MIT);
# volvo-vida-claude .claude/commands/vida_readout.md (MIT). Independently adapted.
param([Parameter(Mandatory=$true)][string]$OutDir,[string]$Server='.\VIDA',[string]$VariantIds='', [switch]$SkipHistory)
$ErrorActionPreference='Stop'
if ($Server -notmatch '^(\.|localhost|\(local\))(\\[A-Za-z0-9_]+)?$') { throw 'Only local SQL Server instances are permitted' }
if ($VariantIds -and $VariantIds -notmatch '^\d{1,9}(,\d{1,9}){0,49}$') { throw 'Specify up to 50 numeric variant IDs' }
$utf8=New-Object System.Text.UTF8Encoding($true)
$status=New-Object System.Collections.ArrayList
function Quote-Csv($v) { if ($null -eq $v -or $v -is [DBNull]) { return '""' }; if ($v -is [byte[]]) { $v=[BitConverter]::ToString($v) }; if ($v -is [datetime]) { $v=$v.ToString('o') }; return '"'+([Convert]::ToString($v,[Globalization.CultureInfo]::InvariantCulture)).Replace('"','""')+'"' }
function Query($db,$sql) {
    # Windows PowerShell can treat builder property names as dictionary keys.
    # Use documented ADO.NET connection-string keywords instead.
    # $Server is validated above; database names are fixed by the exporter.
    if (@('master','CarCom','DiagSwdlSession') -notcontains $db) { throw 'Unexpected database name' }
    $cs="Data Source=$Server;Initial Catalog=$db;Integrated Security=SSPI;Connect Timeout=5;"
    $conn=New-Object System.Data.SqlClient.SqlConnection($cs)
    try { $conn.Open(); $cmd=$conn.CreateCommand(); $cmd.CommandText=$sql; $cmd.CommandTimeout=90
        $adapter=New-Object System.Data.SqlClient.SqlDataAdapter($cmd); $table=New-Object System.Data.DataTable
        [void]$adapter.Fill($table); return ,$table
    } finally { $conn.Dispose() }
}
function Export-Query($name,$db,$sql) {
    $path=Join-Path $OutDir ($name+'.csv'); $tmp=$path+'.tmp'; $writer=$null
    try {
        $table=Query $db $sql
        $writer=New-Object System.IO.StreamWriter($tmp,$false,$utf8)
        $writer.WriteLine((@($table.Columns | ForEach-Object { Quote-Csv $_.ColumnName }) -join ','))
        foreach ($r in $table.Rows) { $writer.WriteLine((@($r.ItemArray | ForEach-Object { Quote-Csv $_ }) -join ',')) }
        $writer.Dispose(); $writer=$null; Move-Item -LiteralPath $tmp -Destination $path
        [void]$status.Add(@($name,'ok',[string]$table.Rows.Count,'')); Write-Host "$name : $($table.Rows.Count) rows"
    } catch { if ($writer) {$writer.Dispose()}; if (Test-Path -LiteralPath $tmp) {Remove-Item -LiteralPath $tmp}; [void]$status.Add(@($name,'error','0',$_.Exception.Message)); Write-Host "$name failed: $($_.Exception.Message)" }
}
Export-Query 'databases' 'master' "SELECT name FROM sys.databases WHERE name IN ('CarCom','DiagSwdlSession','DiagSwdlRepository','BaseData') ORDER BY name"
Export-Query 'carcom_schema' 'CarCom' "SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME IN ('T100_EcuVariant','T101_Ecu','T120_Config_EcuVariant','T121_Config','T141_Block','T142_BlockType','T143_BlockDataType','T144_BlockChild','T150_BlockValue','T155_Scaling','T148_BlockMetaPARA') ORDER BY TABLE_NAME,ORDINAL_POSITION"
Export-Query 'session_schema' 'DiagSwdlSession' "SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME IN ('Dtc','DtcReadout','EcuInfo','FreezeFrameParam') ORDER BY TABLE_NAME,ORDINAL_POSITION"
Export-Query 'variants' 'CarCom' @'
SELECT v.id AS variant_id,v.identifier AS diagnum,e.name AS ecu_name
FROM T100_EcuVariant v JOIN T101_Ecu e ON e.id=v.fkT101_Ecu ORDER BY v.id
'@
# Exact observed diagnostic part numbers only; no nearest/richest fallback.
$selection="REPLACE(LTRIM(RTRIM(v.identifier)),' ','') IN ('30788964AA','30774456AB','30667559AA','30759356AB','31327408A','30710733AC','31394163AA')"
if ($VariantIds) { $selection="($selection OR v.id IN ($VariantIds))" }
Export-Query 'configs' 'CarCom' @"
SELECT DISTINCT v.id AS variant_id,c.id AS config_id,c.commAddress AS comm_address,c.canAddress AS can_address,c.addressSize AS address_size
FROM T100_EcuVariant v JOIN T120_Config_EcuVariant vc ON vc.fkT100_EcuVariant=v.id JOIN T121_Config c ON c.id=vc.fkT121_Config WHERE $selection ORDER BY v.id,c.id
"@
Export-Query 'parameters' 'CarCom' @"
SELECT DISTINCT v.id AS variant_id,b.id AS block_id,bvparent.CompareValue AS identifier,bpt.identifier AS parenttype,b.offset AS bit_offset,b.length AS bits,dt.name AS datatype,s.definition AS scaling,dbo.GetTextFromLang(bv.fkT190_Text_Unit,'en-US') AS unit,dbo.GetTextFromLang(b.fkT190_Text,'en-US') AS name,meta.asMinRange AS minrange,meta.asMaxRange AS maxrange
FROM T100_EcuVariant v JOIN T144_BlockChild bc ON bc.fkT100_EcuVariant=v.id JOIN T141_Block b ON b.id=bc.fkT141_Block_Child AND b.fkT142_BlockType=8 JOIN T141_Block bp ON bp.id=bc.fkT141_Block_Parent JOIN T142_BlockType bpt ON bpt.id=bp.fkT142_BlockType JOIN T150_BlockValue bvparent ON bvparent.fkT141_Block=bp.id LEFT JOIN T150_BlockValue bv ON bv.fkT141_Block=b.id LEFT JOIN T143_BlockDataType dt ON dt.id=b.fkT143_BlockDataType LEFT JOIN T155_Scaling s ON s.id=bv.fkT155_Scaling LEFT JOIN T148_BlockMetaPARA meta ON meta.fkT141_Block=b.id AND meta.fkT100_EcuVariant=v.id
WHERE ($selection) AND b.fkT190_Text!=0 AND bvparent.CompareValue IS NOT NULL AND bvparent.CompareValue<>'' AND UPPER(bpt.identifier)='REID' ORDER BY v.id,b.id
"@
# Enumerated labels only for selected read definitions. No security/procedure blocks.
Export-Query 'enum_values' 'CarCom' @"
SELECT DISTINCT v.id AS variant_id,b.id AS block_id,bvparent.CompareValue AS identifier,bv.CompareValue AS compare_value,bv.Operator AS [operator],dbo.GetTextFromLang(bv.fkT190_Text_Value,'en-US') AS label
FROM T100_EcuVariant v JOIN T144_BlockChild bc ON bc.fkT100_EcuVariant=v.id JOIN T141_Block b ON b.id=bc.fkT141_Block_Child AND b.fkT142_BlockType=8 JOIN T141_Block bp ON bp.id=bc.fkT141_Block_Parent JOIN T142_BlockType bpt ON bpt.id=bp.fkT142_BlockType JOIN T150_BlockValue bvparent ON bvparent.fkT141_Block=bp.id JOIN T150_BlockValue bv ON bv.fkT141_Block=b.id
WHERE ($selection) AND UPPER(bpt.identifier)='REID' AND bv.fkT190_Text_Value IS NOT NULL AND bv.fkT190_Text_Value<>0 AND bv.CompareValue IS NOT NULL ORDER BY v.id,b.id
"@
if (-not $SkipHistory) {
    # Capture one bounded readout cohort for all history queries, even if another scan starts.
    try { $cohort=Query 'DiagSwdlSession' 'SELECT TOP 100 Id FROM DtcReadout ORDER BY Id DESC'; $ids=@($cohort.Rows | ForEach-Object { [int]$_['Id'] }); if ($ids.Count -eq 0) { $where='1=0' } else { $where='r.Id IN ('+($ids -join ',')+')' }
        Export-Query 'readouts' 'DiagSwdlSession' "SELECT r.Id AS readout_id,r.fkWorkshopSessionId AS workshop_id,r.Timestamp AS captured_at,r.EcuType AS ecu_type FROM DtcReadout r WHERE $where ORDER BY r.Id"
        Export-Query 'faults' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,e.EcuIdentifier AS ecu,d.HexValue AS hex_value,d.Status AS status,d.Text AS description,d.permanentStatus AS permanent_status,d.MileageKilometres AS mileage_km FROM Dtc d JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId LEFT JOIN EcuInfo e ON e.Id=d.fkEcuInfoId WHERE $where ORDER BY r.Id,d.Id"
        Export-Query 'ecu_info' 'DiagSwdlSession' "SELECT DISTINCT e.Id AS ecu_info_id,e.fkWorkshopSessionId AS workshop_id,e.EcuIdentifier AS ecu,e.DiagNo AS diagnum,e.PartNo AS partnum,e.EcuVariantId AS variant_id,e.EcuAddress AS ecu_address,e.EcuStatus AS ecu_status FROM EcuInfo e JOIN DtcReadout r ON r.fkWorkshopSessionId=e.fkWorkshopSessionId WHERE $where ORDER BY e.Id"
        Export-Query 'fault_details' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,d.symptomId AS symptom_id,d.IsActive AS is_active,d.timeFirstSet AS time_first_set,d.CalculateUsingCounters AS calculate_using_counters FROM Dtc d JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where ORDER BY r.Id,d.Id"
        Export-Query 'freeze_frames' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,f.name AS name,f.value AS value FROM FreezeFrameParam f JOIN Dtc d ON d.Id=f.fkDtcId JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where ORDER BY r.Id,d.Id,f.name"
    } catch { [void]$status.Add(@('history','error','0',$_.Exception.Message)) }
} else { [void]$status.Add(@('history','skipped','0','Requested by operator')) }
$w=New-Object System.IO.StreamWriter((Join-Path $OutDir 'status.csv'),$false,$utf8)
try { $w.WriteLine('dataset,status,rows,error'); foreach ($s in $status) { $w.WriteLine((@($s | ForEach-Object { Quote-Csv $_ }) -join ',')) } } finally { $w.Dispose() }
