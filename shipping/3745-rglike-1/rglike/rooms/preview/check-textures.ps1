[CmdletBinding()]
param([switch]$Write)

$ErrorActionPreference = 'Stop'
$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../../..')).Path
$mirror = Join-Path $workspace 'runtime/client/DungeonCrawler/Content/Paks'
$bin = Join-Path $workspace 'tools/DndAssetProbe/bin/Release/net10.0'
$roomCatalog = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../rooms.json') -Raw | ConvertFrom-Json -AsHashtable
$moduleFile = Join-Path $workspace 'candidates/3745/research/evidence/map-generation-audit-20261107/Module-assets.json'
$moduleRows = Get-Content -LiteralPath $moduleFile -Raw | ConvertFrom-Json -AsHashtable
$mapImages = @{}
foreach ($module in $moduleRows) {
    $key = $module.data.Properties.Keys | Where-Object { $_ -match '^MapImage(\[\d+\])?$' }
    if ($key) { $mapImages[$module.data.Name] = $module.data.Properties[$key].AssetPathName }
}
$rooms = @(foreach ($floor in $roomCatalog.floors.Values) { $floor.normal + $floor.boss })
$extraBoss = 'Id_DungeonModule_DarkRitualRoom_04'
$rooms += @{id = $extraBoss; mapImage = ($mapImages[$extraBoss] -split '\.')[0]}

Get-ChildItem -LiteralPath $bin -Filter '*.dll' | ForEach-Object {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($_.FullName) } catch {}
}
$probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'DndAssetProbe.dll'))
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new($mirror, [IO.SearchOption]::TopDirectoryOnly,
    $version, [StringComparer]::OrdinalIgnoreCase)
$provider.ReadScriptData = $true
$provider.ReadShaderMaps = $false
$provider.SkipReferencedTextures = $true
$provider.UseLazyPackageSerialization = $true
$provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('MetadataOnlyMappings'), $true)
$provider.Initialize()
$null = $provider.MountAsync().GetAwaiter().GetResult()

try {
    $rows = @(foreach ($room in $rooms) {
        $reference = $mapImages[$room.id]
        $row = [ordered]@{id = $room.id; packagePath = $room.mapImage; objectPath = $null; class = $null; evidence = 'no_reference'}
        if ($reference) {
            $referencePackage, $objectName = $reference -split '\.', 2
            if ($referencePackage -cne $room.mapImage -or -not $objectName) {
                throw "Native MapImage disagrees with room catalog for $($room.id)"
            }
            $file = 'DungeonCrawler/Content/' + $referencePackage.Substring(6) + '.uasset'
            $row.evidence = 'package_missing'
            if ($provider.Files.ContainsKey($file)) {
                $package = $provider.LoadPackage($provider.Files[$file])
                $row.evidence = 'named_export_missing'
                foreach ($entry in $package.ExportMap) {
                    $name = $package.NameMap[$entry.ObjectName.NameIndex].Name
                    if ($name -cne $objectName) { continue }
                    $resolvedClass = $package.ResolveObjectIndex($entry.ClassIndex)
                    $row.class = if ($resolvedClass) { $resolvedClass.Name.ToString() }
                    $row.evidence = 'export_class_mismatch'
                    if ($row.class -ceq 'Texture2D') {
                        $row.objectPath = $reference
                        $row.evidence = 'native_package_export'
                    }
                    break
                }
            }
        }
        [pscustomobject]$row
    })
} finally {
    $provider.Dispose()
}

$json = ConvertTo-Json -InputObject $rows -Depth 5
if ($Write) {
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'texture-evidence.json'), $json + "`n")
} else {
    $json
}
