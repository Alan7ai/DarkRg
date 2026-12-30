#requires -Version 7.6
# Read-only. Emit one JSON object per requested spawner in list order.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$ListFile, [string]$VerifyContainer)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$ids=Get-Content -Raw -LiteralPath $ListFile | ConvertFrom-Json -NoEnumerate
if ($ids -isnot [array] -or $ids.Count -notin 1..80) { throw 'Expected a JSON array of 1 to 80 spawner IDs' }
foreach ($id in $ids) {
    if ($id -isnot [string] -or $id -cnotmatch '\AId_Spawner_[A-Za-z0-9_]+\z') { throw "Invalid spawner ID $id" }
}
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$bin=Join-Path $project 'tools/DndAssetProbe/bin/Release/net10.0'
$prefix='DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/'
# Use the same mappings and row shape as qa/grade-rows/Read-GradeRows.ps1.
foreach ($file in Get-ChildItem -LiteralPath $bin -Filter '*.dll') {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($file.FullName) }
    catch [System.IO.FileLoadException] {} # A shared dependency can already be loaded.
    catch [System.BadImageFormatException] {} # Native dependencies.
}
$probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'DndAssetProbe.dll'))
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new((Join-Path $project 'runtime/client/DungeonCrawler'),
    [IO.SearchOption]::AllDirectories, $version, [StringComparer]::OrdinalIgnoreCase)
$provider.ReadScriptData = $true
$provider.ReadShaderMaps = $false
$provider.SkipReferencedTextures = $true
$provider.UseLazyPackageSerialization = $true
$provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('FloorPortalSpawnerMappings2823'), $true)

function Get-Id($reference) {
    if ($reference.AssetPathName) { return ($reference.AssetPathName -split '\.')[-1] }
    return $null
}
function Get-Row($row) {
    if (!$row.Contains('SpawnRate[5]') -or !$row.Contains('MonsterId[3]') -or !$row.Contains('PropsId[4]')) {
        throw 'Unexpected DCSpawnerItemData schema'
    }
    $out = [ordered]@{
        grades = @($row['DungeonGrades[1]'])
        monster = Get-Id $row['MonsterId[3]']
        props = Get-Id $row['PropsId[4]']
        loot = Get-Id $row['LootDropGroupId[2]']
        lookup = Get-Id $row['LookupId']
        rate = $row['SpawnRate[5]']
    }
    if ($row['SessionSpawnLimit[7]']) { $out.limit = $row['SessionSpawnLimit[7]'] }
    if ($row['ExcludedPlayModeTags[8]'].Count) { $out.excluded = $row['ExcludedPlayModeTags[8]'] }
    if ($row['ItemHolderActorClassOverride[6]']) { $out.holder = $row['ItemHolderActorClassOverride[6]'] }
    return $out
}
function Get-SpawnerRows($entry, $bytes, $file) {
    $pkg = $provider.LoadPackage($entry)

    $export = $pkg.ExportMap[0]
    $start = [int]($pkg.Summary.TotalHeaderSize + $export.CookedSerialOffset)
    # This mirror serializes two successive properties, starting with SpawnerItemArray.
    # Cross-check the actual array length before interpreting any zero-valued row.
    if ([BitConverter]::ToUInt16($bytes,$start) -ne 0x0500) { throw "Unknown property header in $file" }
    $count = [BitConverter]::ToInt32($bytes, $start + 2)
    $asset = [Newtonsoft.Json.JsonConvert]::SerializeObject($pkg.ExportsLazy[0].Value) |
        ConvertFrom-Json -AsHashtable -Depth 100
    $native = $asset.Properties.SpawnerItemArray
    if ($asset.Type -ne 'DCSpawnerDataAsset' -or $asset.Name -cne [IO.Path]::GetFileNameWithoutExtension($file) -or
        $count -ne $native.Count) { throw "Invalid export or count in $file" }
    $rows = @(foreach ($item in $native) { Get-Row $item })
    return ,$rows
}

try {
    $provider.Initialize()
    $stock=(Get-Content -LiteralPath (Join-Path $PSScriptRoot '../../qa/grade-rows/grade-rows.json') -Raw | ConvertFrom-Json -AsHashtable -Depth 100).resources
    if ($VerifyContainer) {
        $toc=(Resolve-Path -LiteralPath $VerifyContainer).Path
        $null=$provider.RegisterVfs($toc)
    }
    $null=$provider.MountAsync().GetAwaiter().GetResult()
    foreach ($id in $ids) {
        $file=$prefix+$id+'.uasset'
        $entry=$provider.Files[$file]
        if (!$entry) { throw "Missing spawner $id" }
        $cid=$entry.ChunkId
        $raw=[BitConverter]::GetBytes([uint64]$cid.ChunkId)+[BitConverter]::GetBytes([uint16]$cid._chunkIndex)+[byte]$cid._padding+[byte]$cid.ChunkType
        $record=[ordered]@{ id=$id; chunk=[Convert]::ToHexString([byte[]]$raw).ToLowerInvariant(); container=$entry.Vfs.Name }
        $bytes=$entry.Read()
        if ($VerifyContainer) {
            if ($entry.Vfs.Path -ne $toc) { throw "Unexpected source for $id ($($entry.Vfs.Path)), expected $toc" }
            $record.sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
            $record.rows=Get-SpawnerRows $entry $bytes $file
        } else {
            $hash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
            if ($hash -cne $stock[$id].sha256) { throw "Stock SHA256 mismatch for $id in $($entry.Vfs.Name)" }
            $record.bytes=[Convert]::ToBase64String($bytes)
        }
        ConvertTo-Json -InputObject $record -Depth 40 -Compress
    }
} finally {
    $provider.Dispose()
}

