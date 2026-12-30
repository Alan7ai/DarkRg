# Independent check of class ownership, package imports, reference positions and
# native rows. Only the in-memory Node fixture consumes this stdout stream.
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
$provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('FloorPortalSpawnerMappings2823'), $true)
$provider.Initialize()
$null = $provider.MountAsync().GetAwaiter().GetResult()
Push-Location $root
try {
    $catalogs = & node -e 'const {getCatalog}=require("./framework/layout/catalog.cjs"); console.log(JSON.stringify(Object.fromEntries(["ruins","crypt","inferno"].map(k=>[k,getCatalog(k).modules]))))' | ConvertFrom-Json -AsHashtable -Depth 100
    if ($LASTEXITCODE -ne 0) { throw "Cannot load room catalogs" }
} finally { Pop-Location }

function Resolve-ImportedPackage([int]$position) {
    $packed = [BitConverter]::ToUInt32($bytes,$position + 4)
    $packageIndex = $packed -band 0x3fffffff
    if (($packed -shr 30) -eq 2 -and $packageIndex -lt $imports.Count) { return $imports[$packageIndex].Name }
}
try {
    $resources = [ordered]@{}
    $records = foreach ($floor in $catalogs.Keys) {
      foreach ($entry in $catalogs[$floor]) {
        foreach ($layer in $entry.layers.Keys) {
            $level = @{path=$entry.layers[$layer];sha256=$entry.layerSha256[$layer]}
            $assetPath = 'DungeonCrawler/Content/' + $level.path.Substring(6) + '.umap'
            $bytes = $provider.Files[$assetPath].Read()
            if ($level.sha256 -and [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ne $level.sha256) { throw $assetPath }
            $package = $provider.LoadPackage($assetPath)
            $imports = $package.ImportedPackages.Value
            $header = $package.Summary.TotalHeaderSize
            $importStart = [BitConverter]::ToUInt32($bytes, 28)
            $exports = [BitConverter]::ToUInt32($bytes, 32)
            $refs = @{}
            for ($i=0;$i -lt $package.ImportMap.Length;$i++) {
                $path = Resolve-ImportedPackage ($importStart + 8*$i)
                if ($path -match '/V2/Spawner/Spawner/[^/]+$') { $refs[-1-$i] = $path }
            }
            $actors = @(for ($i=0;$i -lt $package.ExportMap.Length;$i++) {
                $ex = $package.ExportMap[$i]
                $name = $package.NameMap[$ex.ObjectName.NameIndex].Name
                $ci = [BitConverter]::ToUInt32($bytes,$exports + 72*$i + 36)
                if (($ci -shr 30) -ne 2 -or ($ci -band 0x3fffffff) -ge $imports.Count) { continue }
                $class = $imports[$ci -band 0x3fffffff].Name
                if ($class -notmatch '/BP_GameSpawner$') { continue }
                $start = [int]($header + $ex.CookedSerialOffset)
                $len = [int]$ex.CookedSerialSize
                $head = [Convert]::ToHexString($bytes,$start,[Math]::Min(12,$len))
                # No header table shared with the production decoder. Require
                # an unambiguous hit against this exact package's imports.
                $found = @(for ($j=0; $j -le [Math]::Min(96,$len-4);$j++) {
                    $ref = [BitConverter]::ToInt32($bytes,$start+$j)
                    if ($refs.ContainsKey($ref)) {
                        $path = $refs[$ref]
                        $id = ($path -split '/')[-1]
                        $resources[$id] = $path
                        [ordered]@{id=$id; offset=$j}
                    }
                })
                $outer = [BitConverter]::ToUInt64($bytes,$exports + 72*$i + 24)
                $owner = $package.NameMap[$package.ExportMap[$outer].ObjectName.NameIndex].Name
                [ordered]@{name=$name; index=$i; owner=$owner; head=$head; refs=$found}
            })
            [ordered]@{floor=$floor; module=$entry.moduleId; layer=$layer; path=$assetPath; actors=$actors; refs=@($refs.Values | Sort-Object -Unique)}
        }
      }
    }
    $rows=[ordered]@{}
    foreach ($kv in $resources.GetEnumerator()) {
        $path = 'DungeonCrawler/Content/' + $kv.Value.Substring(6) + '.uasset'
        $spawner = $provider.LoadPackage($path)
        $json = [Newtonsoft.Json.JsonConvert]::SerializeObject($spawner.ExportsLazy[0].Value)
        $data = ConvertFrom-Json -AsHashtable -InputObject $json
        if ($data.Type -ne 'DCSpawnerDataAsset' -or -not $data.Properties.Contains('SpawnerItemArray')) { throw $path }
        $rows[$kv.Key] = @($data.Properties.SpawnerItemArray)
    }
    [ordered]@{rooms=@($records); resources=$rows} | ConvertTo-Json -Depth 20 -Compress
} finally { $provider.Dispose() }


