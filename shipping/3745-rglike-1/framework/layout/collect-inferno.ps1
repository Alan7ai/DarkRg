# Read authored module markers from the installed offline asset mirror.
[CmdletBinding()]
param(
    [string]$ClientRoot,
    [string]$OutputPath = (Join-Path $PSScriptRoot 'inferno-markers.json')
)
$ErrorActionPreference = 'Stop'
$root = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
if (-not $ClientRoot) { $ClientRoot = Join-Path $root '../../runtime/client/DungeonCrawler' }
$bin = (Resolve-Path (Join-Path $root '../../tools/DndAssetProbe/bin/Release/net10.0')).Path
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

function Get-PackageMarkers($Package, $Bytes) {
    $header = $Package.Summary.TotalHeaderSize
    $imports = $Package.ImportedPackages.Value
    $exports = [BitConverter]::ToUInt32($Bytes, 32)
    $children = @{}
    for ($index = 0; $index -lt $Package.ExportMap.Length; $index++) {
        $owner = [BitConverter]::ToUInt64($Bytes, $exports + $index * 72 + 24)
        if (-not $children.ContainsKey($owner)) { $children[$owner] = [Collections.Generic.List[int]]::new() }
        $children[$owner].Add($index)
    }
    for ($index = 0; $index -lt $Package.ExportMap.Length; $index++) {
        $ex = $Package.ExportMap[$index]
        $name = $Package.NameMap[$ex.ObjectName.NameIndex].Name
        if ($name -notmatch '^(BP_.*(Portal|Connector|Stair).*_C|BP_GameSpawner_C|DCPlayerStart)$') { continue }
        $kind = $null
        if ($name -eq 'BP_GameSpawner_C') {
            if ($ex.CookedSerialSize -lt 46) { continue }
            $ref = [BitConverter]::ToInt32($Bytes, [int]($header + $ex.CookedSerialOffset + 42))
            if ($ref -ge 0 -or -$ref -gt $Package.ImportMap.Length) { continue }
            $offset = [BitConverter]::ToUInt32($Bytes, 28) + (-$ref - 1) * 8
            $packageIndexAndType = [BitConverter]::ToUInt32($Bytes, $offset + 4)
            $packageIndex = $packageIndexAndType -band 0x3fffffff
            if (($packageIndexAndType -shr 30) -ne 2 -or $packageIndex -ge $imports.Count) { continue }
            $kind = ($imports[$packageIndex].Name -split '/')[-1]
            if ($kind -notmatch '^Id_Spawner_') { continue }
        }
        # IoStore OuterIndex is FPackageObjectIndex, with zero-based exports.
        $components = @(foreach ($childIndex in $children[[uint64]$index]) {
            $child = $Package.ExportMap[$childIndex]
            $componentName = $Package.NameMap[$child.ObjectName.NameIndex].Name
            if ($name -notin 'DCPlayerStart','BP_EndlessPortalEscape_C','BP_PedestalPortal_C' -and
                $componentName -notmatch '^(SceneComponent|Root|RootComponent|CapsuleComponent|CollisionCapsule|Sphere|DefaultSceneRoot)$') { continue }
            [ordered]@{name=$componentName; index=$childIndex; body=[Convert]::ToHexString($Bytes,
                [int]($header + $child.CookedSerialOffset), [int]$child.CookedSerialSize)}
        })
        [ordered]@{name=$name; index=$index; number=[BitConverter]::ToUInt32($Bytes, $exports + $index * 72 + 20);
            kind=$kind; components=$components}
    }
}

try {
    $metadata = Get-Content (Join-Path $root 'research/evidence/map-generation-audit-20261107/Module-assets.json') -Raw |
        ConvertFrom-Json -AsHashtable
    $records = [ordered]@{}
    foreach ($module in $metadata) {
        $properties = $module.data.Properties
        if ($properties.'ModuleType[1]' -ne 6) { continue }
        $paths = @{
            A = $properties.'SubLevelAssetA[12]'.AssetPathName
            D = $properties.'SubLevelAssetD_HR[14]'.AssetPathName
            S = $properties.'SubLevelAssetS[16]'.AssetPathName
        }
        if ([string]::IsNullOrEmpty($paths.D)) { $paths.D = $properties.'SubLevelAssetD[13]'.AssetPathName }
        $record = [ordered]@{}
        foreach ($key in 'A','D','S') {
            $path = ($paths[$key] -split '\.')[0]
            if ($path -notlike '/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/*') { continue }
            $assetPath = 'DungeonCrawler/Content/' + $path.Substring(6) + '.umap'
            if (-not $provider.Files.ContainsKey($assetPath)) { continue }
            $bytes = $provider.Files[$assetPath].Read()
            $package = $provider.LoadPackage($assetPath)
            $record[$key] = [ordered]@{path=$path; sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes));
                actors=@(Get-PackageMarkers $package $bytes)}
        }
        $records[$module.data.Name] = $record
        Write-Output "$($module.data.Name) $($record.Count) layers"
    }
    $records | ConvertTo-Json -Depth 11 -Compress | Set-Content -LiteralPath $OutputPath -Encoding utf8
} finally { $provider.Dispose() }



