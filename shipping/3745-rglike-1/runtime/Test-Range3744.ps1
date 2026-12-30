[CmdletBinding(DefaultParameterSetName = 'Check')]
param(
    [Parameter(ParameterSetName = 'Check')][switch]$CheckOnly,
    [Parameter(Mandatory, ParameterSetName = 'Run')][switch]$Run,
    [Parameter(Mandatory, ParameterSetName = 'Restore')][switch]$Restore,
    [switch]$MonsterModels,
    [switch]$MapMarkers3722,
    [switch]$LowerFloor3723,
    [switch]$LowerFloor3724,
    [switch]$LowerFloor3725,
    [switch]$LowerFloor3726,
    [switch]$LowerFloor3728,
    [switch]$LowerFloor3729,
    [switch]$LowerFloor3730,
    [switch]$LowerFloor3731,
    [switch]$LowerFloor3732,
    [switch]$LowerFloor3733,
    [switch]$LowerFloor3734,
    [switch]$LowerFloor3739,
    [switch]$LowerFloor3740,
    [switch]$LowerFloor3741,
    [switch]$LowerFloor3742,
    [switch]$LowerFloor3744
)

$ErrorActionPreference = 'Stop'
if (-not $LowerFloor3744) { throw 'Private 3744 entry only' }
$entry = Join-Path $PSScriptRoot 'Test-HighRollerEntry3713.ps1'
$client = Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client'
$paks = Join-Path $client 'DungeonCrawler/Content/Paks'
$expectedParent = 'ed05d8d33dde081a175dcaa581d76099e2098ca3cedbde806ae8a6e85689f000'
$packs = [ordered]@{
    'lower-floor-3744/map' = 'pakchunk3716-Windows_3_P'
    'idle-sleep-3721/manager' = 'pakchunk3717-Windows_3_P'
}
$candidate = 3721
$logDirectory = 'idle-sleep-3721'
$isolatedFloors = @(if ($LowerFloor3739) { 3739 }; if ($LowerFloor3740) { 3740 }; if ($LowerFloor3741) { 3741 }; if ($LowerFloor3742) { 3742 }; if ($LowerFloor3744) { 3744 })
if ($isolatedFloors.Count -gt 1) { throw 'Select a single isolated floor candidate' }
$useCrypt = $LowerFloor3728 -or $LowerFloor3729 -or $LowerFloor3730 -or $LowerFloor3731 -or $LowerFloor3732 -or $LowerFloor3733 -or $LowerFloor3734 -or $isolatedFloors.Count
$useNpcClient = $LowerFloor3724 -or $LowerFloor3725 -or $LowerFloor3726 -or $useCrypt
if ($MapMarkers3722 -or $LowerFloor3723 -or $useNpcClient) {
    $packs['map-markers-3722/overlay'] = 'pakchunk3722-Windows_3_P'
    $candidate = 3722
    $logDirectory = 'map-markers-3722'
}
if ($LowerFloor3723 -or $useNpcClient) {
    $packs.Remove('idle-sleep-3721/manager')
    $packs['lower-floor-3723/gameplay'] = 'pakchunk3723-Windows_3_P'
    $candidate = 3723
    $logDirectory = 'lower-floor-3723'
}
if ($useNpcClient) {
    $entry = Join-Path $PSScriptRoot 'Test-HighRollerEntry3724.ps1'
    $launcherHashes = Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'lower-floor-3724/launcher-hashes.json'
    if ((Get-FileHash -LiteralPath $launcherHashes).Hash -ne '75db21d5abde5bebda6087e333ebab777cf40321e85d9ad754990cc19829f047') {
        throw '3724 launcher manifest changed since freeze'
    }
    foreach ($script in (Get-Content -LiteralPath $launcherHashes -Raw | ConvertFrom-Json)) {
        if ((Get-FileHash -LiteralPath (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') $script.name)).Hash -ne $script.sha256) {
            throw "3724 launcher changed since freeze: $($script.name)"
        }
    }
    $packs['lower-floor-3724/gameplay'] = 'pakchunk3724-Windows_4_P'
    if ($LowerFloor3725 -or $LowerFloor3726 -or $useCrypt) {
        # Portal colors are supplied by the active round.
        $candidate = 3725
    } else {
        $packs['lower-floor-3724/spawn'] = 'pakchunk4724-Windows_4_P'
        $candidate = 3724
    }
    if ($LowerFloor3726 -or $useCrypt) {
        $packs['lower-floor-3726/material'] = 'pakchunk4726-Windows_5_P'
        $candidate = 3726
    }
    if ($useCrypt) {
        $packs['lower-floor-3728/gameplay'] = 'pakchunk3728-Windows_6_P'
        $candidate = 3728
    }
    if ($LowerFloor3729) {
        $packs['lower-floor-3729/gameplay'] = 'pakchunk3729-Windows_7_P'
        $candidate = 3729
    }
    if ($LowerFloor3730) {
        $packs['lower-floor-3730/gameplay'] = 'pakchunk3730-Windows_8_P'
        $candidate = 3730
    }
    if ($LowerFloor3731 -or $LowerFloor3732 -or $LowerFloor3733 -or $LowerFloor3734 -or $isolatedFloors.Count) {
        $packs['lower-floor-3731/gameplay'] = 'pakchunk3731-Windows_9_P'
        $candidate = 3731
    }
    if ($LowerFloor3732) {
        $packs['lower-floor-3732/gameplay'] = 'pakchunk3732-Windows_10_P'
        $candidate = 3732
    }
    if ($LowerFloor3733) {
        $packs['lower-floor-3733/gameplay'] = 'pakchunk3733-Windows_11_P'
        $candidate = 3733
    }
    if ($LowerFloor3734) {
        $packs['lower-floor-3734/gameplay'] = 'pakchunk3734-Windows_12_P'
        $candidate = 3734
    }
    if ($isolatedFloors.Count) {
        $candidate = $isolatedFloors[0]
        if ($Run -and $env:DND_LOCAL_FLOOR_CANDIDATE -cne [string]$candidate) {
            throw "Use Start-Floor$candidate.cmd for the isolated $candidate profile"
        }
        if (-not $Restore) {
            $manifestHash = switch ($candidate) {
                3739 { '639a8db0aa76af35229540c8ee40ee4ed2253bac150b4ef42aad6cd9c005223d' }
                3740 { 'abc4f321cc188880d9188d9a9bda6a167fd2021034bad4b4def5af2ea14b34d2' }
                3741 { '8aee23810583c4b92806812ee82d906d08fa5adcc5cbb4c20a0f2502878f4238' }
                3742 { 'c6c3cdf837bf7552363cac728cc92c806990d857edc90f1fc38ee69c134e18bf' }
                3744 { '6931a0214bc89832896a825f3c9ff376a1864b19a3c7548d65fe69428c448c56' }
            }
            $candidateLauncherHashes = Join-Path $PSScriptRoot "lower-floor-$candidate/deployment-hashes.json"
            if ((Get-FileHash -LiteralPath $candidateLauncherHashes).Hash -ne $manifestHash) {
                throw "$candidate launcher manifest changed since freeze"
            }
            $project = Split-Path $PSScriptRoot -Parent
            foreach ($script in (Get-Content -LiteralPath $candidateLauncherHashes -Raw | ConvertFrom-Json)) {
                if ((Get-FileHash -LiteralPath (Join-Path $project $script.path)).Hash -ne $script.sha256) {
                    throw "$candidate launcher changed since freeze: $($script.path)"
                }
            }
            $entry = Join-Path $PSScriptRoot "Test-HighRollerEntry$candidate.ps1"
        }
        $packs["lower-floor-$candidate/gameplay"] = "pakchunk$candidate-Windows_$($candidate-3722)_P"
    }
    $logDirectory = "lower-floor-$candidate"
}

function Get-OverlayPlan {
    if (-not $Restore -and $isolatedFloors.Count) {
        foreach ($other in 3739,3740,3741,3742,3743,3744) {
            if ($other -eq $candidate) { continue }
            $overlay = "pakchunk$other-Windows_$($other-3722)_P"
            foreach ($extension in 'ucas','pak','utoc') {
                if (Test-Path -LiteralPath (Join-Path $paks "$overlay.$extension")) {
                    throw "Restore the staged $other overlay with Start-Floor$other.cmd --restore before launching $candidate"
                }
            }
        }
    }
    foreach ($kind in $packs.Keys) {
        $directory = Join-Path $PSScriptRoot $kind
        $manifest = @(Get-Content -LiteralPath (Join-Path $directory 'checkpoint-hashes.json') -Raw | ConvertFrom-Json)
        foreach ($extension in 'ucas','pak','utoc') {
            $name = "$($packs[$kind]).$extension"
            $source = Join-Path $directory $name
            $target = Join-Path $paks $name
            if (-not $Restore -and (Test-Path -LiteralPath $target)) { throw "Overlay target already exists: $target" }
            $record = @($manifest | Where-Object File -eq $name)
            $hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
            if ($record.Count -ne 1 -or $record[0].Hash -ne $hash) { throw "Source hash mismatch: $name" }
            [pscustomobject]@{ Source = $source; Target = $target; SHA256 = $hash }
        }
    }
}

function Assert-ClientClosed {
    $clientPrefix = [IO.Path]::GetFullPath($client) + '\'
    $live = @(Get-CimInstance Win32_Process | Where-Object {
        ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($clientPrefix, [StringComparison]::OrdinalIgnoreCase)) -or
        (-not $_.ExecutablePath -and $_.Name -match '^(DungeonCrawler.*|Tavern)\.exe$')
    })
    if ($live.Count) { throw "Close the local client before changing its $candidate overlays." }
}

$files = @(Get-OverlayPlan)
if ($Restore) {
    $restoreMutex = [Threading.Mutex]::new($false, 'Local\DND-Manual-Game-Launcher')
    $locked = $false
    try {
        try { $locked = $restoreMutex.WaitOne(0) }
        catch [Threading.AbandonedMutexException] { $locked = $true }
        if (-not $locked) { throw 'Another DND controller is active' }
        $pending = @($files | Where-Object { Test-Path -LiteralPath $_.Target })
        if ($pending.Count) { Assert-ClientClosed }
        foreach ($file in $pending) {
            if ((Get-FileHash -LiteralPath $file.Target).Hash -ne $file.SHA256) {
                throw "Please inspect the changed overlay before restoring: $($file.Target)"
            }
        }
        foreach ($file in $pending) { Remove-Item -LiteralPath $file.Target }
        [pscustomobject]@{ Restored = $true; RemovedFiles = $pending.Count } | ConvertTo-Json
    } finally {
        if ($locked) { $restoreMutex.ReleaseMutex() }
        $restoreMutex.Dispose()
    }
    return
}
$expectedClient = if ($useNpcClient) { '6071b0f93f05eab6b62b1de24c8dfd43b3d8944d4e24c4e8c85a350215c6924b' } else { $expectedParent }
if ($LowerFloor3740 -or $LowerFloor3741 -or $LowerFloor3742 -or $LowerFloor3744) {
    $expectedClient = (& (Join-Path $PSScriptRoot 'Get-LootClientManifest3744.ps1')).client.sha256
}
$baseline = & $entry -CheckOnly -MonsterModels:$MonsterModels | ConvertFrom-Json
$preflight = @($baseline.LauncherPreflight | ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object ReadyForControlledDeployment -eq $true)
if ($preflight.Count -ne 1 -or $preflight[0].CandidateSHA256 -ne $expectedClient -or
    -not $preflight[0].HighRollerLoot -or $preflight[0].MonsterLod3715) {
    throw "Unexpected client composition for candidate $candidate"
}
$receipt = [ordered]@{ Candidate = $candidate; ParentSHA256 = $expectedParent; Files = $files }
if ($useNpcClient) { $receipt.ClientSHA256 = $expectedClient }
if (-not $Run) {
    $receipt.ReadyForControlledDeployment = $true
    $receipt.GameLaunched = $false
    $receipt | ConvertTo-Json -Depth 4
    return
}

$identity = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $identity.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Administrator context required by the existing isolated launcher'
}
# Parent launch and cleanup run synchronously on this thread and re-enter this mutex.
$mutex = [Threading.Mutex]::new($false, 'Local\DND-Manual-Game-Launcher')
$held = $false
$transcribing = $false
$created = [Collections.Generic.List[object]]::new()
$verified = [Collections.Generic.HashSet[string]]::new()
$cleanupErrors = [Collections.Generic.List[string]]::new()
try {
    try { $held = $mutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $held = $true }
    if (-not $held) { throw 'Another DND controller is active' }
    Assert-ClientClosed
    Start-Transcript -LiteralPath (Join-Path $PSScriptRoot "$logDirectory/launch-session.log") | Out-Null
    $transcribing = $true
    $null = & $entry -CheckOnly -MonsterModels:$MonsterModels
    foreach ($file in $files) {
        $inputStream = [IO.File]::OpenRead($file.Source)
        try {
            $outputStream = [IO.File]::Open($file.Target, 'CreateNew', 'Write', 'None')
            try {
                $created.Add($file)
                $inputStream.CopyTo($outputStream)
            } finally { $outputStream.Dispose() }
        } finally { $inputStream.Dispose() }
        if ((Get-FileHash -LiteralPath $file.Target).Hash -ne $file.SHA256) {
            throw "Staged overlay hash mismatch: $($file.Target)"
        }
        $null = $verified.Add($file.Target)
    }
    & $entry -Run -MonsterModels:$MonsterModels
} finally {
    try {
        if ($created.Count) {
            Assert-ClientClosed
            foreach ($file in $created) {
                try {
                    if ($verified.Contains($file.Target) -and (Get-FileHash -LiteralPath $file.Target).Hash -ne $file.SHA256) {
                        throw "Staged overlay changed: $($file.Target)"
                    }
                    Remove-Item -LiteralPath $file.Target
                } catch { $cleanupErrors.Add($_.Exception.Message) }
            }
            if ($cleanupErrors.Count) { throw ($cleanupErrors -join [Environment]::NewLine) }
        }
    } finally {
        try {
            if ($transcribing) { Stop-Transcript | Out-Null }
        } finally {
            if ($held) { $mutex.ReleaseMutex() }
            $mutex.Dispose()
        }
    }
}

