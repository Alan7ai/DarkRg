param([string]$Directory, [string]$Nonce, [int]$MinimumGeneration, [string]$PlayedMatch)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../../../framework/server/candidate-controller-3744/Wait-StartedRound3744.ps1')
$played = Get-Content -LiteralPath $PlayedMatch -Raw | ConvertFrom-Json -DateKind String
$prepared = Read-DndStartedRound3744 $Directory $played.binding ([uint64]$Nonce) $MinimumGeneration $played.accountId
ConvertTo-Json -InputObject $prepared -Depth 30 -Compress
