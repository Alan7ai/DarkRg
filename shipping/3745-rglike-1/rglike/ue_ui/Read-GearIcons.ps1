[CmdletBinding()]
param(
    [string]$ClientRoot,
    [switch]$Write
)

$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
if (-not $ClientRoot) { $ClientRoot = Join-Path $project 'runtime/client/DungeonCrawler' }
$bin = Join-Path $project 'tools/DndAssetProbe/bin/Release/net10.0'
$catalog = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../gear_pool/catalog.json') -Raw | ConvertFrom-Json -AsHashtable
$native = Get-Content -LiteralPath (Join-Path $project $catalog.provenance.items.path) -Raw | ConvertFrom-Json -AsHashtable
$nativeById = @{}
foreach ($row in $native.records) { $nativeById[$row.id] = $row }
$outputPath = Join-Path $PSScriptRoot 'gear_icons.json'

function Get-LocalPackagePath([string]$GamePath) {
    if (-not $GamePath.StartsWith('/Game/', [StringComparison]::Ordinal)) {
        throw "Expected a /Game/ package path: $GamePath"
    }
    return 'DungeonCrawler/Content/' + $GamePath.Substring(6) + '.uasset'
}

function Read-TextureSize($Package, [int]$ExportIndex, $File) {
    $pixels = $Package.ExportsLazy[$ExportIndex].Value.PlatformData
    if ($pixels.SizeX -gt 0 -and $pixels.SizeY -gt 0) {
        return @{ width = [int]$pixels.SizeX; height = [int]$pixels.SizeY }
    }

    # The metadata-only reader lacks the unversioned UObject property schema.
    # Read the fixed prefix of cooked FTexturePlatformData, keyed by its
    # null-terminated pixel-format FString. The preceding fields are SizeX,
    # SizeY, PackedData and string length, all serialized as four-byte values.
    $export = $Package.ExportMap[$ExportIndex]
    $bytes = $File.Read()
    $start = [int]($Package.Summary.TotalHeaderSize + $Export.CookedSerialOffset)
    $length = [int][Math]::Min(512, $Export.CookedSerialSize)
    $prefix = [Text.Encoding]::ASCII.GetString($bytes, $start, $length)
    $formats = @($Package.NameMap | ForEach-Object Name | Where-Object { $_ -cmatch '^PF_[A-Za-z0-9_]+$' })
    $sizes = @(
        foreach ($format in $formats) {
            foreach ($match in [regex]::Matches($prefix, [regex]::Escape($format + [char]0))) {
                if ($match.Index -lt 16) { continue }
                $formatOffset = $start + $match.Index
                if ([BitConverter]::ToInt32($bytes, $formatOffset - 4) -ne $match.Length) { continue }
                $packedData = [BitConverter]::ToUInt32($bytes, $formatOffset - 8)
                $width = [BitConverter]::ToInt32($bytes, $formatOffset - 16)
                $height = [BitConverter]::ToInt32($bytes, $formatOffset - 12)
                if (($packedData -band 0x3fffffff) -eq 1 -and
                    $width -ge 1 -and $width -le 4096 -and $height -ge 1 -and $height -le 4096) {
                    @{ width = $width; height = $height }
                }
            }
        }
    )
    if ($sizes.Count -ne 1) { throw "Expected one cooked texture size in $($File.Path)" }
    return $sizes[0]
}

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

$icons = [ordered]@{}
$textures = @{}
try {
    $provider.Initialize()
    $null = $provider.MountAsync().GetAwaiter().GetResult()
    foreach ($itemId in $catalog.items.Keys) {
        $item = $catalog.items[$itemId]
        $row = $nativeById[$itemId]
        if (-not $row -or $row.sha256 -cne $item.sourceSHA256) {
            throw "The native item row differs from the equipment catalog: $itemId"
        }
        $art = $row.decoded.Properties['ArtData[28]'].AssetPathName
        if ($art -cnotmatch '^(/Game/[^.]+)\.[^.:]+$') { throw "Invalid native ArtData reference for $itemId" }
        $package = $provider.LoadPackage((Get-LocalPackagePath $Matches[1]))

        # This is the icon imported by the exact ArtData variant for the item.
        $imports = @($package.ImportedPackages.Value | ForEach-Object Name | Where-Object {
            $_ -cmatch '^/Game/DungeonCrawler/Item/(?:[^/]+/)+Item_Icon_[^/]+$'
        } | Sort-Object -Unique -CaseSensitive)
        if ($imports.Count -ne 1) { throw "Expected one item icon import for $itemId. Found: $($imports -join ', ')" }
        $icon = $imports[0]
        if (-not $textures.ContainsKey($icon)) {
            $textureFile = $provider.Files[(Get-LocalPackagePath $icon)]
            $texturePackage = $provider.LoadPackage($textureFile)
            $textureName = $icon.Split('/')[-1]
            $indices = @(for ($index = 0; $index -lt $texturePackage.ExportMap.Count; $index++) {
                $export = $texturePackage.ExportMap[$index]
                if ($texturePackage.ResolveObjectIndex($export.ClassIndex).Name.ToString() -ceq 'Texture2D' -and
                    $texturePackage.ExportsLazy[$index].Value.Name -ceq $textureName) {
                    $index
                }
            })
            if ($indices.Count -ne 1) {
                throw "Expected one Texture2D export named $textureName in $icon"
            }
            $size = Read-TextureSize $texturePackage $indices[0] $textureFile
            $textures[$icon] = @{
                path = "$icon.$textureName"
                width = $size.width
                height = $size.height
            }
        }
        $texture = $textures[$icon]
        $icons[$itemId] = [ordered]@{
            path = $texture.path
            family = $item.family
            width = $texture.width
            height = $texture.height
            rarity = $item.rarity
        }
    }
} finally { $provider.Dispose() }

$json = ($icons | ConvertTo-Json -Depth 4) + "`n"
$json = $json.Replace("`r`n", "`n")
if ($Write) {
    [IO.File]::WriteAllText($outputPath, $json)
} elseif (-not (Test-Path -LiteralPath $outputPath) -or
    [IO.File]::ReadAllText($outputPath).Replace("`r`n", "`n") -cne $json) {
    throw 'gear_icons.json differs from the native resource metadata. Use -Write to regenerate it.'
}
Write-Output "Verified $($icons.Count) equipment IDs and $($textures.Count) native Texture2D references."
