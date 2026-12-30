# Read generation rows and placed references from the offline client mirror.
[CmdletBinding()]
param(
    [string]$OutputPath = (Join-Path $PSScriptRoot 'spawner-grades.json'),
    [string]$ActorClassesOutputPath,
    [string]$EvidenceOutputPath
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$project = (Resolve-Path -LiteralPath (Join-Path $root '../..')).Path
$bin = Join-Path $project 'tools/DndAssetProbe/bin/Release/net10.0'
Get-ChildItem -LiteralPath $bin -Filter '*.dll' | ForEach-Object {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($_.FullName) } catch {}
}
$probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'DndAssetProbe.dll'))
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new((Join-Path $project 'runtime/client/DungeonCrawler'),
    [IO.SearchOption]::AllDirectories, $version, [StringComparer]::OrdinalIgnoreCase)
$provider.ReadScriptData = $true
$provider.ReadShaderMaps = $false
$provider.SkipReferencedTextures = $true
$provider.UseLazyPackageSerialization = $true
$provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('FloorPortalSpawnerMappings2823'), $true)
$provider.Initialize()
$null = $provider.MountAsync().GetAwaiter().GetResult()

# The cooked UE 5.8 unversioned headers in these 348 levels have different
# fragment layouts and zero masks. Key by the serialized fragment prefix.
# qa/grade-coverage independently verifies all referenced imports and offsets.
$referenceOffsets = @{
    '01060602030243021503'=42; '01060602030201024102'=44; '01060602030243020102'=44
    '01060602030203023F02'=44; '01060602030211023102'=44; '01060602030284023E02'=45
    '01068102040203024302'=45; '01060602030283043E02'=45; '01060602020443021503'=46
    '01060602030284021002'=47; '01068102040203020102'=47; '01060202030203024302'=52
    '01068104030203024302'=53
}
$evidence = [ordered]@{placements=[ordered]@{}; emptyRows=[ordered]@{}}

function Get-PlacedResources([string]$path) {
    $bytes = $provider.Files[$path].Read()
    $package = $provider.LoadPackage($path)
    $header = $package.Summary.TotalHeaderSize
    $imports = $package.ImportedPackages.Value
    $exports = [BitConverter]::ToUInt32($bytes, 32)
    $importTable = [BitConverter]::ToUInt32($bytes, 28)
    $resourcesByIndex = @{}
    for ($i = 0; $i -lt $package.ImportMap.Length; $i++) {
        $packed = [BitConverter]::ToUInt32($bytes, $importTable + 8*$i + 4)
        $index = $packed -band 0x3fffffff
        if (($packed -shr 30) -ne 2 -or $index -ge $imports.Count) { continue }
        $resource = $imports[$index].Name
        if ($resource -match '/V2/Spawner/Spawner/[^/]+$') { $resourcesByIndex[-1-$i] = $resource }
    }
    $noResource = 0
    $references = foreach ($i in 0..($package.ExportMap.Length - 1)) {
        # Match the imported class, not the instance label. An artist may
        # name a BP_GameSpawner_C instance BP_GameSpawner5 or BP_MimicSmall.
        $row = $exports + 72*$i
        $packed = [BitConverter]::ToUInt32($bytes, $row + 36)
        $index = $packed -band 0x3fffffff
        if (($packed -shr 30) -ne 2 -or $index -ge $imports.Count -or
            $imports[$index].Name -notmatch '/BP_GameSpawner$') { continue }
        $outer = [BitConverter]::ToUInt64($bytes, $row + 24)
        if ($outer -ge $package.ExportMap.Length -or
            $package.NameMap[$package.ExportMap[$outer].ObjectName.NameIndex].Name -ne 'PersistentLevel') { continue }
        $ex = $package.ExportMap[$i]
        $start = [int]($header + $ex.CookedSerialOffset)
        $head = [Convert]::ToHexString($bytes, $start, 10)
        if ($head.StartsWith('01064E021503') -or $head.StartsWith('0106060247021503')) {
            $noResource++
            continue
        }
        $offset = if ($head.StartsWith('01060A0243021503')) { 20 } else { $referenceOffsets[$head] }
        if ($null -eq $offset -or $offset + 4 -gt $ex.CookedSerialSize) {
            throw "Unknown BP_GameSpawner layout at export $i ($head)"
        }
        $ref = [BitConverter]::ToInt32($bytes, $start + $offset)
        if (!$resourcesByIndex.ContainsKey($ref)) { throw "Invalid spawner reference at export $i ($head)" }
        $resourcesByIndex[$ref]
    }
    $unique = @($references | Sort-Object -Unique)
    foreach ($resource in $resourcesByIndex.Values) {
        if ($resource -notin $unique) { throw "Unaccounted spawner import $resource" }
    }
    if ($EvidenceOutputPath) {
        $evidence.placements[$path] = [ordered]@{assigned=@($references).Count; unassigned=$noResource}
    }
    return $unique
}

