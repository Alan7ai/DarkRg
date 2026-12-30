[CmdletBinding(DefaultParameterSetName = 'Check')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Run')][switch]$Run,
    [Parameter(ParameterSetName = 'Check')][switch]$CheckOnly,
    [switch]$MonsterModels,
    [switch]$NormalLoot
)
$ErrorActionPreference = 'Stop'
$entry = Join-Path $PSScriptRoot 'Test-AffixRework3744.ps1'
if ($Run) { & $entry -CraftStones3712 -Run -MonsterModels:$MonsterModels -NormalLoot:$NormalLoot } else { & $entry -CraftStones3712 -CheckOnly -MonsterModels:$MonsterModels -NormalLoot:$NormalLoot }
