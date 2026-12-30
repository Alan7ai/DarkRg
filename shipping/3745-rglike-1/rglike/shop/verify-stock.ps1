# Read back the locally authored Roguelike StockBuy packages with CUE4Parse.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$VerifyContainer)

$ErrorActionPreference = 'Stop'
if (-not [IO.Path]::IsPathFullyQualified($VerifyContainer) -or
    [IO.Path]::GetExtension($VerifyContainer) -ine '.utoc') {
    throw 'VerifyContainer must be the full path to a .utoc file.'
}
$containerFile = Get-Item -LiteralPath $VerifyContainer
if ($containerFile -isnot [IO.FileInfo]) { throw 'VerifyContainer must name a file.' }

$assetRoot = '/Game/DNDLocal/Roguelike/Stock/'
$fileRoot = 'DungeonCrawler/Content/DNDLocal/Roguelike/Stock/'
$itemRoot = '/Game/DungeonCrawler/Data/Generated/V2/Item/Item/'
$stockClass = 'DCInGameMerchantStockBuyDataAsset'

function Get-LocalName($Names, [uint32]$Index, [uint32]$Number) {
    if ($Index -ge $Names.Length) { throw "FName index $Index is outside the package NameMap." }
    $base = $Names[$Index].Name
    if ($Number -eq 0) { return $base }
    return "${base}_$([long]$Number - 1)"
}

function Read-LocalName($Names, [byte[]]$Bytes, [int]$At) {
    Get-LocalName $Names ([BitConverter]::ToUInt32($Bytes, $At)) ([BitConverter]::ToUInt32($Bytes, $At + 4))
}

function Assert-SoftItem($Names, [byte[]]$Bytes, [int]$At, [string]$ItemId) {
    $packageName = Read-LocalName $Names $Bytes $At
    $objectName = Read-LocalName $Names $Bytes ($At + 8)
    if ($packageName -cne "$itemRoot$ItemId" -or $objectName -cne $ItemId -or
        [BitConverter]::ToInt32($Bytes, $At + 16) -ne 0) {
        throw "Expected soft path $itemRoot$ItemId.$ItemId, found $packageName.$objectName or a nonempty subobject."
    }
}

function Assert-StockPackage($Package, [byte[]]$Bytes, $Row) {
    if ($Package -isnot [CUE4Parse.UE4.Assets.IoPackage] -or $Package.ExportMap.Length -ne 1) {
        throw 'Expected a Zen package with exactly one export.'
    }
    $names = $Package.NameMap
    # The package summary's mapped name starts at byte 8 in UE5.8 Zen packages.
    if ((Read-LocalName $names $Bytes 8) -cne $Row.asset) { throw 'Unexpected package name.' }

    $export = $Package.ExportMap[0]
    $leaf = [IO.Path]::GetFileName($Row.asset)
    if ($export.ObjectName.IsGlobal -or -not $export.OuterIndex.IsNull -or
        (Get-LocalName $names $export.ObjectName.NameIndex $export.ObjectName.ExtraIndex) -cne $leaf) {
        throw 'Unexpected top-level export name.'
    }
    $type = $Package.ResolveObjectIndex($export.ClassIndex)
    if (-not $type -or $type.Name.ToString() -cne $stockClass -or
        -not $type.Outer -or $type.Outer.Name.ToString() -cne '/Script/DungeonCrawler') {
        throw "Expected the DungeonCrawler $stockClass export class."
    }

    $headerSize = [long]$Package.Summary.TotalHeaderSize
    if ($headerSize -lt 8 -or $export.CookedSerialOffset -ne 0 -or
        $export.CookedSerialSize -ne 76 -or $headerSize -gt ($Bytes.Length - 76)) {
        throw 'Unexpected stock export bounds.'
    }
    $start = [int]$headerSize
    # One populated root array, one fully populated native row, and no object GUID.
    if ([BitConverter]::ToUInt16($Bytes, $start) -ne 0x0300 -or
        [BitConverter]::ToUInt32($Bytes, $start + 2) -ne 1 -or
        [BitConverter]::ToUInt16($Bytes, $start + 6) -ne 0x0f00 -or
        [BitConverter]::ToUInt32($Bytes, $start + 72) -ne 0) {
        throw 'Unexpected stock row layout or number of offers.'
    }
    if ([BitConverter]::ToInt64($Bytes, $start + 8) -ne $Row.uniqueId) {
        throw "Unexpected UniqueId, expected $($Row.uniqueId)."
    }
    Assert-SoftItem $names $Bytes ($start + 16) $Row.itemId
    Assert-SoftItem $names $Bytes ($start + 48) $Row.requiredItemId
    foreach ($field in @(@('itemCount', 36), @('itemRate', 40), @('stock', 44), @('requiredAmount', 68))) {
        $fieldName, $offset = $field
        $actual = [BitConverter]::ToInt32($Bytes, $start + $offset)
        if ($actual -ne $Row[$fieldName]) { throw "Unexpected $fieldName ($actual), expected $($Row[$fieldName])." }
    }
}

