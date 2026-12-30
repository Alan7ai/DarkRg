# Validate the existing offline asset mirror without extracting resources.
[CmdletBinding()]
param(
    [string]$ClientRoot,
    [string]$OutputPath = (Join-Path $PSScriptRoot 'immunity-resource.json')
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

try {
    $provider.Initialize()
    $null = $provider.MountAsync().GetAwaiter().GetResult()
    $assetPath = 'DungeonCrawler/Content/DungeonCrawler/Data/DataAsset/Cheat/GE_DamageImmune_CHEAT.uasset'
    if (-not $provider.Files.ContainsKey($assetPath)) { throw "Missing original asset $assetPath" }
    $package = $provider.LoadPackage($assetPath)
    $bytes = $provider.Files[$assetPath].Read()
    $sha256 = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
    $expectedHash = 'BDB50997DDE92201B6069B9738760B97FE962E480ED162E21ADF06135C851F97'
    if ($sha256 -ne $expectedHash) { throw "Original asset digest differs: $sha256" }

    $rootName = 'GE_DamageImmune_CHEAT'
    $rootExports = @($package.ExportMap | Where-Object {$package.NameMap[$_.ObjectName.NameIndex].Name -ceq $rootName})
    if ($rootExports.Count -ne 1) { throw "Missing or ambiguous root export $rootName" }
    $rootClass = $package.ResolveObjectIndex($rootExports[0].ClassIndex).Name.ToString()
    if ($rootClass -cne 'DesignDataAssetGameplayEffect') { throw "Unexpected class $rootClass" }
    $names = @($package.NameMap | ForEach-Object {$_.Name})
    $tagNames = @($names | Where-Object {$_ -cmatch '^[A-Za-z_]\w*(\.[A-Za-z_]\w*)+$'})
    $expectedTag = 'State.Immune.Damage'
    if ($tagNames.Count -ne 1 -or $tagNames[0] -cne $expectedTag) {
        throw ('Unexpected original asset tag names: ' + ($tagNames -join ', '))
    }

    $graphPath = 'framework/ue/dev_graph.py'
    $graph = Get-Content -LiteralPath (Join-Path $candidate $graphPath) -Raw
    $tagAssignments = [regex]::Matches($graph, '(?m)^dev_tag\s*=\s*''\(TagName="([^"]+)"\)''\s*$')
    if ($tagAssignments.Count -ne 1 -or $tagAssignments[0].Groups[1].Value -cne $expectedTag) {
        throw 'Candidate developer graph does not select the original immunity tag'
    }
    if (-not $graph.Contains('SingleTag=dev_tag') -or -not $graph.Contains('GameplayTags=dev_tags()')) {
        throw 'Candidate developer graph does not pass the selected tag to GAS'
    }

    [ordered]@{
        assetPath = $assetPath
        sha256 = $sha256
        rootExport = $rootName
        rootClass = $rootClass
        tagNames = $tagNames
        metadataNames = $names
        candidateGraph = $graphPath
        candidateTag = $tagAssignments[0].Groups[1].Value
        verified = $true
    } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $OutputPath -Encoding utf8
    Write-Output "Verified $rootName ($rootClass), original and candidate tag $expectedTag"
} finally { $provider.Dispose() }
