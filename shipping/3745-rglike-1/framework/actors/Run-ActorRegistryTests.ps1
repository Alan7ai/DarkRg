$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$zig = Join-Path $project 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
$scratch = Join-Path ([IO.Path]::GetTempPath()) 'dnd-framework-actor-tests'
New-Item -ItemType Directory -Force -Path $scratch | Out-Null
$savedGlobalCache = $env:ZIG_GLOBAL_CACHE_DIR
$savedLocalCache = $env:ZIG_LOCAL_CACHE_DIR
try {
    $env:ZIG_GLOBAL_CACHE_DIR = Join-Path $scratch 'zig-global'
    $env:ZIG_LOCAL_CACHE_DIR = Join-Path $scratch 'zig-local'
    $testProgram = Join-Path $scratch 'ActorRegistryTests.exe'
    & $zig c++ -std=c++17 -Wall -Wextra -Werror -pedantic -O2 (Join-Path $PSScriptRoot 'ActorRegistryTests.cpp') -o $testProgram
    if ($LASTEXITCODE -ne 0) { throw "Actor registry compilation failed ($LASTEXITCODE)." }

    $baseline = Join-Path $project 'framework/evidence/baselines.cjs'
    $references = & node -e 'const {archive,run,repeat}=require(process.argv[1]);console.log(JSON.stringify({archive,run,repeat}));' $baseline |
        ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw 'Could not load sealed baseline locations.' }
    $archive = Join-Path $project $references.archive
    $archivedFiles = Get-Content -LiteralPath (Join-Path $archive 'files.json') -Raw | ConvertFrom-Json -AsHashtable
    function Read-ArchivedRegistry([string]$File) {
        $path = Join-Path $archive $File
        $expected = $archivedFiles[$File]
        if (-not $expected -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected) {
            throw "Missing or changed sealed registry: $File"
        }
        Get-Content -LiteralPath $path | ConvertFrom-Json
    }

    $firstRound = Read-ArchivedRegistry "$($references.run)/crypt-monster-registry.jsonl"
    $secondRound = Read-ArchivedRegistry "$($references.run)/$($references.repeat)/crypt-monster-registry.jsonl"

    function Get-Checkpoint($rows, $milestone, $round) {
        $matches = @($rows | Where-Object {
            $_.status -eq 'same_round_registry' -and $_.registry.round -eq $round -and $_.milestones -contains $milestone
        })
        if ($matches.Count -ne 1) { throw "Expected one record for round $round at $milestone." }
        return $matches[0].registry
    }

    $firstTransit = Get-Checkpoint $firstRound 'RuinsTransit' 1
    $firstCrypt = Get-Checkpoint $firstRound 'CryptArrival' 1
    $firstOverflow = Get-Checkpoint $firstRound 'CryptTutorialActor' 1
    $secondTransit = Get-Checkpoint $secondRound 'RuinsTransit' 2
    $secondCrypt = Get-Checkpoint $secondRound 'CryptArrival' 2
    Write-Output "Historical aggregate counts, round 1 $($firstTransit.count) -> $($firstCrypt.count) -> $($firstOverflow.count) (overflow $($firstOverflow.overflow)), round 2 $($secondTransit.count) -> $($secondCrypt.count)"
    & $testProgram $firstTransit.count $firstCrypt.count $firstOverflow.count $firstOverflow.overflow $secondTransit.count $secondCrypt.count
    if ($LASTEXITCODE -ne 0) { throw "Actor registry replay failed ($LASTEXITCODE)." }
} finally {
    $env:ZIG_GLOBAL_CACHE_DIR = $savedGlobalCache
    $env:ZIG_LOCAL_CACHE_DIR = $savedLocalCache
}
