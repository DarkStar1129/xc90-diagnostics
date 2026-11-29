# Local, fixed SELECT queries only. Windows PowerShell 2 compatible.
# Schema references: VolvoDiagToolkit scripts/carcom-module.ps1 (MIT);
# volvo-vida-claude .claude/commands/vida_readout.md (MIT). Independently adapted.
param([Parameter(Mandatory=$true)][string]$OutDir,[string]$Server='.\VIDA',[string]$VariantIds='', [switch]$SkipHistory,[switch]$ServiceCatalog)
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
    if (@('master','CarCom','DiagSwdlSession','servicerep_en-US','imagerepository','basedata') -notcontains $db) { throw 'Unexpected database name' }
    $cs="Data Source=$Server;Initial Catalog=$db;Integrated Security=SSPI;Connect Timeout=5;"
    $conn=New-Object System.Data.SqlClient.SqlConnection($cs)
    try { $conn.Open(); $cmd=$conn.CreateCommand(); $cmd.CommandText=$sql; $cmd.CommandTimeout=90
        $adapter=New-Object System.Data.SqlClient.SqlDataAdapter($cmd); $table=New-Object System.Data.DataTable
        [void]$adapter.Fill($table); return ,$table
    } finally { $conn.Dispose() }
}
function Export-Paged($name,$db,$sql) {
    $path=Join-Path $OutDir ($name+'.csv'); $tmp=$path+'.tmp'; $writer=$null; $total=0
    try {
        if ($sql -notmatch '^SELECT DISTINCT TOP (\d+) (.+) ORDER BY (.+)$') { throw 'Unexpected paged template' }
        $cap=[int]$Matches[1]; $base='SELECT DISTINCT '+$Matches[2]; $order=$Matches[3]
        while ($true) {
            $end=$total+2000
            $page="SELECT * FROM (SELECT q.*,ROW_NUMBER() OVER (ORDER BY $order) AS xc90_page_row FROM ($base) q) n WHERE xc90_page_row>$total AND xc90_page_row<=$end ORDER BY xc90_page_row"
            $table=Query $db $page
            if (-not $writer) { $writer=New-Object System.IO.StreamWriter($tmp,$false,$utf8); $writer.WriteLine((@($table.Columns | Where-Object {$_.ColumnName -ne 'xc90_page_row'} | ForEach-Object { Quote-Csv $_.ColumnName }) -join ',')) }
            foreach ($r in $table.Rows) {
                if ($total -ge $cap) { throw 'Paged export exceeded configured row cap; scope incomplete' }
                if ([long]$r.xc90_page_row -ne ($total+1)) { throw 'Noncontiguous page' }
                $writer.WriteLine((@($r.ItemArray[0..($r.ItemArray.Length-2)] | ForEach-Object { Quote-Csv $_ }) -join ',')); $total++
            }
            if ($table.Rows.Count -lt 2000) { break }
        }
        $writer.Dispose(); $writer=$null; Move-Item -LiteralPath $tmp -Destination $path
        [void]$status.Add(@($name,'ok',[string]$total,'')); Write-Host "$name : $total rows (paged)"
    } catch { if ($writer) {$writer.Dispose()}; if (Test-Path -LiteralPath $tmp) {Remove-Item -LiteralPath $tmp}; [void]$status.Add(@($name,'error','0',$_.Exception.Message)); Write-Host "$name failed: $($_.Exception.Message)" }
}
function Export-Query($name,$db,$sql) {
    if (@('document_catalog','document_profiles','document_applicability','profile_descriptions') -contains $name) { Export-Paged $name $db $sql; return }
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
Export-Query 'body_configs' 'CarCom' @'
SELECT DISTINCT v.id AS variant_id,v.identifier AS diagnum,e.name AS ecu_name,c.id AS config_id,c.commAddress AS comm_address,c.canAddress AS can_address,c.addressSize AS address_size FROM T100_EcuVariant v JOIN T101_Ecu e ON e.id=v.fkT101_Ecu LEFT JOIN T120_Config_EcuVariant vc ON vc.fkT100_EcuVariant=v.id LEFT JOIN T121_Config c ON c.id=vc.fkT121_Config WHERE LOWER(e.name) IN ('central electronic module (d2)','central electronic module (ggd)','central electronic module (p1/p2 ggd)','climate control unit','combined instrument','rear electronic module','upper electronic module','driver door module','passenger door module','power seat module','power seat module, left','power seat module, right','audio module','integrated audio module (iam)','airbag','airbag (ggd)','multimedia module')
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
Export-Query 'config_details' 'CarCom' "SELECT DISTINCT v.id AS variant_id,c.id AS config_id,c.fkT123_Bus AS bus_id,c.fkT122_Protocol AS protocol_id,c.busRate AS bus_rate,c.physicalAddress AS physical_address,c.functionalAddress AS functional_address,c.canIdTX AS can_tx,c.canIdRX AS can_rx,c.priority AS priority,c.fkT121_Config_Gateway AS gateway_config_id FROM T100_EcuVariant v JOIN T120_Config_EcuVariant vc ON vc.fkT100_EcuVariant=v.id JOIN T121_Config c ON c.id=vc.fkT121_Config WHERE $selection"
Export-Query 'parameter_layout' 'CarCom' "SELECT DISTINCT v.id AS variant_id,b.id AS block_id,bp.id AS parent_block_id,bvparent.CompareValue AS identifier,bc.SortOrder AS sort_order,b.exclude AS excluded,b.composite AS composite,meta.showAsFreezeFrame AS freeze_frame_flag FROM T100_EcuVariant v JOIN T144_BlockChild bc ON bc.fkT100_EcuVariant=v.id JOIN T141_Block b ON b.id=bc.fkT141_Block_Child AND b.fkT142_BlockType=8 JOIN T141_Block bp ON bp.id=bc.fkT141_Block_Parent JOIN T142_BlockType bpt ON bpt.id=bp.fkT142_BlockType JOIN T150_BlockValue bvparent ON bvparent.fkT141_Block=bp.id LEFT JOIN T148_BlockMetaPARA meta ON meta.fkT141_Block=b.id AND meta.fkT100_EcuVariant=v.id WHERE ($selection) AND UPPER(bpt.identifier)='REID' AND b.fkT190_Text<>0 AND bvparent.CompareValue IS NOT NULL AND bvparent.CompareValue<>''"
Export-Query 'block_type_coverage' 'CarCom' "SELECT v.id AS variant_id,bpt.identifier AS parent_type,b.fkT142_BlockType AS child_type,COUNT_BIG(*) AS rows_found FROM T100_EcuVariant v JOIN T144_BlockChild bc ON bc.fkT100_EcuVariant=v.id JOIN T141_Block b ON b.id=bc.fkT141_Block_Child JOIN T141_Block bp ON bp.id=bc.fkT141_Block_Parent JOIN T142_BlockType bpt ON bpt.id=bp.fkT142_BlockType WHERE ($selection) GROUP BY v.id,bpt.identifier,b.fkT142_BlockType"
Export-Query 'alternate_layouts' 'CarCom' "SELECT TOP 20000 v.id AS variant_id,b.id AS block_id,bp.id AS parent_block_id,bpt.identifier AS parenttype,b.fkT142_BlockType AS child_type,b.offset AS bit_offset,b.length AS bits,dt.name AS datatype,dbo.GetTextFromLang(b.fkT190_Text,'en-US') AS name,bc.SortOrder AS sort_order,b.exclude AS excluded,b.composite AS composite FROM T100_EcuVariant v JOIN T144_BlockChild bc ON bc.fkT100_EcuVariant=v.id JOIN T141_Block b ON b.id=bc.fkT141_Block_Child JOIN T141_Block bp ON bp.id=bc.fkT141_Block_Parent JOIN T142_BlockType bpt ON bpt.id=bp.fkT142_BlockType LEFT JOIN T143_BlockDataType dt ON dt.id=b.fkT143_BlockDataType WHERE ($selection) AND UPPER(bpt.identifier) IN ('REOFF','BLOFF','RTOFF','COMP','DTC') ORDER BY v.id,bp.id,b.id,bc.SortOrder"
if (-not $SkipHistory) {
    # Capture one bounded readout cohort for all history queries, even if another scan starts.
    try { $cohort=Query 'DiagSwdlSession' 'SELECT TOP 100 Id FROM DtcReadout ORDER BY Id DESC'; $ids=@($cohort.Rows | ForEach-Object { [int]$_['Id'] }); if ($ids.Count -eq 0) { $where='1=0' } else { $where='r.Id IN ('+($ids -join ',')+')' }
        Export-Query 'readouts' 'DiagSwdlSession' "SELECT r.Id AS readout_id,r.fkWorkshopSessionId AS workshop_id,r.Timestamp AS captured_at,r.EcuType AS ecu_type FROM DtcReadout r WHERE $where ORDER BY r.Id"
        Export-Query 'faults' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,e.EcuIdentifier AS ecu,d.HexValue AS hex_value,d.Status AS status,d.Text AS description,d.permanentStatus AS permanent_status,d.MileageKilometres AS mileage_km FROM Dtc d JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId LEFT JOIN EcuInfo e ON e.Id=d.fkEcuInfoId WHERE $where ORDER BY r.Id,d.Id"
        Export-Query 'ecu_info' 'DiagSwdlSession' "SELECT DISTINCT e.Id AS ecu_info_id,e.fkWorkshopSessionId AS workshop_id,e.EcuIdentifier AS ecu,e.DiagNo AS diagnum,e.PartNo AS partnum,e.EcuVariantId AS variant_id,e.EcuAddress AS ecu_address,e.EcuStatus AS ecu_status FROM EcuInfo e JOIN DtcReadout r ON r.fkWorkshopSessionId=e.fkWorkshopSessionId WHERE $where ORDER BY e.Id"
        Export-Query 'fault_details' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,d.symptomId AS symptom_id,d.IsActive AS is_active,d.timeFirstSet AS time_first_set,d.CalculateUsingCounters AS calculate_using_counters FROM Dtc d JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where ORDER BY r.Id,d.Id"
        Export-Query 'freeze_frame_index' 'DiagSwdlSession' "SELECT f.Id AS frame_id,d.Id AS fault_id,r.Id AS readout_id,f.paramId AS parameter_id,f.blockId AS block_id FROM FreezeFrameParam f JOIN Dtc d ON d.Id=f.fkDtcId JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where"
        Export-Query 'fault_flags' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,d.ShowAlways AS show_always,d.OkIfIntermittent AS ok_if_intermittent,d.IsActive AS is_active,d.CalculateUsingCounters AS calculate_using_counters FROM Dtc d JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where"
        Export-Query 'linked_frames' 'DiagSwdlSession' "SELECT f.Id AS frame_id,d.Id AS fault_id,r.Id AS readout_id,f.paramId AS parameter_id,f.blockId AS block_id,f.name AS name,f.value AS value FROM FreezeFrameParam f JOIN Dtc d ON d.Id=f.fkDtcId JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where"
        Export-Query 'counter_schema' 'DiagSwdlSession' "SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE LOWER(TABLE_NAME) LIKE '%counter%' OR LOWER(TABLE_NAME) LIKE '%symptom%' OR LOWER(COLUMN_NAME) LIKE '%counter%'"
        Export-Query 'status_identifiers' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,s.statusidentifierid AS identifier,s.statusidentifiervalue AS value,s.statusidentifiername AS name,s.statusidentifiertext AS description FROM StatusIdentifier s JOIN Dtc d ON d.Id=s.fkDtc JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where"
        Export-Query 'fault_counters' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,c.countername AS counter_name,c.countervalue AS value,c.countertextid AS text_id FROM FaultCounter c JOIN Dtc d ON d.Id=c.fkDtc JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where"
        Export-Query 'status_schema' 'DiagSwdlSession' "SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE LOWER(TABLE_NAME) IN ('statusidentifier','faultcounter')"
        Export-Query 'freeze_frames' 'DiagSwdlSession' "SELECT d.Id AS fault_id,r.Id AS readout_id,f.name AS name,f.value AS value FROM FreezeFrameParam f JOIN Dtc d ON d.Id=f.fkDtcId JOIN DtcReadout r ON r.Id=d.fkDtcReadoutId WHERE $where ORDER BY r.Id,d.Id,f.name"
    } catch { [void]$status.Add(@('history','error','0',$_.Exception.Message)) }
} else { [void]$status.Add(@('history','skipped','0','Requested by operator')) }
if ($ServiceCatalog) {
    Export-Query 'document_applicability' 'servicerep_en-US' "SELECT DISTINCT TOP 100000 d.Id AS document_id,vp.Id AS profile_id,m.Id AS model_id,y.Id AS year_id,vp.fkEngine AS engine_id,vp.fkTransmission AS transmission_id,vp.ChassisNoFrom AS chassis_from,vp.ChassisNoTo AS chassis_to,vp.fkPartnerGroup AS market_id FROM Document d JOIN DocumentProfile dp ON dp.fkDocument=d.Id JOIN basedata.dbo.VehicleProfile vp ON vp.Id COLLATE DATABASE_DEFAULT=dp.profileId COLLATE DATABASE_DEFAULT JOIN basedata.dbo.VehicleModel m ON m.Id=vp.fkVehicleModel JOIN basedata.dbo.ModelYear y ON y.Id=vp.fkModelYear WHERE UPPER(LTRIM(RTRIM(m.Description)))='XC90' AND LTRIM(RTRIM(y.Description))='2007' ORDER BY document_id,profile_id"
    Export-Query 'basedata_profile_schema' 'basedata' "SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME IN ('VehicleProfile','VehicleProfileDescriptions','VehicleModel','ModelYear')"
    Export-Query 'profile_join_check' 'servicerep_en-US' "SELECT COUNT_BIG(*) AS linked_rows,COALESCE(SUM(CONVERT(bigint,CASE WHEN vp.Id IS NULL THEN 0 ELSE 1 END)),0) AS matched_rows FROM DocumentProfile dp LEFT JOIN basedata.dbo.VehicleProfile vp ON vp.Id COLLATE DATABASE_DEFAULT=dp.profileId COLLATE DATABASE_DEFAULT"
    Export-Query 'service_schema' 'servicerep_en-US' "SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME IN ('Document','DocumentProfile','VehicleModel','ModelYear')"
    Export-Query 'image_schema' 'imagerepository' "SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME IN ('LocalizedGraphics','Graphic','Graphics')"
    Export-Query 'vehicle_models' 'basedata' "SELECT Id AS model_id,Description AS name FROM VehicleModel"
    Export-Query 'model_years' 'basedata' "SELECT Id AS year_id,Description AS name FROM ModelYear"
    Export-Query 'document_catalog' 'servicerep_en-US' "SELECT DISTINCT TOP 20000 d.Id AS document_id,d.vccNumber AS vcc_number,d.title AS title,d.path AS path FROM Document d JOIN DocumentProfile dp ON dp.fkDocument=d.Id JOIN basedata.dbo.VehicleProfile vp ON vp.Id COLLATE DATABASE_DEFAULT=dp.profileId COLLATE DATABASE_DEFAULT JOIN basedata.dbo.VehicleModel m ON m.Id=vp.fkVehicleModel JOIN basedata.dbo.ModelYear y ON y.Id=vp.fkModelYear WHERE UPPER(LTRIM(RTRIM(m.Description)))='XC90' AND LTRIM(RTRIM(y.Description))='2007' ORDER BY document_id"
    Export-Query 'document_profiles' 'servicerep_en-US' "SELECT DISTINCT TOP 20000 d.Id AS document_id,m.Id AS model_id,y.Id AS year_id FROM Document d JOIN DocumentProfile dp ON dp.fkDocument=d.Id JOIN basedata.dbo.VehicleProfile vp ON vp.Id COLLATE DATABASE_DEFAULT=dp.profileId COLLATE DATABASE_DEFAULT JOIN basedata.dbo.VehicleModel m ON m.Id=vp.fkVehicleModel JOIN basedata.dbo.ModelYear y ON y.Id=vp.fkModelYear WHERE UPPER(LTRIM(RTRIM(m.Description)))='XC90' AND LTRIM(RTRIM(y.Description))='2007' ORDER BY document_id,model_id,year_id"
    Export-Query 'document_count' 'servicerep_en-US' "SELECT COUNT(DISTINCT d.Id) AS document_count FROM Document d JOIN DocumentProfile dp ON dp.fkDocument=d.Id JOIN basedata.dbo.VehicleProfile vp ON vp.Id COLLATE DATABASE_DEFAULT=dp.profileId COLLATE DATABASE_DEFAULT JOIN basedata.dbo.VehicleModel m ON m.Id=vp.fkVehicleModel JOIN basedata.dbo.ModelYear y ON y.Id=vp.fkModelYear WHERE UPPER(LTRIM(RTRIM(m.Description)))='XC90' AND LTRIM(RTRIM(y.Description))='2007'"
}
if ($ServiceCatalog) { Export-Query 'document_applicability_count' 'servicerep_en-US' "SELECT COUNT_BIG(*) AS row_count FROM (SELECT DISTINCT d.Id AS document_id,vp.Id AS profile_id,m.Id AS model_id,y.Id AS year_id,vp.fkEngine AS engine_id,vp.fkTransmission AS transmission_id,vp.ChassisNoFrom AS chassis_from,vp.ChassisNoTo AS chassis_to,vp.fkPartnerGroup AS market_id FROM Document d JOIN DocumentProfile dp ON dp.fkDocument=d.Id JOIN basedata.dbo.VehicleProfile vp ON vp.Id COLLATE DATABASE_DEFAULT=dp.profileId COLLATE DATABASE_DEFAULT JOIN basedata.dbo.VehicleModel m ON m.Id=vp.fkVehicleModel JOIN basedata.dbo.ModelYear y ON y.Id=vp.fkModelYear WHERE UPPER(LTRIM(RTRIM(m.Description)))='XC90' AND LTRIM(RTRIM(y.Description))='2007') AS a" }
if ($ServiceCatalog) { Export-Query 'profile_descriptions' 'servicerep_en-US' "SELECT DISTINCT TOP 20000 vp.Id AS profile_id,vp.fkEngine AS engine_id,vp.fkTransmission AS transmission_id,pd.EngineDesc AS engine_desc,pd.TransmissionDesc AS transmission_desc,pd.PartnerGroupDesc AS market_desc,pd.FullTitle AS full_title FROM Document d JOIN DocumentProfile dp ON dp.fkDocument=d.Id JOIN basedata.dbo.VehicleProfile vp ON vp.Id COLLATE DATABASE_DEFAULT=dp.profileId COLLATE DATABASE_DEFAULT JOIN basedata.dbo.VehicleModel m ON m.Id=vp.fkVehicleModel JOIN basedata.dbo.ModelYear y ON y.Id=vp.fkModelYear LEFT JOIN basedata.dbo.VehicleProfileDescriptions pd ON pd.Id=vp.Id WHERE UPPER(LTRIM(RTRIM(m.Description)))='XC90' AND LTRIM(RTRIM(y.Description))='2007' ORDER BY profile_id,engine_id,transmission_id,engine_desc,transmission_desc,market_desc,full_title" }
Export-Query 'alternate_parameters' 'CarCom' "SELECT DISTINCT TOP 20000 v.id AS variant_id,b.id AS block_id,bp.id AS parent_block_id,bvparent.CompareValue AS identifier,bpt.identifier AS parenttype,b.offset AS bit_offset,b.length AS bits,dt.name AS datatype,s.definition AS scaling,dbo.GetTextFromLang(bv.fkT190_Text_Unit,'en-US') AS unit,dbo.GetTextFromLang(b.fkT190_Text,'en-US') AS name,meta.asMinRange AS minrange,meta.asMaxRange AS maxrange
FROM T100_EcuVariant v JOIN T144_BlockChild bc ON bc.fkT100_EcuVariant=v.id JOIN T141_Block b ON b.id=bc.fkT141_Block_Child AND b.fkT142_BlockType=8 JOIN T141_Block bp ON bp.id=bc.fkT141_Block_Parent JOIN T142_BlockType bpt ON bpt.id=bp.fkT142_BlockType JOIN T150_BlockValue bvparent ON bvparent.fkT141_Block=bp.id LEFT JOIN T150_BlockValue bv ON bv.fkT141_Block=b.id LEFT JOIN T143_BlockDataType dt ON dt.id=b.fkT143_BlockDataType LEFT JOIN T155_Scaling s ON s.id=bv.fkT155_Scaling LEFT JOIN T148_BlockMetaPARA meta ON meta.fkT141_Block=b.id AND meta.fkT100_EcuVariant=v.id
WHERE ($selection) AND b.fkT190_Text!=0 AND bvparent.CompareValue IS NOT NULL AND bvparent.CompareValue<>'' AND UPPER(bpt.identifier) IN ('REOFF','BLOFF')"
$w=New-Object System.IO.StreamWriter((Join-Path $OutDir 'status.csv'),$false,$utf8)
try { $w.WriteLine('dataset,status,rows,error'); foreach ($s in $status) { $w.WriteLine((@($s | ForEach-Object { Quote-Csv $_ }) -join ',')) } } finally { $w.Dispose() }
