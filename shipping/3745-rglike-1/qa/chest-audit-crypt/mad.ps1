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
 $paths=@($provider.Files.Keys | Where-Object { $_ -match '/(BP_GameSpawnerGroup|BP_SingleGameSpawnerGroup|Crypt_MadCorridors_D|(?:BP_|SM_|SK_|Id_Props_)[^/]*(?:Hoard|OrnateChestLarge|GoldChest|CursedSealedChest|Chest_Special|Chest_Large|ChestOrnate_Large|ChestSpecial_Base|Chest_Base|AnimatedChestBase)[^/]*)\.(uasset|umap)$' } | Sort-Object -Unique)
 $results=foreach($path in $paths){
   $package=$provider.LoadPackage($path)
   $bytes=$provider.Files[$path].Read()
   $imports=$package.ImportedPackages.Value
   $header=$package.Summary.TotalHeaderSize
   $actors=@(for($i=0;$i -lt $package.ExportMap.Length;$i++){
     $ex=$package.ExportMap[$i]
     $name=$package.NameMap[$ex.ObjectName.NameIndex].Name
     $offset=[BitConverter]::ToUInt32($bytes,32)+$i*72
     $owner=[BitConverter]::ToUInt64($bytes,$offset+24)
     $t=[BitConverter]::ToUInt32($bytes,$offset+36)
     $type=if(($t -shr 30) -eq 2){$imports[$t -band 0x3fffffff].Name}
     $start=[int]($header+$ex.CookedSerialOffset)
     $len=[int]$ex.CookedSerialSize
     if ($path.EndsWith('.umap') -and $i -notin 164,202,215,324,362,481,504,542 -and !$([Convert]::ToHexString($bytes,$start,$len) -match 'E2010000')) {continue}
     [ordered]@{id=$i;n=$name;owner=$owner.ToString();type=$type;size=$len;body=[Convert]::ToHexString($bytes,$start,[Math]::Min($len,50000))}
   })
   [ordered]@{path=$path;hash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes));imports=@($imports | ForEach-Object Name | Where-Object { $_ -match '/(SK_|SM_|BP_|Id_Props_)' } | Sort-Object -Unique);actors=$actors}
 }
 $results | ConvertTo-Json -Compress -Depth 6
} finally {$provider.Dispose()}



