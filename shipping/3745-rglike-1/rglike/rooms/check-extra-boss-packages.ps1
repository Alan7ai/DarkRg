[CmdletBinding()]
param(
    [string]$ClientRoot
)

$ErrorActionPreference = 'Stop'
$candidate = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../3745')).Path
$workspace = (Resolve-Path -LiteralPath (Join-Path $candidate '../..')).Path
if (-not $ClientRoot) { $ClientRoot = Join-Path $workspace 'runtime/client/DungeonCrawler' }
$bin = Join-Path $workspace 'tools/DndAssetProbe/bin/Release/net10.0'
Get-ChildItem -LiteralPath $bin -Filter '*.dll' | ForEach-Object {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($_.FullName) } catch {}
}
$probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'DndAssetProbe.dll'))
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new($ClientRoot, [IO.SearchOption]::AllDirectories,
    $version, [StringComparer]::OrdinalIgnoreCase)
$provider.ReadScriptData = $true
$provider.ReadShaderMaps = $false
$provider.SkipReferencedTextures = $true
$provider.UseLazyPackageSerialization = $true
$provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('MetadataOnlyMappings'), $true)
$provider.Initialize()
$null = $provider.MountAsync().GetAwaiter().GetResult()

function Get-PackageEvidence($Package, [byte[]]$Bytes) {
    $imports = $Package.ImportedPackages.Value
    $header = $Package.Summary.TotalHeaderSize
    $importOffset = [BitConverter]::ToUInt32($Bytes, 28)
    $refs = @{}
    for ($index = 0; $index -lt $Package.ImportMap.Length; $index++) {
        $typed = [BitConverter]::ToUInt32($Bytes, $importOffset + $index * 8 + 4)
        $packageIndex = $typed -band 0x3fffffff
        if (($typed -shr 30) -ne 2 -or $packageIndex -ge $imports.Count) { continue }
        $name = ($imports[$packageIndex].Name -split '/')[-1]
        if ($name -match '^(Id_Spawner_.*Monster|Id_Spawner_.*BossReward)') { $refs[-1 - $index] = $name }
    }
    $starts = [Collections.Generic.List[int]]::new()
    $placements = @(for ($index = 0; $index -lt $Package.ExportMap.Length; $index++) {
        $export = $Package.ExportMap[$index]
        $name = $Package.NameMap[$export.ObjectName.NameIndex].Name
        if ($name -eq 'DCPlayerStart') { $starts.Add($index) }
        if ($export.CookedSerialSize -lt 46 -or $export.CookedSerialSize -gt 1024) { continue }
        $offset = [int]($header + $export.CookedSerialOffset)
        $ref = [BitConverter]::ToInt32($Bytes, $offset + 42)
        if (-not $refs.ContainsKey($ref)) { continue }
        $spawner = $refs[$ref]
        $body = [Text.Encoding]::ASCII.GetString($Bytes, $offset, [int]$export.CookedSerialSize)
        if ($body.Contains('GameSpawner_' + $spawner)) {
            [pscustomobject]@{exportIndex=$index; objectBaseName=$name; spawner=$spawner}
        }
    })
    [pscustomobject]@{starts=@($starts.ToArray()); placements=@($placements)}
}

try {
    $metadataPath = Join-Path $candidate 'research/evidence/map-generation-audit-20261107/Module-assets.json'
    $metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json -AsHashtable
    $extra = @('Id_DungeonModule_DarkRitualRoom_04', 'Id_DungeonModule_SpiderCave_01',
        'Id_DungeonModule_Ruins_Barbican_01', 'Id_DungeonModule_Ruins_GreatHall_01_Destroyed',
        'Id_DungeonModule_Crypt_DarkRitualRoom_01', 'Id_DungeonModule_DemonOverseersDominion')
    foreach ($item in $metadata) {
        $module = $item.data
        if ($module.Name -notin $extra) { continue }
        $keys = 'SubLevelAssetA[12]', 'SubLevelAssetD[13]', 'SubLevelAssetD_HR[14]', 'SubLevelAssetS[16]'
        $paths = $keys | ForEach-Object { ($module.Properties[$_].AssetPathName -split '\.')[0] } |
            Where-Object { $_ } | Select-Object -Unique
        foreach ($path in $paths) {
            $file = 'DungeonCrawler/Content/' + $path.Substring(6) + '.umap'
            $exists = $provider.Files.ContainsKey($file)
            $evidence = if ($exists) {
                $package = $provider.LoadPackage($file)
                $bytes = $provider.Files[$file].Read()
                Get-PackageEvidence -Package $package -Bytes $bytes
            }
            [pscustomobject]@{module=$module.Name; path=$path; available=$exists; evidence=$evidence}
        }
    }
} finally {
    $provider.Dispose()
}
