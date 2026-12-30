param([Parameter(Mandatory)][string]$OutputFile)
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$ErrorActionPreference = 'Stop'
$bin = (Join-Path $project 'tools/jeweler-ui-3703-probe/bin/Debug/net10.0')
foreach ($dll in Get-ChildItem -LiteralPath $bin -Filter '*.dll') {
    try { [void][System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromAssemblyPath($dll.FullName) } catch {}
}
$version = [CUE4Parse.UE4.Versions.VersionContainer]::new([CUE4Parse.UE4.Versions.EGame]::GAME_UE5_8)
$provider = [CUE4Parse.FileProvider.DefaultFileProvider]::new((Join-Path $project 'runtime/client/DungeonCrawler'),
    [IO.SearchOption]::AllDirectories, $version, [StringComparer]::OrdinalIgnoreCase)
try {
    $probe = [Reflection.Assembly]::LoadFrom((Join-Path $bin 'JewelerProbe.dll'))
    $provider.MappingsContainer = [Activator]::CreateInstance($probe.GetType('JewelerMappings'), $true)
    $provider.UseLazyPackageSerialization = $true
    $provider.SkipReferencedTextures = $true
    $provider.Initialize()
    $null = $provider.MountAsync().GetAwaiter().GetResult()
    $catalog = Get-Content -LiteralPath (Join-Path $project 'research/evidence/3094-native-all-item-catalog.json') -Raw | ConvertFrom-Json -AsHashtable
    $art = $catalog.records | ForEach-Object { $_.decoded.Properties['ArtData[28]'].AssetPathName.Split('.')[0] } | Sort-Object -Unique
    $files = $provider.Files
    $report = [ordered]@{}
    foreach ($name in $art) {
        if ($name -match '/(BareHands|BareHandRight)$') { continue }
        $path = $name.Replace('/Game/', 'DungeonCrawler/Content/') + '.uasset'
        $file = $files[$path]
        if (!$file) { throw "Missing item art $path" }
        $package = $provider.LoadPackage($file)
        $icons = foreach ($ref in $package.ImportedPackages.Value) {
            if ($ref.Name -match 'Icon' -and $ref.Name -notmatch '_LowViolence$') { $ref.Name }
        }
        $unique = @($icons | Sort-Object -Unique)
        if ($unique.Count -ne 1) { throw "Expected one standard icon for $name" }
        $report[$name] = $unique[0]
    }
    $report | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $OutputFile -Encoding utf8
} finally { $provider.Dispose() }
