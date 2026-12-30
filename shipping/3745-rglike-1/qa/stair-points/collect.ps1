# Read authored module markers from the installed offline asset mirror.
[CmdletBinding()]
param(
    [string]$ClientRoot
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot "../../../..")).Path
if (-not $ClientRoot) { $ClientRoot = Join-Path $root 'runtime/client/DungeonCrawler' }
$bin = Join-Path $root 'tools/DndAssetProbe/bin/Release/net10.0'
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

# Position-bearing prefixes only. IoStore Outers use zero-based export indexes.
try {
    $layers = node -e "const {getCatalog}=require(process.argv[1]);for(const f of ['ruins','crypt','inferno']) for(const m of getCatalog(f).modules) for(const layer of Object.keys(m.layers)){const points=(f==='crypt'?[]:m.portalPoints).filter(p=>p.layer===layer);const exits=m.exits.filter(p=>p.layer===layer);if(points.length||exits.length)console.log(JSON.stringify({moduleId:m.moduleId,layer,path:m.layers[layer],hash:m.layerSha256[layer],points,exits}));}" (Join-Path $PSScriptRoot '../../framework/layout/catalog.cjs') | ForEach-Object { ConvertFrom-Json $_ }
    if ($LASTEXITCODE -ne 0 -or !$layers) { throw 'No layout catalog' }
    $stairs = [Collections.Generic.List[object]]::new()
    $portals = foreach ($r in $layers) {
        $path = 'DungeonCrawler/Content/' + $r.path.Substring(6) + '.umap'
        $bytes = $provider.Files[$path].Read()
        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ne $r.hash) { throw $path }
        $package = $provider.LoadPackage($path)
        $header = $package.Summary.TotalHeaderSize
        $exports = [BitConverter]::ToUInt32($bytes,32)
        $byIndex = @{}
        foreach ($p in $r.points + $r.exits) {
            $actor = $package.ExportMap[$p.exportIndex]
            $actorName = $package.NameMap[$actor.ObjectName.NameIndex].Name
            $number = [BitConverter]::ToUInt32($bytes,$exports+$p.exportIndex*72+20)
            $expected = switch ($p.kind) {
                'escape' { 'BP_FixedStairEscape_C' }
                'down' { 'BP_FixedStairDown_C' }
                default { $p.actorClass }
            }
            if ($actorName -ne $expected -or ($null -ne $p.actorNumber -and $number -ne $p.actorNumber)) {
                throw "$path wrong owner $($p.exportIndex)"
            }
            $byIndex[[uint64]$p.exportIndex] = $p
        }
        $records = @(for ($i=0;$i -lt $package.ExportMap.Length;$i++) {
            $owner = [BitConverter]::ToUInt64($bytes,$exports+$i*72+24)
            if (-not $byIndex.ContainsKey($owner)) { continue }
            $ex = $package.ExportMap[$i]
            $n = $package.NameMap[$ex.ObjectName.NameIndex].Name
            if ($n -notin 'RootScene','SceneComponent','Root') { continue }
            $size = if ($n -eq 'SceneComponent') {34} else {31}
            if ($ex.CookedSerialSize -lt $size) { throw "$path short component $i" }
            [ordered]@{owner=$owner;index=$i;name=$n;body=[Convert]::ToHexString($bytes,[int]($header+$ex.CookedSerialOffset),$size)}
        })
        foreach ($e in $r.exits) {
            $components = @($records | Where-Object owner -eq $e.exportIndex)
            if ($components.Count -ne 1 -or $components[0].name -ne 'RootScene') { throw "$path unknown stair" }
            $stairs.Add([ordered]@{path=$r.path;hash=$r.hash;index=$e.exportIndex;kind=$e.kind;root=$components[0]})
        }
        if ($r.points.Count) {
            $components = @($records | Where-Object owner -In $r.points.exportIndex)
            if ($components.Count -ne $r.points.Count) { throw "$path unknown portal" }
            [ordered]@{moduleId=$r.moduleId; layer=$r.layer; hash=$r.hash; components=$components}
        }
    }
    $stairs | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'placements.json') -Encoding utf8
    $portals | ConvertTo-Json -Depth 8 -Compress | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'portal-owners.json') -Encoding utf8
} finally { $provider.Dispose() }
