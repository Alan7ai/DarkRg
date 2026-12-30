param([Parameter(Mandatory)][string]$OutputFile)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$bin = Join-Path $project 'tools/jeweler-ui-3703-probe/bin/Debug/net10.0'
foreach ($dll in Get-ChildItem -LiteralPath $bin -Filter '*.dll') {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($dll.FullName) } catch {}
}
$probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'JewelerProbe.dll'))
$mappings = [Activator]::CreateInstance($probe.GetType('JewelerMappings'), $true)
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new((Join-Path $project 'runtime/client/DungeonCrawler'),
    [IO.SearchOption]::AllDirectories, $version, [StringComparer]::OrdinalIgnoreCase)

function New-PropertyType([string]$Type, [string]$Structure, $Inner) {
    [CUE4Parse.MappingsProvider.PropertyType]::new($Type, $Structure, $Inner, $null, $null, $null, $null)
}

function Add-Mapping([string]$Name, [string]$Parent, $Fields) {
    $properties = [Collections.Generic.Dictionary[int, CUE4Parse.MappingsProvider.PropertyInfo]]::new()
    $index = 0
    foreach ($field in $Fields.GetEnumerator()) {
        $properties.Add($index, [CUE4Parse.MappingsProvider.PropertyInfo]::new($index, $field.Key, $field.Value, $null))
        $index++
    }
    $mappings.MappingsForGame.Types[$Name] =
        [CUE4Parse.MappingsProvider.Struct]::new($mappings.MappingsForGame, $Name, $Parent, $properties, $properties.Count)
}

Add-Mapping 'DCInGameMerchantStockBuyDataAsset' 'DCTableDataAsset' ([ordered]@{
    StockBuyItemArray = New-PropertyType 'ArrayProperty' $null (New-PropertyType 'StructProperty' 'DCInGameMerchantStockBuyItemData')
})
Add-Mapping 'DCInGameMerchantStockBuyItemData' $null ([ordered]@{
    UniqueId = New-PropertyType 'UInt64Property'
    ItemId = New-PropertyType 'SoftObjectProperty'
    ItemCount = New-PropertyType 'IntProperty'
    ItemRate = New-PropertyType 'IntProperty'
    Stock = New-PropertyType 'IntProperty'
    RequiredItemId = New-PropertyType 'SoftObjectProperty'
    RequiredAmount = New-PropertyType 'IntProperty'
})

$root = 'DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/'
$folders = @('Merchant/StockBuy/', 'InGameMerchant/InGameMerchantStockBuy/')
try {
    $provider.ReadScriptData = $true
    $provider.ReadShaderMaps = $false
    $provider.SkipReferencedTextures = $true
    $provider.UseLazyPackageSerialization = $true
    $provider.MappingsContainer = $mappings
    $provider.Initialize()
    $null = $provider.MountAsync().GetAwaiter().GetResult()
    $report = [ordered]@{}
    foreach ($folder in $folders) {
        $prefix = $root + $folder
        $paths = @($provider.Files.Keys.Where({ $_.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) }) |
            Where-Object { $_.EndsWith('.uasset', [StringComparison]::OrdinalIgnoreCase) } | Sort-Object)
        if (-not $paths.Count) { throw "No mounted assets under $prefix." }
        $entries = foreach ($path in $paths) {
            $file = $provider.Files[$path]
            $package = $provider.LoadPackage($file)
            if ($package.ExportsLazy.Count -ne 1) { throw "Expected one export at $path." }
            $object = [Newtonsoft.Json.JsonConvert]::SerializeObject($package.ExportsLazy[0].Value) |
                ConvertFrom-Json -AsHashtable -Depth 100
            $rows = $object.Properties.StockBuyItemArray
            if ($null -eq $rows) { throw "Missing native purchase rows at $path. $($object | ConvertTo-Json -Compress -Depth 15)" }
            [ordered]@{ asset = [IO.Path]::GetFileNameWithoutExtension($path); rows = @($rows) }
        }
        $report[$folder] = @($entries)
    }
    $report | ConvertTo-Json -Depth 12 -Compress | Set-Content -LiteralPath $OutputFile -Encoding utf8
} finally { $provider.Dispose() }
