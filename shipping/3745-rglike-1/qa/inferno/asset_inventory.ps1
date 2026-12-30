# Read only the existing offline asset mirror. No editor or client process.
[CmdletBinding()]
param(
    [string]$ClientRoot,
    [string]$OutputPath = (Join-Path $PSScriptRoot 'asset-inventory.json')
)
$ErrorActionPreference = 'Stop'
$candidate = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$project = (Get-Item -LiteralPath $candidate).Parent.Parent.FullName
if (-not $ClientRoot) { $ClientRoot = Join-Path $project 'runtime/client/DungeonCrawler' }
$bin = Join-Path $project 'tools/DndAssetProbe/bin/Release/net10.0'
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

function PackageMeta([string]$Path, [string]$Extension) {
    $assetPath = 'DungeonCrawler/Content/' + $Path.Substring(6) + $Extension
    if (-not $provider.Files.ContainsKey($assetPath)) { throw "Missing authored asset $assetPath" }
    $package = $provider.LoadPackage($assetPath)
    $bytes = $provider.Files[$assetPath].Read()
    $exports = @($package.ExportMap | ForEach-Object { $package.NameMap[$_.ObjectName.NameIndex].Name })
    $rootClass = $null
    if ($Extension -eq '.uasset') {
        $rootName = ($Path -split '/')[-1]
        $rootExports = @($package.ExportMap | Where-Object {$package.NameMap[$_.ObjectName.NameIndex].Name -eq $rootName})
        if ($rootExports.Count -ne 1) {throw "Missing or ambiguous root export $Path"}
        $rootClass = $package.ResolveObjectIndex($rootExports[0].ClassIndex).Name.ToString()
    }
    return @{path=$Path;sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes));
        exports=$exports; rootClass=$rootClass; names=@($package.NameMap | ForEach-Object {$_.Name})}
}

function NavigationMeta([string]$Path) {
    $meta = PackageMeta $Path '.umap'
    $match = 'NavMesh|NavData|NavigationSystem|NavLink|NavigationInvoker|NavModifier|FlyingNavigation|NavRelevant'
    return [ordered]@{
        path=$Path; sha256=$meta.sha256;
        navExports=@($meta.exports | Where-Object {$_ -match $match} | Sort-Object -Unique);
        navNames=@($meta.names | Where-Object {$_ -match $match} | Sort-Object -Unique)
    }
}

try {
    $metadata = Get-Content -LiteralPath (Join-Path $candidate 'research/evidence/map-generation-audit-20261107/Module-assets.json') -Raw | ConvertFrom-Json -AsHashtable
    $markers = Get-Content -LiteralPath (Join-Path $candidate 'framework/layout/inferno-markers.json') -Raw | ConvertFrom-Json -AsHashtable
    $textures = [ordered]@{}
    $navigation = [ordered]@{}
    foreach ($entry in $metadata | Where-Object {$_.data.Properties.'ModuleType[1]' -eq 6}) {
        $module = $entry.data.Name
        $path = ($entry.data.Properties.'MapImage[18]'.AssetPathName -split '\.')[0]
        $texture = PackageMeta $path '.uasset'
        $name = ($path -split '/')[-1]
        if ($name -notin $texture.exports -or $texture.rootClass -ne 'Texture2D') {
            throw "Missing native Texture2D export $path.$name"
        }
        $textures[$module] = [ordered]@{path=$path;objectName=$name;objectClass=$texture.rootClass;sha256=$texture.sha256}
        $navigation[$module] = [ordered]@{}
        foreach ($layer in 'A','D','S') {
            $nav = NavigationMeta $markers[$module][$layer].path
            if ($nav.sha256 -ne $markers[$module][$layer].sha256) {throw "Changed room package $module/$layer"}
            $navigation[$module][$layer] = $nav
        }
    }
    $hosts = @(
        '/Game/DungeonCrawler/Maps/Dungeon/Layouts/Inferno_5x5_R_P',
        '/Game/DungeonCrawler/Maps/Dungeon/Layouts/Inferno_5x5_HR_R_P',
        '/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Inferno_DownRooms',
        '/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Inferno_Env'
    ) | ForEach-Object {NavigationMeta $_}
    [ordered]@{textures=$textures;rooms=$navigation;hosts=@($hosts)} |
        ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutputPath -Encoding utf8
    Write-Output ('Verified {0} map textures, {1} room package sets and {2} navigation host packages' -f $textures.Count,$navigation.Count,$hosts.Count)
} finally { $provider.Dispose() }
