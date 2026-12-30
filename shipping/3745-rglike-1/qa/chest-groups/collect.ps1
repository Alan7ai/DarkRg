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

try {
    $layers = node -e 'const {getCatalog}=require(process.argv[1]);for(const f of ["ruins","crypt","inferno"]) for(const m of getCatalog(f).modules) for(const [layer,path] of Object.entries(m.layers))console.log(JSON.stringify({floor:f,module:m.moduleId,layer,path,hash:m.layerSha256[layer]}))' (Join-Path $PSScriptRoot '../../framework/layout/catalog.cjs') | ForEach-Object { ConvertFrom-Json $_ }
    if ($LASTEXITCODE -ne 0 -or !$layers) { throw 'No layout catalog' }
    $records = foreach ($r in $layers) {
        $path = 'DungeonCrawler/Content/' + $r.path.Substring(6) + '.umap'
        $package = $provider.LoadPackage($path)
        $imports = $package.ImportedPackages.Value
        $ids = @($imports | ForEach-Object Name | Where-Object { $_ -match '/Id_Spawner_[^/]*(Chest|Coffer)[^/]*$' })
        if (!$ids) {continue}
        $bytes = $provider.Files[$path].Read()
        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ne $r.hash) { throw $path }
        $header = $package.Summary.TotalHeaderSize
        $exports = [BitConverter]::ToUInt32($bytes,32)
        $actors = @(for ($i=0;$i -lt $package.ExportMap.Length;$i++) {
            $ex = $package.ExportMap[$i]
            $n = $package.NameMap[$ex.ObjectName.NameIndex].Name
            # Resolve the class from ExportMap.ClassIndex. The Keep group still
            # has a GameObjectLinker instance name after its editor conversion.
            $class = $null
            $typed = [BitConverter]::ToUInt32($bytes, $exports+$i*72+36)
            $index = $typed -band 0x3fffffff
            if (($typed -shr 30) -eq 2 -and $index -lt $imports.Count) { $class = ($imports[$index].Name -split '/')[-1] }
            if ($ex.CookedSerialSize -gt 1024 -and $class -notmatch '^BP_(GameSpawner|GameSpawnerGroup|SubGroup|GameObjectLinker)$' -and
                $n -notmatch 'SceneComponent|DefaultSceneRoot|StaticMeshComponent0|RootScene|PedestalMesh|SceneComp|LightComponent0') { continue }
            $start = [int]($header+$ex.CookedSerialOffset)
            $kind = $null
            # Some actors have names left over from their original editor object,
            # so use the serialized property fragment, not the FName prefix.
            $prefix = [Convert]::ToHexString($bytes,$start,[Math]::Min(12,[int]$ex.CookedSerialSize))
            $field = if ($prefix.StartsWith('01060602030243021503')) {42}
                     elseif ($prefix -eq '010602020302030243021503') {52}
                     elseif ($prefix.StartsWith('01060A0243021503')) {20}
                     elseif ($prefix -in '010681020402030243021503','01060602030284023E021503') {45}
                     elseif ($prefix -eq '01060602030203023F021503') {44}
                     elseif ($prefix -eq '010681040302030243021503') {53}
                     elseif ($prefix -eq '010606020302840210022D02') {47}
                     elseif ($prefix.StartsWith('01060602020443021503')) {42}
                     else {0}
            if ($field -and $ex.CookedSerialSize -ge $field+4) {
                $ref = [BitConverter]::ToInt32($bytes, $start+$field)
                if ($ref -lt 0 -and -$ref -le $package.ImportMap.Length) {
                    $offset = [BitConverter]::ToUInt32($bytes, 28) + (-$ref - 1) * 8
                    $typed = [BitConverter]::ToUInt32($bytes, $offset+4)
                    $index = $typed -band 0x3fffffff
                    if (($typed -shr 30) -eq 2 -and $index -lt $imports.Count) { $kind = ($imports[$index].Name -split '/')[-1] }
                }
            }
            [ordered]@{class=$class;field=$field;index=$i;name=$n;number=[BitConverter]::ToUInt32($bytes,$exports+$i*72+20);
              outer=[BitConverter]::ToUInt64($bytes,$exports+$i*72+24).ToString();kind=$kind;
              body=[Convert]::ToHexString($bytes,$start,[int]$ex.CookedSerialSize)}
        })
        [ordered]@{info=$r;imports=$ids;actors=$actors}
    }
    $records | ConvertTo-Json -Depth 8 -Compress
} finally { $provider.Dispose() }


