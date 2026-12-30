#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Destination,
    [Parameter(Mandatory)][string]$Generated
)
$ErrorActionPreference = 'Stop'
foreach ($path in $Destination,$Generated) {
    if (![IO.Path]::IsPathFullyQualified($path)) { throw "Absolute path required: $path" }
}
$Generated = (Get-Item -LiteralPath $Generated).FullName
$project = [IO.Path]::GetFullPath("$PSScriptRoot/../../..")
# The panel variant uses its own content index. Its role reader must still
# come from the same verified portable build as the regular player edition.
$roleReader = Get-Content -LiteralPath "$Generated/Round.cs" -Raw -Encoding utf8
$profileChecks = @(Get-Content -LiteralPath "$PSScriptRoot/inputs/portable-profile-hashes.json" -Raw | ConvertFrom-Json)
if ($profileChecks.Count -ne 5) { throw 'Missing portable profile manifest' }
foreach ($entry in $profileChecks) {
    if ($roleReader.Contains($entry.development) -or
        [regex]::Matches($roleReader, [regex]::Escape($entry.portable)).Count -ne 1) {
        throw 'Stale player role reader. Regenerate the portable bridge before compiling the launcher.'
    }
}
$nativeReceipt = Get-Content -LiteralPath "$project/shipping/3745-rglike-1/runtime/lower-floor-3744/native/native-build.json" -Raw | ConvertFrom-Json
$contentSource = Get-Content -LiteralPath "$Generated/Content.cs" -Raw -Encoding utf8
if (!$roleReader.Contains($nativeReceipt.client.sha256) -or !$contentSource.Contains($nativeReceipt.client.sha256)) {
    throw 'Different client versions in the player catalog and role reader'
}
$desktop = Join-Path $project 'tools/player3745/desktop'
$runtime = Join-Path $project 'distribution/DND-Local-20261111/Launcher'
$zig = Join-Path $project 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
$work = Join-Path $project 'out/rglike-player/work/desktop-base'
$build = Join-Path $work ([guid]::NewGuid().ToString('N'))
$bin = Join-Path $build 'bin'
$null = New-Item -ItemType Directory -Path $bin -Force
$settings = @{
    TEMP=$build; TMP=$build; DOTNET_CLI_HOME="$work/cli"; NUGET_PACKAGES="$work/packages"
    DOTNET_CLI_TELEMETRY_OPTOUT='1'; DOTNET_GENERATE_ASPNET_CERTIFICATE='false'
    DOTNET_ADD_GLOBAL_TOOLS_TO_PATH='false'; DOTNET_NOLOGO='1'
    ZIG_LOCAL_CACHE_DIR="$work/zig-local"; ZIG_GLOBAL_CACHE_DIR="$work/zig-global"
}
$saved = @{}
Push-Location -LiteralPath $desktop
try {
    foreach ($key in $settings.Keys) {
        $saved[$key] = [Environment]::GetEnvironmentVariable($key)
        [Environment]::SetEnvironmentVariable($key,$settings[$key])
    }
    & dotnet build Play.csproj -c Release --nologo --disable-build-servers -o $bin "-p:Generated=$Generated" "-p:BaseIntermediateOutputPath=$build/obj/" '-p:NuGetAudit=false' "-p:RestoreSources=$build"
    if ($LASTEXITCODE) { throw 'Desktop build failed' }
    & $zig rc /fo "$build/Start.res" Start.rc
    if ($LASTEXITCODE) { throw 'Manifest compilation failed' }
    $include = Join-Path (Split-Path $zig -Parent) 'lib/libc/include/any-windows-any'
    & $zig cc -target x86_64-windows-gnu -isystem $include -Os -ffreestanding -nostdlib '-Wl,--entry,mainCRTStartup' '-Wl,--subsystem,windows' -s Start.c "$build/Start.res" -lkernel32 -luser32 -o "$build/Start.exe"
    if ($LASTEXITCODE) { throw 'Desktop bootstrap build failed' }
}
finally {
    Pop-Location
    foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key,$saved[$key]) }
}

# Reuse only the framework assets declared by the offline x64 runtime.
$source = Get-Content -LiteralPath "$runtime/DndLauncher.deps.json" -Raw | ConvertFrom-Json -AsHashtable
$deps = Get-Content -LiteralPath "$bin/Adventure.deps.json" -Raw | ConvertFrom-Json -AsHashtable
$config = Get-Content -LiteralPath "$bin/Adventure.runtimeconfig.json" -Raw | ConvertFrom-Json -AsHashtable
$options = $config.runtimeOptions
$options.Remove('frameworks')
$options.includedFrameworks = @()
$dlls = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
$null = $dlls.Add('hostfxr.dll')
foreach ($name in 'Microsoft.NETCore.App','Microsoft.WindowsDesktop.App') {
    $version = '8.0.28'
    $id = "$name.Runtime.win-x64/$version"
    $assets = $source.targets[$source.runtimeTarget.name][$id]
    if (!$assets.runtime -or !$source.libraries[$id]) { throw "Missing runtime: $id" }
    $deps.targets[$deps.runtimeTarget.name][$id] = $assets
    $deps.libraries[$id] = $source.libraries[$id]
    $options.includedFrameworks += @{name=$name;version=$version}
    foreach ($file in @($assets.runtime.Keys) + @($assets.native.Keys)) {
        if ($file -notmatch '^[a-z0-9._-]+\.dll$') { throw "Unexpected runtime file: $file" }
        $null = $dlls.Add($file)
    }
}
$deps | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath "$bin/Adventure.deps.json" -Encoding utf8NoBOM
$config | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath "$bin/Adventure.runtimeconfig.json" -Encoding utf8NoBOM
$core = Join-Path $Destination 'Core'
$null = [IO.Directory]::CreateDirectory($core)
foreach ($file in $dlls) { Copy-Item -LiteralPath "$runtime/$file" -Destination $core -Force }
foreach ($file in 'DotNet-LICENSE.txt','DotNet-ThirdPartyNotices.txt') {
    Copy-Item -LiteralPath "$runtime/../Controller/$file" -Destination $core -Force
}
foreach ($file in 'Adventure.exe','Adventure.dll','Adventure.deps.json','Adventure.runtimeconfig.json') {
    Copy-Item -LiteralPath "$bin/$file" -Destination $core -Force
}
Copy-Item -LiteralPath "$build/Start.exe" -Destination "$Destination/开始游戏.exe" -Force
