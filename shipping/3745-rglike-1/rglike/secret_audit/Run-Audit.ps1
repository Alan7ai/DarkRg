$ErrorActionPreference = 'Stop'
$workspace = (Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$log = Join-Path (Split-Path $PSScriptRoot -Parent) 'logs/secret-audit'
$dotnet = Join-Path $workspace 'tools/dotnet10/dotnet.exe'
$client = Join-Path $workspace 'runtime/client/DungeonCrawler'
$env:DOTNET_CLI_HOME = Join-Path $log 'dotnet'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_GENERATE_ASPNET_CERTIFICATE = 'false'
$env:DOTNET_ADD_GLOBAL_TOOLS_TO_PATH = 'false'
New-Item -ItemType Directory -Force -Path $log | Out-Null

$project = Join-Path $PSScriptRoot 'SecretAudit.csproj'
& $dotnet build $project -c Release -v minimal "-p:RestoreSources=$PSScriptRoot" -p:NuGetAudit=false
if ($LASTEXITCODE -ne 0) { throw 'Metadata reader build failed.' }
$reader = Join-Path $PSScriptRoot 'bin/Release/net10.0/SecretAudit.dll'
$packages = Join-Path $PSScriptRoot 'packages.cjs'
$inputFile = Join-Path $log 'packages.json'
$outputFile = Join-Path $log 'packages.raw.json'
foreach ($pass in @('initial', 'resolved')) {
    $options = @()
    if ($pass -eq 'resolved') { $options += '--augment' }
    & node $packages @options | Set-Content -LiteralPath $inputFile -Encoding utf8
    if ($LASTEXITCODE -ne 0) { throw "Package selection failed for $pass." }
    $readLog = Join-Path $log 'package-read.log'
    & $dotnet $reader $client $inputFile $outputFile 2>&1 | Set-Content -LiteralPath $readLog -Encoding utf8
    if ($LASTEXITCODE -ne 0) { throw "Asset metadata read failed for $pass." }
}
& node (Join-Path $PSScriptRoot 'summarize.cjs')
if ($LASTEXITCODE -ne 0) { throw 'Room and layer verification failed.' }