function Get-ResourceRows([string]$path) {
    $package = $provider.LoadPackage($path)
    $json = [Newtonsoft.Json.JsonConvert]::SerializeObject($package.ExportsLazy[0].Value)
    $resource = ConvertFrom-Json -AsHashtable -InputObject $json
    if ($resource.Type -ne 'DCSpawnerDataAsset' -or -not $resource.Properties.Contains('SpawnerItemArray')) {
        throw 'Missing DCSpawnerDataAsset rows'
    }
    $ordinal = -1
    $rows = foreach ($row in $resource.Properties.SpawnerItemArray) {
        $ordinal++
        $ids = [ordered]@{}
        foreach ($name in 'MonsterId[3]', 'LootDropGroupId[2]', 'PropsId[4]') {
            if ($row[$name].AssetPathName) {
                $ids[($name -split '\[')[0]] = ($row[$name].AssetPathName -split '\.')[-1]
            }
        }
        if ($ids.Count -gt 0) {
            [ordered]@{grades=@($row.'DungeonGrades[1]' | Where-Object { $null -ne $_ }); resources=$ids}
        } elseif ($EvidenceOutputPath) {
            # Keep the decoded source unchanged for review, including the
            # native rate and any restrictions. No synthetic grade or rate.
            $evidence.emptyRows["$path#$ordinal"] = $row
        }
    }
    return @($rows)
}

try {
    if ($ActorClassesOutputPath) {
        $source = Get-Content -LiteralPath $OutputPath -Raw | ConvertFrom-Json -AsHashtable -Depth 100
        if ($source.errors.Count) { throw 'Resolve generation resource errors before extracting actor classes' }
        $files = @{}
        foreach ($asset in $provider.Files.Keys) {
            if ($asset -match '/Data/Generated/V2/Monster/Monster/([^/]+)\.uasset$') {
                $files[$Matches[1]] = $asset
            }
        }
        $ids = @($source.resources.Values | ForEach-Object rows |
            ForEach-Object { $_.resources.MonsterId } | Where-Object { $_ } | Sort-Object -Unique)
        $classes = [ordered]@{}
        foreach ($id in $ids) {
            if (!$files.ContainsKey($id)) { throw "Unresolved generated monster data $id" }
            $actor = $provider.LoadPackage($files[$id])
            $names = @($actor.ImportedPackages.Value | ForEach-Object Name | Where-Object {
                $_ -match '^/Game/DungeonCrawler/(Characters|Props)/.+/BP_[^/]+$'
            } | Sort-Object -Unique)
            if ($names.Count -ne 1) {
                $imports = ($actor.ImportedPackages.Value | ForEach-Object Name) -join ', '
                throw "Expected one actor class for $id, found $($names.Count). Imports: $imports"
            }
            $leaf = ($names[0] -split '/')[-1]
            $classes[$id] = "$($names[0]).${leaf}_C"
        }
        if (!$classes.Count) { throw 'No resolved actor class dependencies' }
        $classes | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $ActorClassesOutputPath -Encoding utf8
        Write-Output "Resolved $($classes.Count) generated actors"
        return
    }
    Push-Location -LiteralPath $root
    try {
        $catalogs = & node -e 'const {getCatalog}=require("./framework/layout/catalog.cjs"); console.log(JSON.stringify(Object.fromEntries(["ruins","crypt","inferno"].map(k=>[k,getCatalog(k).modules]))))' |
            ConvertFrom-Json -AsHashtable -Depth 100
        if ($LASTEXITCODE -ne 0) { throw 'Could not load the framework room catalogs' }
    } finally { Pop-Location }
    $resources = [ordered]@{}
    $placements = [ordered]@{}
    $errors = [ordered]@{}
    foreach ($floor in 'ruins', 'crypt', 'inferno') {
        $placements[$floor] = [ordered]@{}
        foreach ($module in $catalogs[$floor]) {
            $placement = [ordered]@{boss=$module.boss; layers=[ordered]@{}}
            foreach ($layer in $module.layers.Keys) {
                $path = $module.layers[$layer]
                $file = 'DungeonCrawler/Content/' + $path.Substring(6) + '.umap'
                try {
                    $refs = @(Get-PlacedResources $file)
                    if ($refs.Count) { $placement.layers[$layer] = @($refs | ForEach-Object { ($_ -split '/')[-1] }) }
                    foreach ($ref in $refs) {
                        $id = ($ref -split '/')[-1]
                        if ($resources.Contains($id) -or $errors.Contains($id)) { continue }
                        try {
                            $resourceFile = 'DungeonCrawler/Content/' + $ref.Substring(6) + '.uasset'
                            $resources[$id] = [ordered]@{asset=$ref; rows=@(Get-ResourceRows $resourceFile)}
                        } catch { $errors[$id] = $_.Exception.Message }
                    }
                } catch { $errors[$path] = $_.Exception.Message }
            }
            $placements[$floor][$module.moduleId] = $placement
        }
    }
    [ordered]@{placements=$placements; resources=$resources; errors=$errors} |
        ConvertTo-Json -Depth 20 -Compress | Set-Content -LiteralPath $OutputPath -Encoding utf8
    if ($EvidenceOutputPath) {
        $evidence | ConvertTo-Json -Depth 20 -Compress | Set-Content -LiteralPath $EvidenceOutputPath -Encoding utf8
    }
    Write-Output "Decoded $($resources.Count) spawner resources. Errors $($errors.Count)."
} finally { $provider.Dispose() }
