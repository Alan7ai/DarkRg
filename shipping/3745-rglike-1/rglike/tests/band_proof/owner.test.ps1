$ErrorActionPreference = 'Stop'

$source = Join-Path $PSScriptRoot '../../../runtime/Watch-CryptMonsterRegistry3744.ps1'
if (-not (Test-Path -LiteralPath $source)) {
    $source = Join-Path $PSScriptRoot '../../../../../candidates/3745-rglike-1/runtime/Watch-CryptMonsterRegistry3744.ps1'
}
$tokens = $parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($source, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw "Invalid monitor script $parseErrors" }
$owner = @($ast.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -ceq 'Test-DndGradeOwner3745'
}, $false))
if ($owner.Count -ne 1) { throw 'Expected exactly one production grade ownership function' }
. ([scriptblock]::Create($owner[0].Extent.Text))

$matchA = 'f005ba11-a000-4a00-a000-000000000001'
$matchB = 'f005ba11-b000-4b00-b000-000000000002'
$keyA = 'ae05ccaaa77bc268e03a52fcde0e6134'
$keyB = '60dcf244532fed45c5524fde890579ac'
$roundA = @{matchId = $matchA; sourceGeneration = 17; roundMode = 'rglike'}
$roundB = @{matchId = $matchB; sourceGeneration = 18; roundMode = 'ordinary'}
$entryA = @{MatchId = $matchA}
$entryB = @{MatchId = $matchB}
$frameA = @{round = 17; grades = @{generation = 17; matchKey = $keyA}}
$frameB = @{round = 18; grades = @{generation = 18; matchKey = $keyB}}

$script:checks = 0
function Assert-Owner([string]$Case, [bool]$Expected, $Frame, $Entry, $Round) {
    $actual = Test-DndGradeOwner3745 $Frame $Entry $Round
    if ($actual -isnot [bool] -or $actual -ne $Expected) {
        throw "$Case expected $Expected, got $actual"
    }
    $script:checks++
}

Assert-Owner 'Roguelike prepared A owns its frame' $true $frameA $entryA $roundA
Assert-Owner 'Ordinary prepared B owns its frame' $true $frameB $entryB $roundB
Assert-Owner 'Missing native grades' $false @{round = 17} $entryA $roundA
Assert-Owner 'Missing prepared generation' $false $frameA $entryA @{matchId = $matchA}
Assert-Owner 'Missing entry match' $false $frameA @{} $roundA
Assert-Owner 'Entry cannot label a different prepared match' $false $frameA $entryB $roundA
Assert-Owner 'Entry match comparison is case-sensitive' $false $frameA @{MatchId = $matchA.ToUpperInvariant()} $roundA
Assert-Owner 'Native round generation mismatch' $false @{round = 18; grades = $frameA.grades} $entryA $roundA
Assert-Owner 'Grade generation mismatch' $false @{round = 17; grades = @{generation = 18; matchKey = $keyA}} $entryA $roundA
Assert-Owner 'Native match key belongs to another round' $false @{round = 17; grades = @{generation = 17; matchKey = $keyB}} $entryA $roundA
Assert-Owner 'Native match key must match all bytes' $false @{round = 17; grades = @{generation = 17; matchKey = $keyA.Substring(0, 31)}} $entryA $roundA
Assert-Owner 'Native match key comparison is case-sensitive' $false @{round = 17; grades = @{generation = 17; matchKey = $keyA.ToUpperInvariant()}} $entryA $roundA

# Interleave stale and current samples in both directions. Simulate the archive
# attachment decision in memory while exercising the production owner function.
$arrivals = @($frameB, $frameA, $frameA, $frameB, $frameA)
foreach ($case in @(
    @{entry = $entryA; round = $roundA; expected = 3},
    @{entry = $entryB; round = $roundB; expected = 2}
)) {
    $accepted = @($arrivals | Where-Object { Test-DndGradeOwner3745 $_ $case.entry $case.round })
    if ($accepted.Count -ne $case.expected) { throw 'Interleaved rounds were not isolated' }
    $script:checks++
}

Write-Output "Production catalog ownership: $script:checks cases passed"
