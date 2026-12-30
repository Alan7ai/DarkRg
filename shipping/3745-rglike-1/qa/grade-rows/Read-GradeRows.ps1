#requires -Version 7.6
# Run with pwsh -NoProfile -File ./Read-GradeRows.ps1 to compare with the checked-in snapshot.
# Add -Update to rebuild grade-rows.json. Reads only the offline asset mirror and project catalog.
[CmdletBinding()]
param([switch]$Update)
$ErrorActionPreference = 'Stop'
$candidate = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$project = (Resolve-Path (Join-Path $candidate '../..')).Path
$bin = Join-Path $project 'tools/DndAssetProbe/bin/Release/net10.0'
$target = Join-Path $PSScriptRoot 'grade-rows.json'
$v2 = '/Game/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/'
$content = 'DungeonCrawler/Content/'
$prefix = $content + $v2.Substring(6)

# Same local DCSpawnerItemData schema as framework/generation/Read-GradeAssets.ps1.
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
function Get-Spawner($file) {
    $pkg = $provider.LoadPackage($file)
    $bytes = $provider.Files[$file].Read()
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
    $empty = @(for ($i=0; $i -lt $rows.Count; $i++) {
        $r = $rows[$i]
        if (!$r.monster -and !$r.props -and !$r.loot -and !$r.lookup -and !$r.holder) { $i }
    })
    return [ordered]@{
        sha256 = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
        exportOffset = $start
        exportBytes = [int]$export.CookedSerialSize
        rowCount = $count
        emptyRows = $empty
        rows = $rows
    }
}

try {
    $provider.Initialize()
    $null = $provider.MountAsync().GetAwaiter().GetResult()
    $resources = [ordered]@{}
    # Base and update containers may enumerate the same path. Use the mounted winner once.
    [string[]]$files = @($provider.Files.Keys | Where-Object {
        $_.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -and $_.EndsWith('.uasset')
    } | Sort-Object -Unique)
    [Array]::Sort($files, [StringComparer]::Ordinal)
    foreach ($file in $files) {
        $id = [IO.Path]::GetFileNameWithoutExtension($file)
        $resources.Add($id, (Get-Spawner $file))
    }
    foreach ($name in 'Banshee','SpectralKnight','DeathBeetle','GhostKing','Lich','SkeletonWarlord',
                        'LivingArmor','LivingStatue','GiantSpider','SpiderMummy') {
        if (!$resources.Contains("Id_Spawner_New_Monster_$name")) { throw "Missing $name" }
    }
    foreach ($name in 'Id_Spawner_Monster_DemonOverseer','Id_Spawner_New_Props_SpiderPot') {
        if (!$resources.Contains($name)) { throw "Missing $name" }
    }

    # Package references cover spawners whose object name differs from the actor class.
    # A dependency alone does not prove that its actor spawned during a particular run.
    $catalog = Join-Path $candidate 'framework/layout/catalog.cjs'
    $modules = & node -e 'const {getCatalog}=require(process.argv[1]); console.log(JSON.stringify(Object.fromEntries(["ruins","crypt","inferno"].map(f=>[f,getCatalog(f).modules.flatMap(m=>Object.values(m.layers))]))))' $catalog |
        ConvertFrom-Json -AsHashtable
    if ($LASTEXITCODE -ne 0) { throw 'Could not load room catalog' }
    $imports = [ordered]@{}
    foreach ($floor in 'ruins','crypt','inferno') {
        $imports[$floor] = [ordered]@{}
        [string[]]$layers = $modules[$floor] | Sort-Object -Unique
        [Array]::Sort($layers, [StringComparer]::Ordinal)
        foreach ($layer in $layers) {
            $pkg = $provider.LoadPackage($content + $layer.Substring(6) + '.umap')
            [string[]]$ids = @(foreach ($imp in $pkg.ImportedPackages.Value) {
                if ($imp.Name -like "$v2*") {
                    $id = $imp.Name.Substring($v2.Length)
                    if (!$resources.Contains($id)) { throw "Missing $id in $layer" }
                    $id
                }
            })
            [Array]::Sort($ids, [StringComparer]::Ordinal)
            if ($ids.Length) { $imports[$floor][$layer] = $ids }
        }
    }
    $pots = [ordered]@{}
    foreach ($suffix in '','_Elite','_Nightmare') {
        $path = '/Game/DungeonCrawler/Props/Crypt/SpiderPot/BP_SpiderPot' + $suffix
        $pkg = $provider.LoadPackage($content + $path.Substring(6) + '.uasset')
        $pots[$path] = @($pkg.NameMap | ForEach-Object Name | Where-Object { $_ -match '^Id_Monster_SpiderMummy_' })
        if (!$pots[$path].Count) { throw "No SpiderMummy reference for $path" }
    }
    $snapshot = [ordered]@{
        mirror = 'runtime/client/DungeonCrawler/Content/Paks'
        resourceRoot = $v2
        schema = 'tools/DndAssetProbe/FloorPortalSpawnerData2823.cs'
        notes = 'All V2 spawner rows in original order. emptyRows lists zero-based indices without a resource or holder. Rates are raw values. Missing limit, excluded and holder mean zero, empty and null. Module imports and spider pot name references are static evidence only.'
        resourceCount = $resources.Count
        spiderPotNames = $pots
        resources = $resources
        moduleImports = $imports
    }
    $json = ConvertTo-Json -InputObject $snapshot -Depth 40 -Compress
    if ($Update) {
        [IO.File]::WriteAllText($target, $json + "`n", [Text.UTF8Encoding]::new($false))
    } elseif (![IO.File]::Exists($target) -or [IO.File]::ReadAllText($target).TrimEnd() -cne $json) {
        throw 'Local grade rows differ from grade-rows.json. Review local mirror and catalog before refreshing.'
    }
    Write-Output "Verified $($resources.Count) V2 spawners and the three module catalogs."
} finally {
    $provider.Dispose()
}
