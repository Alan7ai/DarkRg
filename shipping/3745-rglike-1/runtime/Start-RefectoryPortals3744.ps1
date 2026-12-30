[CmdletBinding()]
param([switch]$CheckOnly,[switch]$TutorialInventory3032,[string]$TutorialInventoryConfiguration="",[ValidateSet(2893,2903,2906,2925,2934,2981,3408,3441,3636,3637,3638,3639,3640,3654,3656,3657,3660,3661,3663)][int]$CandidateVersion=2981)
$ErrorActionPreference = 'Stop'
$candidate = Join-Path $PSScriptRoot "refectory-portal-container-$CandidateVersion"
$roomVersion = 2794
if ($CandidateVersion -eq 3654) {
    $candidate = Join-Path $PSScriptRoot 'bath-native-portal-sorted-3654'
    $roomVersion = 3454
}
if ($CandidateVersion -in @(3656,3657,3660,3661,3663)) {
    if (-not $CheckOnly -and -not $TutorialInventory3032) { throw '3656 requires its exact inventory candidate' }
    $candidate = Join-Path $PSScriptRoot 'two-module-portal-activation-only-20261107'
    $roomVersion = 3454
}
if ($CandidateVersion -in @(3636,3637,3638,3639,3640)) {
    $candidate = Join-Path $PSScriptRoot "stables-sky-overlay-$CandidateVersion"
    $roomVersion = 3623
}
$paks = Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client/DungeonCrawler/Content/Paks'
$manifest = Get-Content (Join-Path $candidate 'deployment-manifest-2900.json') -Raw | ConvertFrom-Json
$receipt = Join-Path $candidate ('session-' + [datetime]::UtcNow.ToString('yyyyMMdd-HHmmssfff') + '.json')
$copied = [Collections.Generic.List[string]]::new()
$failure = $null
$cleanupFailure = $null
$mutex = [Threading.Mutex]::new($false, 'Local\DND-Manual-Game-Launcher')
$held = $false
function Assert-ProjectIdle {
    $prefix = [IO.Path]::GetFullPath((Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client')).TrimEnd('\') + '\'
    foreach ($process in @(Get-CimInstance Win32_Process)) {
        if ($process.ExecutablePath -and $process.ExecutablePath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Project game is still running'
        }
        if (-not $process.ExecutablePath -and $process.Name -match '^(DungeonCrawler.*|Tavern)\.exe$') {
            throw 'Existing game process identity unavailable'
        }
    }
}
try {
    if (Test-Path -LiteralPath (Join-Path $candidate 'withdrawn.json')) { throw 'Portal candidate withdrawn after client crash; use the restored baseline until a corrected candidate passes review' }
    try { $held = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $held = $true }
    if (-not $held) { throw 'Another project launcher is active' }
    if ($CandidateVersion -in @(3656,3657,3660,3661,3663) -and -not $CheckOnly) {
        . (Join-Path $PSScriptRoot 'TutorialInventoryCandidate3744.ps1')
        if ((Assert-DndTutorialInventory3032).version -ne $CandidateVersion) { throw '3656 activation overlay requires exact client' }
    }
    if ($manifest.Version -ne 2893 -or ($manifest.Files.Name | Sort-Object) -join ',' -ne 'pakchunk2893-Windows_0_P.pak,pakchunk2893-Windows_0_P.ucas,pakchunk2893-Windows_0_P.utoc') {
        throw 'Unexpected portal manifest'
    }
    foreach ($file in $manifest.Files) {
        $source = Join-Path $candidate $file.Name
        if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $file.SHA256) { throw 'Portal candidate hash mismatch' }
        if (Test-Path -LiteralPath (Join-Path $paks $file.Name)) { throw 'Portal overlay already present, inspect its owner before retrying' }
    }
    & (Join-Path $PSScriptRoot 'Start-TutorialRoomCandidate3744.ps1') -CheckOnly -CandidateVersion $roomVersion -TutorialInventory3032:$TutorialInventory3032 -TutorialInventoryConfiguration $TutorialInventoryConfiguration
    if ($CheckOnly) { return }
    Assert-ProjectIdle
    foreach ($file in $manifest.Files) {
        $target = Join-Path $paks $file.Name
        [IO.File]::Copy((Join-Path $candidate $file.Name), $target, $false)
        $copied.Add($target)
    }
    & (Join-Path $PSScriptRoot 'Start-TutorialRoomCandidate3744.ps1') -CandidateVersion $roomVersion -TutorialInventory3032:$TutorialInventory3032 -TutorialInventoryConfiguration $TutorialInventoryConfiguration
} catch {
    $failure = $_ | Out-String
    throw
} finally {
    try {
        if ($copied.Count) {
            Assert-ProjectIdle
            foreach ($target in $copied) {
                $file = $manifest.Files | Where-Object Name -eq ([IO.Path]::GetFileName($target))
                if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $file.SHA256) { throw 'Overlay changed, cleanup refused' }
            }
            foreach ($target in $copied) { Remove-Item -LiteralPath $target }
        }
    } catch {
        $cleanupFailure = $_ | Out-String
        throw
    } finally {
        if (-not $CheckOnly) {
            [ordered]@{ControllerPID=$PID;FinishedUtc=[datetime]::UtcNow.ToString('o');Error=$failure;CleanupError=$cleanupFailure;Copied=@($copied);OverlayAbsent=@($manifest.Files | Where-Object { Test-Path -LiteralPath (Join-Path $paks $_.Name) }).Count -eq 0} |
                ConvertTo-Json -Depth 4 | Out-File -LiteralPath $receipt -NoClobber -Encoding utf8
        }
        if ($held) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
    }
}

