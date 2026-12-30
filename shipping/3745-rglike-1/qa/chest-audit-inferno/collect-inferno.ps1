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
    $layers = node -e 'const {getCatalog}=require(process.argv[1]);for(const f of ["inferno"]) for(const m of getCatalog(f).modules) for(const [layer,path] of Object.entries(m.layers))console.log(JSON.stringify({floor:f,module:m.moduleId,layer,path,hash:m.layerSha256[layer]}))' (Join-Path $PSScriptRoot '../../framework/layout/catalog.cjs') | ForEach-Object { ConvertFrom-Json $_ }
    if ($LASTEXITCODE -ne 0 -or !$layers) { throw 'No layout catalog' }
    $records = foreach ($r in $layers) {
        $path = 'DungeonCrawler/Content/' + $r.path.Substring(6) + '.umap'
        $package = $provider.LoadPackage($path)
        $imports = $package.ImportedPackages.Value
        $ids = @($imports | ForEach-Object Name | Where-Object { $_ -match '[^/]*(Chest|Coffer)[^/]*$' })
        
        $bytes = $provider.Files[$path].Read()
        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ne $r.hash) { throw $path }
        $header = $package.Summary.TotalHeaderSize
        $exports = [BitConverter]::ToUInt32($bytes,32)
        $refs = @{}
        for ($i=0;$i -lt $package.ImportMap.Length;$i++) {
            $offset = [BitConverter]::ToUInt32($bytes, 28) + $i * 8
            $typed = [BitConverter]::ToUInt32($bytes, $offset+4)
            $idx = $typed -band 0x3fffffff
            if (($typed -shr 30) -eq 2 -and $idx -lt $imports.Count) { 
                $kind=($imports[$idx].Name -split '/')[-1]
                if ($kind -match '^Id_Spawner_|Chest|Coffer') { $refs[(-1-$i)] = $kind }
            }
        }
        $actors = @(for ($i=0;$i -lt $package.ExportMap.Length;$i++) {
            $ex = $package.ExportMap[$i]
            $n = $package.NameMap[$ex.ObjectName.NameIndex].Name
            $start = [int]($header+$ex.CookedSerialOffset)
            $len = [int]$ex.CookedSerialSize
            if ($n -notmatch 'Group|Linker|DefaultSceneRoot|SceneComponent|Spawner|Chest|Coffer' -and $len -gt 1024) { continue }
            $hex = [Convert]::ToHexString($bytes,$start,$len)
            $hits = @(if ($n -match 'Spawner|Chest|Coffer' -or $hex.Contains('49645F537061776E6572')) {
                for ($k=0;$k -le $len-4;$k++) {
                    if($bytes[$start+$k+3] -ne 255){continue}
                    $ref=[BitConverter]::ToInt32($bytes,$start+$k)
                    if ($refs.ContainsKey($ref)) { [ordered]@{at=$k;kind=$refs[$ref]} }
                }
            })
            if (!$hits -and $n -notmatch 'Group|Linker|DefaultSceneRoot|SceneComponent|Spawner|Chest|Coffer') { continue }
            [ordered]@{index=$i;name=$n;number=[BitConverter]::ToUInt32($bytes,$exports+$i*72+20);
              outer=[BitConverter]::ToUInt64($bytes,$exports+$i*72+24).ToString();hits=$hits;body=$hex}
        })
        [ordered]@{info=$r;imports=$ids;actors=$actors}
    }
    $records | ConvertTo-Json -Depth 8 -Compress | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'layers.json') -Encoding utf8
} finally { $provider.Dispose() }
