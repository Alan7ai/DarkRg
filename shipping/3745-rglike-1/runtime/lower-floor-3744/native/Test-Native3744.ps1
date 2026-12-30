[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$zig = Join-Path $project 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
$scratch = Join-Path ([IO.Path]::GetTempPath()) "dnd-native-3744-$PID"
New-Item -ItemType Directory -Force -Path $scratch | Out-Null
$previousGlobalCache = $env:ZIG_GLOBAL_CACHE_DIR
$previousLocalCache = $env:ZIG_LOCAL_CACHE_DIR
try {
    $env:ZIG_GLOBAL_CACHE_DIR = Join-Path $scratch 'zig-global'
    $env:ZIG_LOCAL_CACHE_DIR = Join-Path $scratch 'zig-local'
    $testApp = Join-Path $scratch 'Native3744Tests.exe'
    $testSource = Join-Path $project 'framework/actors/CourierRoomsTests.cpp'
    & $zig c++ -std=c++17 -Wall -Wextra -Werror -pedantic -O2 $testSource -o $testApp
    if ($LASTEXITCODE -ne 0) { throw "Native 3744 compilation failed ($LASTEXITCODE)." }
    & $testApp
    if ($LASTEXITCODE -ne 0) { throw "Native 3744 integration check failed ($LASTEXITCODE)." }
} finally {
    $env:ZIG_GLOBAL_CACHE_DIR = $previousGlobalCache
    $env:ZIG_LOCAL_CACHE_DIR = $previousLocalCache
}
