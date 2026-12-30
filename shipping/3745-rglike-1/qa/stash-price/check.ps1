# Read mounted client metadata and compare the configured UI base with the server schedule.
[CmdletBinding()]
param([string]$GameplayToc, [string]$Evidence, [switch]$SaveLibrary)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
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
$provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('MetadataOnlyMappings'), $true)
$provider.Initialize()
if ($GameplayToc) { $provider.RegisterVfs((Resolve-Path -LiteralPath $GameplayToc).Path) }
$null = $provider.MountAsync().GetAwaiter().GetResult()
$asset='DungeonCrawler/Content/DungeonCrawler/UI/DCUIFunctionLibrary.uasset'
$pkg=$provider.LoadPackage($asset)
$bytes=$provider.Files[$asset].Read()
$uiHash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
$originalProof = Join-Path $PSScriptRoot 'original.json'
if ($GameplayToc) {
    $baseline = Get-Content -Raw -LiteralPath $originalProof | ConvertFrom-Json -AsHashtable
    $expectedHash = 'BB2D4532D158AB13832C61B4C48F3F18CD1DA76F8111BD3E97237571984F748B'
    if ($provider.Files[$asset].Vfs.Name -ne [IO.Path]::GetFileName($GameplayToc)) { throw 'Unexpected active UI library container' }
} else {
    $expectedHash = '34ED22643B54A44A44FA435ED78228BD9D8AEF94C85BC5AA71226573A1093A18'
}
if ($uiHash -ne $expectedHash) { throw 'Unexpected UI library bytes' }
if ($SaveLibrary) {
    if ($GameplayToc) { throw 'The library source must come from the stock client mirror' }
    [IO.File]::WriteAllBytes((Join-Path $PSScriptRoot 'DCUIFunctionLibrary.bin'), $bytes)
}

$priceBase = 'DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/Constant/Constant/Id_Constant_Stash_Price_'
$pricePaths = @($provider.Files.Keys | Where-Object { $_.StartsWith($priceBase) })
if ($pricePaths.Count -ne 1 -or $pricePaths[0] -ne ($priceBase+'1.uasset')) { throw 'Native stash-price assets changed, recheck their interpretation' }
$priceFile = $provider.Files[$pricePaths[0]]
$price = $provider.LoadPackage($priceFile)
$raw = $priceFile.Read()
$sha = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($raw)).ToLowerInvariant()
$entry = $price.ExportMap[0]
$start = [int]($price.Summary.TotalHeaderSize + $entry.CookedSerialOffset)
if ($price.ExportMap.Length -ne 1 -or $price.ResolveObjectIndex($entry.ClassIndex).Name.ToString() -ne 'DCConstantDataAsset' -or
    $entry.CookedSerialSize -ne 10 -or $sha -ne '1413fb8e5dee994c24735c2b3399dda3eab772e70fefe0d1b6d3fb23db173084' -or
    [BitConverter]::ToUInt16($raw, $start) -ne 0x301) { throw 'Unknown native constant schema or data' }
