[CmdletBinding(DefaultParameterSetName = 'Check')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Run')][switch]$Run,
    [Parameter(ParameterSetName = 'Check')][switch]$CheckOnly,
    [switch]$MonsterModels,
    [switch]$NormalLoot
)
$ErrorActionPreference = 'Stop'
$entry = Join-Path $PSScriptRoot 'Test-CraftStones3744.ps1'
$previous = $env:DND_LOCAL_HIGHROLLER_ENTRY_3713
try {
    $env:DND_LOCAL_HIGHROLLER_ENTRY_3713 = '1'
    if ($Run) { & $entry -Run -MonsterModels:$MonsterModels -NormalLoot:$NormalLoot } else { & $entry -CheckOnly -MonsterModels:$MonsterModels -NormalLoot:$NormalLoot }
} finally {
    $env:DND_LOCAL_HIGHROLLER_ENTRY_3713 = $previous
}
