[CmdletBinding(DefaultParameterSetName='Check')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Run')][switch]$Run,
    [switch]$BoneNames03,
    [switch]$NativeBind01,
    [switch]$NativeFacing01,
    [switch]$NativeSword02,
    [switch]$DeepSeekAllVariants,
    [switch]$SelectedCharacterName,
    [switch]$HideTutorialComplete,
    [switch]$ClaudeGameFacing,
    [switch]$GptGameFacing,
    [switch]$ColorFrontVariants,
    [switch]$ColorFrontBindFix,
    [switch]$RuinsSky,
    [switch]$HighRollerMonsters,
    [switch]$Ruins3x3,
    [switch]$Ruins5x5,
    [switch]$RuinsMonster512,
    [switch]$RuinsNav512,
    [switch]$RuinsNavBounds,
    [switch]$RuinsDistanceCull,
    [switch]$RuinsCullRefresh,
    [switch]$Ruins2x2,
    [switch]$RuinsNearby,
    [switch]$RuinsNearbyTrace,
    [switch]$SkipOptionalMonsterDiagnostics,[switch]$MapStashJeweler3704,[switch]$NoMonsterModels,[switch]$HighRollerLoot
)

$ErrorActionPreference = 'Stop'
if($MapStashJeweler3704 -and (-not $RuinsCullRefresh -or $Ruins2x2 -or $RuinsNearby -or $RuinsNearbyTrace -or -not $SkipOptionalMonsterDiagnostics)){throw '3704 requires the full 5x5 parent without nearby experiments or optional diagnostics'}
if($RuinsNearbyTrace -and -not $RuinsNearby){throw 'Nearby access-violation trace requires the 3698 experiment parent'}
if($RuinsNearby -and (-not $RuinsCullRefresh -or $Ruins2x2 -or -not $SkipOptionalMonsterDiagnostics)){throw 'Nearby experiment requires the reviewed full 5x5 parent without optional diagnostics'}
if ($Ruins2x2 -and -not $RuinsCullRefresh) { throw '2x2 comparison requires the reviewed refreshed parent' }
if ($RuinsCullRefresh -and (-not $RuinsDistanceCull -or -not $RuinsNav512)) {
    throw 'Native cull refresh requires the reviewed distance-volume and navigation candidate'
}
if ($RuinsDistanceCull -and -not $RuinsNavBounds) {
    throw 'Native distance culling requires the accepted expanded navigation host'
}
if ($RuinsNavBounds -and (-not $RuinsSky -or -not $RuinsNav512)) {
    throw 'Expanded navigation bounds require the reviewed Ruins sky and 3690 candidate'
}
if (@($BoneNames03, $NativeBind01, $NativeFacing01, $NativeSword02, $DeepSeekAllVariants).Where({ $_ }).Count -gt 1) {
    throw 'Select one ArmFit overlay candidate'
}
if (($ColorFrontVariants -or $ColorFrontBindFix) -and ($ClaudeGameFacing -or $GptGameFacing)) {
    throw 'Select one Claude/GPT overlay version per monster'
}
if ($ColorFrontVariants -and $ColorFrontBindFix) {
    throw 'Select one ColorFront candidate'
}
if ($NoMonsterModels -and @($BoneNames03, $NativeBind01, $NativeFacing01, $NativeSword02, $DeepSeekAllVariants, $ClaudeGameFacing, $GptGameFacing, $ColorFrontVariants, $ColorFrontBindFix).Where({ $_ }).Count) {
    throw 'NoMonsterModels cannot be combined with a monster model overlay candidate'
}
$candidate = if ($NoMonsterModels) {
    'NoMonsterModels'
} elseif ($DeepSeekAllVariants) {
    'ArmFitFootmanOverlay-AllVariants'
} elseif ($NativeSword02) {
    'ArmFitFootmanOverlay-NativeSword02'
} elseif ($NativeFacing01) {
    'ArmFitFootmanOverlay-NativeFacing01'
} elseif ($NativeBind01) {
    'ArmFitFootmanOverlay-NativeBind01'
} elseif ($BoneNames03) {
    'ArmFitFootmanOverlay-BoneNames03'
} else {
    'ArmFitFootmanOverlay'
}
$source = if ($NoMonsterModels) { $null } else { Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') "../research/deepseek-model-branch/$candidate" }
$client = Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client'
$paks = Join-Path $client 'DungeonCrawler/Content/Paks'
if ($MapStashJeweler3704) {
    . (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'JewelerFeatureCandidate.ps1')
    $jewelerFeature = Get-DndJewelerFeature
    Assert-DndAffixReworkMaterialsAbsent
    foreach ($extension in 'ucas','pak','utoc') {
        if (Test-Path -LiteralPath (Join-Path $paks "pakchunk3703-Windows_0_P.$extension")) { throw 'Prior crystal overlay must be restored first' }
        if (Test-Path -LiteralPath (Join-Path $paks "pakchunk3708-Windows_0_P.$extension")) { throw 'Prior Goldsmith overlay must be restored first' }
    }
    if (Test-Path -LiteralPath (Join-Path $client 'DungeonCrawler/Config/Tags/DndAffixCrystal.ini')) { throw 'Prior crystal tag must be restored first' }
}
if ($NoMonsterModels -or $ColorFrontVariants -or $ColorFrontBindFix -or $DeepSeekAllVariants) {
    $conflicting = @(Get-ChildItem -LiteralPath $paks -File | Where-Object {
        $_.Name -match '^pakchunk(3649|3652|3653|3672|3673|3681|3682|3683|3684|3685)-Windows(?:_\d+)?_P\.(pak|utoc|ucas)$'
    })
    if ($conflicting.Count) { throw "Existing monster overlay requires ownership review: $($conflicting.Name -join ', ')" }
}
$launcher = Join-Path $PSScriptRoot 'Start-TwoModuleObservation3744.ps1'
$launchOptions = @{
    RepeatRounds = $true
    FollowSelection = $true
    NativeMonsterClasses = $true
    ExpandedMonsters = $true
    BathRoom = $true
    MummyAsyncInitialization = $true
    MummyAsyncVersion = 3661
    SelectedCharacterName = $SelectedCharacterName
    RuinsSky = $RuinsSky
    HighRollerMonsters = $HighRollerMonsters
    Ruins3x3 = $Ruins3x3
    Ruins5x5 = $Ruins5x5
    RuinsMonster512 = $RuinsMonster512
    RuinsNav512 = $RuinsNav512
    RuinsCullRefresh = $RuinsCullRefresh
    Ruins2x2 = $Ruins2x2
    RuinsNearby = $RuinsNearby
    RuinsNearbyTrace = $RuinsNearbyTrace
    SkipOptionalMonsterDiagnostics = $SkipOptionalMonsterDiagnostics
    MapStashJeweler3704 = $MapStashJeweler3704
    HighRollerLoot = $HighRollerLoot
}
$overlays = @(
    if ($MapStashJeweler3704) {
        @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'jeweler-socket-transaction-3710/overlay'); SourceStem = 'pakchunk3709-Windows_0_P'; TargetStem = 'pakchunk3709-Windows_0_P' }
    }
    if (-not $NoMonsterModels) {
        if ($DeepSeekAllVariants) {
            @{ Directory = $source; SourceStem = 'pakchunk3683-Windows_1_P'; TargetStem = 'pakchunk3683-Windows_1_P' }
        } else {
            @{ Directory = $source; SourceStem = 'pakchunk3649-Windows_P'; TargetStem = 'pakchunk3649-Windows_1_P' }
        }
    }
    if ($ColorFrontVariants) {
        @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') '../research/claude-model-branch/ColorFrontVariantsOverlay'); SourceStem = 'pakchunk3681-Windows_1_P'; TargetStem = 'pakchunk3681-Windows_1_P' }
        @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') '../research/gpt-model-branch/ColorFrontVariantsOverlay'); SourceStem = 'pakchunk3682-Windows_1_P'; TargetStem = 'pakchunk3682-Windows_1_P' }
    }
    if ($ColorFrontBindFix) {
        @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') '../research/claude-model-branch/ColorFrontBindFixOverlay'); SourceStem = 'pakchunk3684-Windows_1_P'; TargetStem = 'pakchunk3684-Windows_1_P' }
        @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') '../research/gpt-model-branch/ColorFrontBindFixOverlay'); SourceStem = 'pakchunk3685-Windows_1_P'; TargetStem = 'pakchunk3685-Windows_1_P' }
    }
    if ($HideTutorialComplete) {
        @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'tutorial-complete-hidden-20261108'); SourceStem = 'pakchunk3671-Windows_1_P'; TargetStem = 'pakchunk3671-Windows_1_P' }
    }
    if ($ClaudeGameFacing) {
        @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') '../research/claude-model-branch/GameFacingMonsterOverlay'); SourceStem = 'pakchunk3672-Windows_1_P'; TargetStem = 'pakchunk3672-Windows_1_P' }
    }
    if ($GptGameFacing) {
        @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') '../research/gpt-model-branch/GameFacingMonsterOverlay'); SourceStem = 'pakchunk3673-Windows_1_P'; TargetStem = 'pakchunk3673-Windows_1_P' }
    }
)
if ($RuinsSky) {
    if ($RuinsDistanceCull) {
        $overlays += @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'ruins-cull-distance-host-3692'); SourceStem = 'pakchunk3692-Windows_2_P'; TargetStem = 'pakchunk3692-Windows_2_P' }
    } elseif ($RuinsNavBounds) {
        $overlays += @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'ruins-nav-bounds-host-3691'); SourceStem = 'pakchunk3691-Windows_2_P'; TargetStem = 'pakchunk3691-Windows_2_P' }
    } else {
        $overlays += @{ Directory = (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'ruins-sky-host-3680'); SourceStem = 'pakchunk3680-Windows_2_P'; TargetStem = 'pakchunk3680-Windows_2_P' }
    }
}
$files = foreach ($overlay in $overlays) {
    $manifest = Get-Content -LiteralPath (Join-Path $overlay.Directory 'checkpoint-hashes.json') -Raw | ConvertFrom-Json
    foreach ($extension in 'ucas','pak','utoc') {
        $sourceName = "$($overlay.SourceStem).$extension"
        $targetName = "$($overlay.TargetStem).$extension"
        $inputPath = Join-Path $overlay.Directory $sourceName
        $targetPath = Join-Path $paks $targetName
        $expected = @($manifest | Where-Object { $_.File -eq $sourceName })
        $actual = (Get-FileHash -LiteralPath $inputPath).Hash
        if ($expected.Count -ne 1 -or $actual -ne $expected[0].Hash) { throw "Source hash mismatch: $sourceName" }
        foreach ($name in ($sourceName,$targetName | Select-Object -Unique)) {
            $possibleTarget = Join-Path $paks $name
            if (Test-Path -LiteralPath $possibleTarget) { throw "Existing overlay requires ownership review: $possibleTarget" }
        }
        [pscustomobject]@{ SourceName = $sourceName; TargetName = $targetName; Source = $inputPath; Target = $targetPath; SHA256 = $actual }
    }
}
if ($MapStashJeweler3704 -and $jewelerFeature.version -in 3711,3712) {
    $files = @($files) + @(Get-DndAffixReworkMaterialFiles $jewelerFeature)
}
$preflight = & $launcher @launchOptions -CheckOnly
$receipt = [ordered]@{ Files = $files; LauncherPreflight = $preflight; CandidateVersion = 3661; OverlayCandidate = $candidate; NoMonsterModels = [bool]$NoMonsterModels; HighRollerLoot = [bool]$HighRollerLoot; HideTutorialComplete = [bool]$HideTutorialComplete; ClaudeGameFacing = [bool]$ClaudeGameFacing; GptGameFacing = [bool]$GptGameFacing; RuinsSky = [bool]$RuinsSky }
$receipt.DeepSeekAllVariants = [bool]$DeepSeekAllVariants
$receipt.ColorFrontVariants = [bool]$ColorFrontVariants
$receipt.ColorFrontBindFix = [bool]$ColorFrontBindFix
$receipt.HighRollerMonsters = [bool]$HighRollerMonsters
$receipt.Ruins3x3 = [bool]$Ruins3x3
$receipt.Ruins5x5 = [bool]$Ruins5x5
$receipt.RuinsMonster512 = [bool]$RuinsMonster512
$receipt.RuinsNav512 = [bool]$RuinsNav512
$receipt.RuinsNavBounds = [bool]$RuinsNavBounds
$receipt.RuinsDistanceCull = [bool]$RuinsDistanceCull
$receipt.RuinsCullRefresh = [bool]$RuinsCullRefresh
$receipt.MapStashJeweler3704 = [bool]$MapStashJeweler3704
$receipt.Ruins2x2 = [bool]$Ruins2x2
$receipt.RuinsNearby = [bool]$RuinsNearby
$receipt.RuinsNearbyTrace = [bool]$RuinsNearbyTrace
if (-not $Run) {
    $receipt | ConvertTo-Json -Depth 5
    return
}

