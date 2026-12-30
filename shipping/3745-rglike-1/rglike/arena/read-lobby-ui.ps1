# Read the Arena-specific widgets and check the two mounted UI brushes.
[CmdletBinding()]
param([string]$VerifyContainer)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$bin=Join-Path $project 'tools/DndAssetProbe/bin/Release/net10.0'
Get-ChildItem -LiteralPath $bin -Filter '*.dll' | ForEach-Object {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($_.FullName) } catch {}
}
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new((Join-Path $project 'runtime/client/DungeonCrawler'),
    [IO.SearchOption]::AllDirectories, $version, [StringComparer]::OrdinalIgnoreCase)
$provider.ReadScriptData = $true
$provider.ReadShaderMaps = $false
$provider.SkipReferencedTextures = $true
$provider.UseLazyPackageSerialization = $true
$probe=[Reflection.Assembly]::LoadFrom((Join-Path $bin 'DndAssetProbe.dll'))
$provider.MappingsContainer=[Activator]::CreateInstance($probe.GetType('MetadataOnlyMappings'),$true)
$provider.Initialize()
$expected='pakchunk1700-Windows.utoc'
if ($VerifyContainer) {
    $toc=(Resolve-Path -LiteralPath $VerifyContainer).Path
    $provider.RegisterVfs($toc)
    $expected=[IO.Path]::GetFileName($toc)
}
try {
$null = $provider.MountAsync().GetAwaiter().GetResult()
$titles=[ordered]@{
    WB_DungeonSelectV2Arena = 195
    WB_DungeonSelectV2SlotArena = 84
    WB_DungeonSlot_TheArena = 48
    WB_BtnDungeonList = 489
}
foreach ($name in $titles.Keys) {
    $assetPath="DungeonCrawler/Content/DungeonCrawler/UI/Widgets/Meta/Lobby/Play/$name.uasset"
    $entry=$provider.Files[$assetPath]
    if (!$VerifyContainer -and $entry.Vfs.Name -cne $expected) {
        $stock = @($provider.MountedVfs | Where-Object Name -CEQ $expected)
        if ($stock.Count -ne 1) { throw "Missing unique source $expected" }
        $entry = $stock[0].Files[$assetPath]
    }
    if ($entry.Vfs.Name -cne $expected) {throw "Unexpected widget source for $name, found $($entry.Vfs.Name)"}
    $bytes=$entry.Read()
    if (!$VerifyContainer) {
        [Convert]::ToBase64String($bytes)
        continue
    }
    $package=$provider.LoadPackage($entry)
    $titleExport=$package.ExportMap[$titles[$name]]
    $titleAt=[int]($package.Summary.TotalHeaderSize+$titleExport.CookedSerialOffset)
    $archive=[CUE4Parse.UE4.Readers.FByteArchive]::new($name, $bytes, $version)
    try {
        $archive.Position = $titleAt
        $null=[CUE4Parse.UE4.Assets.Objects.Unversioned.FUnversionedHeader]::new($archive)
        $position=[int]$archive.Position
        if ([BitConverter]::ToUInt32($bytes,$position) -ne 2 -or $bytes[$position+4] -ne 255 -or
            [BitConverter]::ToUInt32($bytes,$position+5) -ne 1) {throw "Missing fixed label on $name"}
        $units = -[BitConverter]::ToInt32($bytes,$position+9)
        $textAt=$position+13
        if ($units -ne 13 -or $textAt+2*$units -gt $titleAt+$titleExport.CookedSerialSize -or
            [BitConverter]::ToUInt16($bytes,$textAt+2*($units-1)) -ne 0) {throw "Invalid display name length on $name"}
        $title=[Text.Encoding]::Unicode.GetString($bytes,$textAt,2*($units-1))
        if ($title -cne '肉鸽Rogue-Like') {throw "Incorrect mode title on $name"}
    } finally {
        $archive.Dispose()
    }
    $slot=$name -ceq 'WB_DungeonSelectV2SlotArena'
    $detail=$name -ceq 'WB_DungeonSelectV2Arena'
    $index=if ($slot) {19} elseif ($detail) {160} else {$titles[$name]}
    $export=$package.ExportMap[$index]
    $label=$package.NameMap[$export.ObjectName.NameIndex].Name
    $offset=[int]($package.Summary.TotalHeaderSize+$export.CookedSerialOffset)
    if ($slot) {
        if ($label -cne 'Get Open Visibility') {throw 'Unexpected Arena countdown binding'}
        $script=$package.ExportsLazy[$index].Value.ScriptBytecode
        $values=@($script | Where-Object { $_.GetType().Name -ceq 'EX_Let' } |
            ForEach-Object { $_.Assignment.Value })
        if ($values.Count -ne 2 -or $values[0] -ne 1 -or $values[1] -ne 1) {
            throw "Arena countdown visibility must collapse in both states. Decoded $values"
        }
    } elseif ($detail) {
        $archive = [CUE4Parse.UE4.Readers.FByteArchive]::new($name, $bytes, $version)
        try {
            $archive.Position=$offset
            $header = [CUE4Parse.UE4.Assets.Objects.Unversioned.FUnversionedHeader]::new($archive)
            $fields = [CUE4Parse.UE4.Assets.Objects.Unversioned.FIterator]::new($header)
            $indices = [Collections.Generic.List[int]]::new()
            do {
                if (!$fields.Current.Item2) {throw 'Unexpected zero-valued panel field'}
                $indices.Add($fields.Current.Item1)
            } while ($fields.MoveNext())
            if ($label -cne 'Overlay' -or $export.ObjectName.ExtraIndex -ne 0 -or
                $export.CookedSerialSize -ne 37 -or ($indices -join ',') -cne '0,1,19' -or
                $archive.Position -ne $offset+4 -or $bytes[$offset+32] -ne 1) {
                throw "Unexpected schedule panel properties $indices"
            }
        } finally {
            $archive.Dispose()
        }
    }
    [ordered]@{type='widget';name=$name;active=$entry.Vfs.Name;export=$index;control=$label;
        titleExport=$titles[$name];title=$title;
        sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant()
    } | ConvertTo-Json -Compress
}
if ($VerifyContainer) {
    foreach ($path in @('Worldmap/WorldMap_TheArena_BG','IconDungeon/Icon_Dungeon_Arena')) {
        $entry=$provider.Files["DungeonCrawler/Content/DungeonCrawler/UI/Resources/$path.uasset"]
        if ($entry.Vfs.Name -cne $expected) {throw "Unexpected texture source for $path"}
        $bytes=$entry.Read()
        $package=$provider.LoadPackage($entry)
        $export=$package.ExportMap[0]
        if ($package.ExportMap.Count -ne 1 -or $package.ResolveObjectIndex($export.ClassIndex).Name.ToString() -cne 'Texture2D') {
            throw "Unexpected brush class for $path"
        }
        $name=$package.NameMap[$export.ObjectName.NameIndex].Name
        $start=[int]($package.Summary.TotalHeaderSize+$export.CookedSerialOffset)
        $prefix=[Text.Encoding]::ASCII.GetString($bytes,$start,256)
        $format='PF_B8G8R8A8'
        $at=$prefix.IndexOf(($format+[char]0),[StringComparison]::Ordinal)
        if ($at -lt 16 -or [BitConverter]::ToInt32($bytes,$start+$at-4) -ne $format.Length+1) {
            throw "Missing UI texture format for $path"
        }
        $w=[BitConverter]::ToInt32($bytes,$start+$at-16)
        $h=[BitConverter]::ToInt32($bytes,$start+$at-12)
        if ($bytes.Length -lt $w*$h*4) {throw "Missing inline pixels for $path"}
        [ordered]@{type='texture';name=$name;active=$entry.Vfs.Name;width=$w;height=$h;format=$format;
            sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant()
        } | ConvertTo-Json -Compress
    }
}
} finally {
    $provider.Dispose()
}