$rowJson = & node (Join-Path $PSScriptRoot 'offer_rows.cjs')
if ($LASTEXITCODE -ne 0) { throw "Stock offer compiler exited with status $LASTEXITCODE." }
$rows = @($rowJson | ConvertFrom-Json -AsHashtable)
$buyCount = @($rows | Where-Object side -eq 'buy').Count
$sellCount = @($rows | Where-Object side -eq 'sell').Count
if (-not $buyCount -or -not $sellCount -or ($buyCount + $sellCount) -ne $rows.Count) {
    throw 'The stock offer compiler must emit both purchase and sale rows.'
}
$expected = [Collections.Generic.Dictionary[string, object]]::new([StringComparer]::Ordinal)
$ids = [Collections.Generic.HashSet[long]]::new()
foreach ($row in $rows) {
    if (-not $row.asset.StartsWith($assetRoot, [StringComparison]::Ordinal) -or
        -not $ids.Add($row.uniqueId)) { throw "Invalid or duplicate planned offer $($row.asset)." }
    $path = $fileRoot + $row.asset.Substring($assetRoot.Length) + '.uasset'
    $expected.Add($path, $row)
}

$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$stones = @($rows | Where-Object { $_.side -eq 'buy' -and $_.itemId -clike 'Id_Item_Affix*Stone' })
if ($stones.Count -ne 5) { throw 'Expected five stone offers.' }
$overlay = Get-Item -LiteralPath (Join-Path $project 'distribution/DND-Local-20261111/Client/DungeonCrawler/Content/Paks/pakchunk3712-Windows_0_P.utoc')
$bin = Join-Path $project 'tools/DndAssetProbe/bin/Release/net10.0'
foreach ($dll in Get-ChildItem -LiteralPath $bin -Filter '*.dll') {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($dll.FullName) } catch {}
}
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new((Join-Path $project 'runtime/client/DungeonCrawler'),
    [IO.SearchOption]::AllDirectories, $version, [StringComparer]::OrdinalIgnoreCase)

try {
    $provider.ReadScriptData = $true
    $provider.ReadShaderMaps = $false
    $provider.SkipReferencedTextures = $true
    $provider.UseLazyPackageSerialization = $true
    $probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'DndAssetProbe.dll'))
    $provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('MetadataOnlyMappings'), $true)
    $provider.Initialize()
    $provider.RegisterVfs($overlay.FullName)
    $provider.RegisterVfs($containerFile.FullName)
    $null = $provider.MountAsync().GetAwaiter().GetResult()

    foreach ($stone in $stones) {
        $itemPath = 'DungeonCrawler/Content/' + $itemRoot.Substring(6) + $stone.itemId + '.uasset'
        $entry = $provider.Files[$itemPath]
        if (-not $entry -or $entry.Vfs.Path -ne $overlay.FullName) { throw "Missing 3712 asset $itemPath." }
        $package = $provider.LoadPackage($entry)
        $export = $package.ExportMap[0]
        if ($package.ExportMap.Length -ne 1 -or
            (Get-LocalName $package.NameMap $export.ObjectName.NameIndex $export.ObjectName.ExtraIndex) -cne $stone.itemId -or
            $package.ResolveObjectIndex($export.ClassIndex).Name.ToString() -cne 'DCItemDataAsset') {
            throw "Unexpected stone export in $itemPath."
        }
    }

    $containers = @($provider.MountedVfs | Where-Object { $_.Path -eq $containerFile.FullName })
    if ($containers.Count -ne 1) { throw "Expected to mount exactly one container at $($containerFile.FullName)." }
    $container = $containers[0]
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($entry in $container.Files.Values) {
        $path = $entry.Path.Replace('\', '/') -replace '^\.\./\.\./\.\./', ''
        if (-not $path.StartsWith($fileRoot, [StringComparison]::OrdinalIgnoreCase)) { continue }
        if (-not $expected.ContainsKey($path) -or -not $seen.Add($path)) {
            throw "Unexpected or duplicate stock file $path."
        }
    }
    if ($seen.Count -ne $expected.Count) {
        $missing = $expected.Keys | Where-Object { -not $seen.Contains($_) } | Select-Object -First 1
        throw "Expected $($expected.Count) stock files, found $($seen.Count). First missing file is $missing."
    }

    foreach ($path in $expected.Keys) {
        try {
            $entry = $provider.Files[$path]
            if (-not $entry -or -not [object]::ReferenceEquals($entry.Vfs, $container)) {
                throw 'The mounted provider did not resolve this file to the requested container.'
            }
            Assert-StockPackage ($provider.LoadPackage($entry)) ($entry.Read()) $expected[$path]
        } catch {
            throw "Stock verification failed for $path. $($_.Exception.Message)"
        }
    }

    [ordered]@{container=$containerFile.Name; packages=$seen.Count; class=$stockClass;
        buy=$buyCount; sell=$sellCount; stoneAssets=$stones.Count} |
        ConvertTo-Json -Compress
} finally { $provider.Dispose() }