$identity = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $identity.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Administrator context required by the existing isolated launcher'
}
$session = Join-Path $PSScriptRoot ('runs/ArmFitFootman3649-' + [datetime]::UtcNow.ToString('yyyyMMdd-HHmmssfff'))
$null = New-Item -ItemType Directory -Path $session
$receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $session 'deployment-plan.json') -Encoding utf8
$created = [Collections.Generic.List[object]]::new()
$createdDirectories = [Collections.Generic.List[string]]::new()
$verified = [Collections.Generic.HashSet[string]]::new()
$mutex = [Threading.Mutex]::new($false, 'Local\DND-Manual-Game-Launcher')
$held = $false
$runError = $null
$cleanupErrors = [Collections.Generic.List[string]]::new()
$clientPrefix = [IO.Path]::GetFullPath($client) + '\'
Start-Transcript -LiteralPath (Join-Path $session 'controller.log') | Out-Null
try {
    try { $held = $mutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $held = $true }
    if (-not $held) { throw 'Another DND controller is active' }
    $null = & $launcher @launchOptions -CheckOnly
    if ($MapStashJeweler3704 -and $jewelerFeature.version -in 3711,3712) {
        foreach ($relative in 'DungeonCrawler/Config', 'DungeonCrawler/Config/Tags') {
            $directory = Join-Path $client $relative
            if (-not (Test-Path -LiteralPath $directory)) {
                $null = New-Item -ItemType Directory -Path $directory
                $createdDirectories.Add($directory)
            }
            $node = Get-Item -LiteralPath $directory -Force
            if (-not $node.PSIsContainer -or ($node.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "Unreviewed config directory: $directory"
            }
        }
    }
    foreach ($file in $files) {
        $inputStream = [IO.File]::OpenRead($file.Source)
        try {
            $outputStream = [IO.File]::Open($file.Target, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
            try {
                $created.Add($file)
                $inputStream.CopyTo($outputStream)
            } finally {
                $outputStream.Dispose()
            }
        } finally {
            $inputStream.Dispose()
        }
        if ((Get-FileHash -LiteralPath $file.Target).Hash -ne $file.SHA256) {
            throw "Staged overlay hash mismatch: $($file.TargetName)"
        }
        $null = $verified.Add($file.Target)
    }
    & $launcher @launchOptions
} catch {
    $runError = $_ | Out-String
    throw
} finally {
    try {
        $live = if ($created.Count) {
            Get-CimInstance Win32_Process | Where-Object {
                ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($clientPrefix, [StringComparison]::OrdinalIgnoreCase)) -or
                (-not $_.ExecutablePath -and $_.Name -match '^(DungeonCrawler.*|Tavern)\.exe$')
            }
        }
        if ($live) { throw 'Client may still be running. Overlay cleanup deferred pending ownership review.' }
        foreach ($file in $created) {
            try {
                if ($verified.Contains($file.Target) -and (Get-FileHash -LiteralPath $file.Target).Hash -ne $file.SHA256) {
                    throw "Staged overlay hash changed: $($file.TargetName)"
                }
                Remove-Item -LiteralPath $file.Target
            }
            catch { $cleanupErrors.Add(($_ | Out-String)) }
        }
        for ($index = $createdDirectories.Count - 1; $index -ge 0; $index--) {
            $directory = $createdDirectories[$index]
            if ((Test-Path -LiteralPath $directory -PathType Container) -and
                -not @(Get-ChildItem -LiteralPath $directory -Force).Count) {
                Remove-Item -LiteralPath $directory
            }
        }
    } catch {
        $cleanupErrors.Add(($_ | Out-String))
    } finally {
        if ($held) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
        $remaining = @($created | Where-Object { Test-Path -LiteralPath $_.Target } | ForEach-Object Target)
        [ordered]@{ FinishedUtc = [datetime]::UtcNow.ToString('o'); Error = $runError; CleanupErrors = $cleanupErrors.ToArray(); RemainingTargets = $remaining } |
            ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $session 'cleanup.json') -Encoding utf8
        Stop-Transcript | Out-Null
    }
    if ($cleanupErrors.Count -or $remaining.Count) { throw "Overlay cleanup requires review: $session" }
}
