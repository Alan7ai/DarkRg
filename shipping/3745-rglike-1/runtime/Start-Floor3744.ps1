[CmdletBinding(DefaultParameterSetName = 'Check')]
param(
    [Parameter(ParameterSetName = 'Check')][switch]$CheckOnly,
    [Parameter(Mandatory, ParameterSetName = 'Run')][switch]$Run,
    [Parameter(Mandatory, ParameterSetName = 'Restore')][switch]$Restore
)

$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$supervisor = Join-Path $project 'backend/Restart-Floor3744Backend.ps1'
$ordinarySupervisor = Join-Path $project 'backend/Restart-OwnedBackend.ps1'
$statePath = Join-Path $project 'backend/run-state.json'
$entry = Join-Path $PSScriptRoot 'Test-Range3744.ps1'
$clientProfile = Join-Path $PSScriptRoot 'lower-floor-3744/client-profile'
$previousSelector = $env:DND_LOCAL_FLOOR_CANDIDATE
$mutex = [Threading.Mutex]::new($false, 'Local\DND-Manual-Game-Launcher')
$locked = $false
try {
    $env:DND_LOCAL_FLOOR_CANDIDATE = '3744'
    if (-not ($Run -or $Restore)) {
        $backend = & $supervisor -CheckOnly | ConvertFrom-Json
        $assetCheck = & $entry -LowerFloor3744 -CheckOnly | ConvertFrom-Json
        $assetCheck | Add-Member -NotePropertyMembers @{ Backend = $backend; ClientProfile = $clientProfile } -PassThru | ConvertTo-Json -Depth 6
        return
    }

    try { $locked = $mutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Another DND controller is active' }
    if ($Restore) {
        try { & $entry -LowerFloor3744 -Restore }
        finally { & $supervisor -RetireFloor3744 }
        return
    }

    $null = & $supervisor -CheckOnly
    $initial = if(Test-Path -LiteralPath $statePath){Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json}
    $defaultWasRunning = $initial -and -not $initial.floorCandidate -and [bool](Get-Process -Id $initial.pid -ErrorAction SilentlyContinue)
    if($defaultWasRunning){throw "Unsupported ordinary backend ownership in private candidate"}
    try {
        & $entry -LowerFloor3744 -Run
    } finally {
        $env:DND_LOCAL_FLOOR_CANDIDATE = $null
        $current = if(Test-Path -LiteralPath $statePath){Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json}
        if ($current.floorCandidate -eq 3744) {
            if ($defaultWasRunning) { & $ordinarySupervisor }
            else { & $supervisor -RetireFloor3744 }
        } elseif ($defaultWasRunning -and -not (Get-Process -Id $current.pid -ErrorAction SilentlyContinue)) {
            & $ordinarySupervisor
        }
    }
} finally {
    $env:DND_LOCAL_FLOOR_CANDIDATE = $previousSelector
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
