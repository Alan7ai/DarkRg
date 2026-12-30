# Inspect merchant data schemas for the standalone Roguelike branch. No game process.
[CmdletBinding()]
param([string]$VerifyContainer,[string]$Profile='Crypts_N')
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$bin = Join-Path $project 'tools/DndAssetProbe/bin/Release/net10.0'
foreach ($dll in Get-ChildItem -LiteralPath $bin -Filter '*.dll') {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($dll.FullName) } catch {}
}
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new((Join-Path $project 'runtime/client/DungeonCrawler'),
    [IO.SearchOption]::AllDirectories, $version, [StringComparer]::OrdinalIgnoreCase)
$provider.ReadScriptData = $false
$provider.ReadShaderMaps = $false
$provider.SkipReferencedTextures = $true
$provider.UseLazyPackageSerialization = $true
$probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'DndAssetProbe.dll'))
$provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('MetadataOnlyMappings'),$true)
$provider.Initialize()
if ($VerifyContainer) { $provider.RegisterVfs((Resolve-Path -LiteralPath $VerifyContainer).Path) }
if ($Profile -notin @('Crypts_N','Crypts_HR','IceCavern_N','Goblin_N','Goblin_HR')) {throw 'Unknown stock profile'}
try {
    $null = $provider.MountAsync().GetAwaiter().GetResult()
    $prefix = 'DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2'
    $base = "InGameMerchant/InGameMerchantStockBuy/Id_InGameMerchantStockBuy_GoblinSmuggler_$Profile"
    $rows = foreach ($rel in @(
        "InGameMerchant/InGameMerchantSchedule/Id_InGameMerchantSchedule_GoblinSmuggler_$Profile",
        "InGameMerchant/InGameMerchant/Id_InGameMerchant_GoblinSmuggler_$Profile",
        'Spawner/Spawner/Id_Spawner_New_NPC_GoblinSmuggler',
        ($base + '_01'), ($base + '_02'), ($base + '_04'), ($base + '_12')
    )) {
        $entry = $provider.Files["$prefix/$rel.uasset"]
        if (!$entry) {throw "Missing $rel"}
        $package = $provider.LoadPackage($entry)
        $values = $entry.Read()
        $exports = foreach ($export in $package.ExportMap) {
            $name = $package.NameMap[$export.ObjectName.NameIndex].Name
            $offset = [int]($package.Summary.TotalHeaderSize+$export.CookedSerialOffset)
            $size = [int]$export.CookedSerialSize
            [ordered]@{name=$name; offset=$offset; size=$size;
                fields=[Convert]::ToHexString($values,$offset,$size)}
        }
        [ordered]@{path=$rel; active=$entry.Vfs.Name; names=@($package.NameMap | ForEach-Object { $_.Name }); exports=@($exports)}
    }
    $rows | ConvertTo-Json -Depth 6 -Compress
} finally { $provider.Dispose() }
