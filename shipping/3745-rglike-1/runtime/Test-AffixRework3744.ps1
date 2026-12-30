[CmdletBinding(DefaultParameterSetName = 'Check')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Run')][switch]$Run,
    [Parameter(ParameterSetName = 'Check')][switch]$CheckOnly,
    [switch]$CraftStones3712,
    [switch]$MonsterModels,
    [switch]$NormalLoot
)
$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$launcher = Join-Path $PSScriptRoot 'Test-ArmFitFootmanOverlay3744.ps1'
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'JewelerFeatureCandidate.ps1')

$overrides = @{
    DND_LOCAL_AFFIX_REWORK_3711 = '1'
    DND_LOCAL_CRAFT_STONES_3712 = if ($CraftStones3712) { '1' } else { $null }
    DND_LOCAL_JEWELER_3702 = '0'
    DND_RUINS_STAT_UNIT_3697 = $null
}
$previous = @{}
try {
    foreach ($name in $overrides.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $overrides[$name], 'Process')
    }
    $manifest = Get-DndJewelerFeature
    foreach ($file in $manifest.files) {
        $path = Join-Path $env:DND_SOURCE_ROOT $file.path
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $file.sha256) {
            throw "$($manifest.version) source changed since freeze: $($file.path)"
        }
    }
    $options = @{
        SelectedCharacterName = $true
        HideTutorialComplete = $true
        RuinsSky = $true
        HighRollerMonsters = $true
        Ruins5x5 = $true
        RuinsMonster512 = $true
        RuinsNav512 = $true
        RuinsNavBounds = $true
        RuinsDistanceCull = $true
        RuinsCullRefresh = $true
        SkipOptionalMonsterDiagnostics = $true
        MapStashJeweler3704 = $true
    }
    if ($MonsterModels) {
        $options.DeepSeekAllVariants = $true
        $options.ColorFrontBindFix = $true
    } else {
        $options.NoMonsterModels = $true
    }
    $options.HighRollerLoot = -not $NormalLoot
    if ($Run) { & $launcher @options -Run } else { & $launcher @options }
} finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
}
