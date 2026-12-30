$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$bin = Join-Path $root 'tools/DndAssetProbe/bin/Release/net10.0'
Get-ChildItem -LiteralPath $bin -Filter '*.dll' | ForEach-Object {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($_.FullName) } catch {}
}
$probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'DndAssetProbe.dll'))
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new(
    (Join-Path $root 'runtime/client/DungeonCrawler'), [IO.SearchOption]::AllDirectories, $version,
    [StringComparer]::OrdinalIgnoreCase)
$provider.ReadScriptData = $true
$provider.ReadShaderMaps = $false
$provider.SkipReferencedTextures = $true
$provider.UseLazyPackageSerialization = $true
$provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('MetadataOnlyMappings'), $true)
$provider.Initialize()
$null = $provider.MountAsync().GetAwaiter().GetResult()

$catalog = node -e "console.log(JSON.stringify(require(process.argv[1]).getCatalog('ruins').modules))" (Join-Path $PSScriptRoot '../../framework/layout/catalog.cjs') | ConvertFrom-Json -AsHashtable
try {
$catalog | ForEach-Object {
    $room = $_
    $keys = if ($room.moduleId -match 'WollfColony|Square_01|WaterHole|BanditCamp') { 'A','D','S' } else { 'A' }
    foreach ($layer in $keys) {
        $path = 'DungeonCrawler/Content/' + $room.layers[$layer].Substring(6) + '.umap'
        $bytes = $provider.Files[$path].Read()
        $hash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
        if ($hash -ne $room.layerSha256[$layer]) { throw "Mismatched $path $hash" }
        $package = $provider.LoadPackage($path)
        $header = $package.Summary.TotalHeaderSize
        $imports = $package.ImportedPackages.Value
        $importMap = @(for ($i=0; $i -lt $package.ImportMap.Length; $i++) {
            $idx = [BitConverter]::ToUInt32($bytes, [BitConverter]::ToUInt32($bytes,28)+$i*8+4)
            if (($idx -shr 30) -eq 2) { $imports[$idx -band 0x3fffffff].Name } else { '-' }
        })
        $data = @(for ($i=0; $i -lt $package.ExportMap.Length; $i++) {
            $ex = $package.ExportMap[$i]
            $start = [int]($header + $ex.CookedSerialOffset)
            $length = [int]$ex.CookedSerialSize
            $offset = [BitConverter]::ToUInt32($bytes,32) + $i*72
            $name = $package.NameMap[$ex.ObjectName.NameIndex].Name
            if ($name -notin 'BlockingVolume','BodySetup','BrushComponent0','StaticMeshComponent0','DCPlayerStart','CollisionCapsule') { continue }
            $number = [BitConverter]::ToUInt32($bytes,$offset+20)
            $owner = [BitConverter]::ToUInt64($bytes,$offset+24)
            [ordered]@{id=$i;name=$name;number=$number;owner=$owner.ToString();length=$length;first=[Convert]::ToHexString($bytes,$start,[Math]::Min($length,512))}
        })
        $key = $room.moduleId.Substring('Id_DungeonModule_'.Length)+'_'+$layer
        [ordered]@{key=$key;hash=$hash;imports=$importMap;actors=$data;moduleId=$room.moduleId} | ConvertTo-Json -Compress -Depth 8

    }
} | node (Join-Path $PSScriptRoot 'replay.cjs') --capture
if ($LASTEXITCODE -ne 0) { throw 'Geometry replay failed' }
} finally { $provider.Dispose() }


