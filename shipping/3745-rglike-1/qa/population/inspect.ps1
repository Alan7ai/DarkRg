# Inspect the offline map mirror using the same metadata-only reader as the layout catalog.
$ErrorActionPreference = "Stop"
$root = (Get-Item $PSScriptRoot).Parent.Parent.FullName
$ClientRoot = Join-Path $root '../../runtime/client/DungeonCrawler'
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
$maps = Get-Content -Raw (Join-Path $root 'framework/layout/inferno-markers.json') | ConvertFrom-Json -AsHashtable
try {
  $records = foreach($entry in $maps.GetEnumerator()) {
    $level = $entry.Value.D
    $assetPath = 'DungeonCrawler/Content/' + $level.path.Substring(6) + '.umap'
    $bytes = $provider.Files[$assetPath].Read()
    if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ne $level.sha256) { throw $assetPath }
    $package = $provider.LoadPackage($assetPath)
    $header = $Package.Summary.TotalHeaderSize
    $exports = [BitConverter]::ToUInt32($Bytes, 32)
    $actors = @(for ($index = 0; $index -lt $Package.ExportMap.Length; $index++) {
      $ex = $Package.ExportMap[$index]
      $name = $Package.NameMap[$ex.ObjectName.NameIndex].Name
      if ($ex.CookedSerialSize -gt 1024 -and $name -notmatch 'Spawner|SubGroup|SceneComponent|DefaultSceneRoot') { continue }
      [ordered]@{name=$name; index=$index; outer=[BitConverter]::ToUInt64($bytes,$exports+$index*72+24).ToString(); number=[BitConverter]::ToUInt32($Bytes, $exports + $index * 72 + 20)
        body=[Convert]::ToHexString($Bytes,[int]($header + $ex.CookedSerialOffset), [int]$ex.CookedSerialSize)}
    })
    [ordered]@{module=$entry.Key; actors=$actors}
  }
  $records | ConvertTo-Json -Depth 6 -Compress
} finally { $provider.Dispose() }