$base = [BitConverter]::ToInt32($raw, $start+2)
if ($base -ne 10000) { throw 'Expected 10000 from native price 1' }
$store = Join-Path $PSScriptRoot '../../runtime/lower-floor-3744/backend/src/store/stash-pages.cjs'
$schedule = & node -e 'const {pageIds,prices}=require(process.argv[1]); console.log(JSON.stringify({pageIds,prices}))' $store | ConvertFrom-Json
if ($LASTEXITCODE -or $schedule.pageIds.Count -ne 10 -or $schedule.prices.Count -ne 10) { throw 'Server page count changed' }
$expected = @(0, 5000, 10000, 15000, 20000, 20000, 20000, 20000, 20000, 20000)
$rows = foreach ($i in 0..9) {
    $id = $schedule.pageIds[$i]
    $amount = [Math]::Min(20000, [int](($base / 2) * ($id - 4)))
    if ($id -ne 4+$i -or $schedule.prices[$i] -ne $amount -or $amount -ne $expected[$i]) { throw "Price mismatch for page $($i+1)" }
    [ordered]@{page=1+$i; inventoryId=$id; expectedQuote=$amount; serverPrice=$schedule.prices[$i]}
}
$icons = [ordered]@{}
for ($i=0; $i -lt $pkg.ExportMap.Length; ++$i) {
    $fn = $pkg.NameMap[$pkg.ExportMap[$i].ObjectName.NameIndex].Name
    if ($fn -notmatch '^GetInventoryTabButton(On|Off)Icon$') { continue }
    $state = $Matches[1]
    $script = $pkg.ExportsLazy[$i].Value.ScriptBytecode
    $byOffset = @{}
    foreach ($op in $script) { $byOffset[[int]$op.StatementIndex] = $op }
    $cases = [ordered]@{}
    $n = 0
    while ($script[$n].Token.ToString() -ne 'EX_Return') {
        if ($script[$n].Token.ToString() -eq 'EX_Jump') {
            if ($n -ne 58 -or $script[$n].CodeOffset -ne 2234) { throw 'Unexpected default icon path' }
            $n = 102
            continue
        }
        if ($script[$n].Token.ToString() -ne 'EX_LetBool' -or $n -gt 108) { throw 'Unexpected branch layout' }
        $cmp = $script[$n].Assignment
        $jump = $script[$n+1]
        if ($cmp.StackNode.Name -ne 'NotEqual_ByteByte' -or $jump.Token.ToString() -ne 'EX_JumpIfNot') { throw "Unexpected enum branch in $fn" }
        $id = [int]$cmp.Parameters[1].Value
        $target = $byOffset[[int]$jump.CodeOffset]
        if ($target.Token.ToString() -ne 'EX_LetObj' -or $cases.Contains("$id")) { throw "Invalid icon branch for $id" }
        $cases["$id"] = $target.Assignment.Value.Name
        $n += 2
    }
    if ($script.Count -ne $n+2 -or $script[$n+1].Token.ToString() -ne 'EX_EndOfScript' -or
        $script[102].StatementIndex -ne 2234 -or $byOffset[1869].CodeOffset -ne $script[$n].StatementIndex) {
        throw 'Icon switch did not terminate at the expected return'
    }
    foreach ($op in $script) {
        if ($op.Token.ToString() -like 'EX_Jump*' -and !$byOffset.ContainsKey([int]$op.CodeOffset)) {
            throw "Invalid jump in $fn"
        }
    }
    if ($GameplayToc) {
        $prior = $baseline.iconLibrary.cases[$state]
        if ($cases.Count -ne 33 -or $prior.Count -ne 29) { throw "Unexpected branch count for $fn" }
        foreach ($id in $prior.Keys) {
            if (!$cases.Contains($id) -or $cases[$id] -cne $prior[$id]) { throw "Changed original branch $id in $fn" }
        }
        foreach ($id in 10..13) {
            if ($cases["$id"] -cne $prior['4']) { throw "Missing basic stash icon for $id" }
        }
    } elseif ($cases.Count -ne 29) { throw 'Unexpected stock icon branch count' }
    foreach ($id in 4..9) {
        if ($cases["$id"] -ne ('Lobby_Stash_Tab_Icon_Stash_{0:00}_{1}' -f ($id-4),$state)) { throw "Wrong icon for $id" }
    }
    $icons[$state] = $cases
}
if ($icons.Count -ne 2) { throw 'Missing inventory icon function' }
$result = [ordered]@{
    nativePrice=[ordered]@{package=$price.Name; source=$priceFile.Vfs.Name; sha256=$sha; fieldIndex=1; value=$base}
    pages=$rows
    iconLibrary=[ordered]@{source=$provider.Files[$asset].Vfs.Name; sha256=$uiHash; cases=$icons}
    scope='Native asset metadata, expected UI arithmetic and server price table only. No live client or player database.'
}
$provider.Dispose()
if ($Evidence) { $result | ConvertTo-Json -Depth 12 | Set-Content -Encoding utf8 -LiteralPath $Evidence }
$rows | ForEach-Object { [pscustomobject]$_ } | Format-Table
