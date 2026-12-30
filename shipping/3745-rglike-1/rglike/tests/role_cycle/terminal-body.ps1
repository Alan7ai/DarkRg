param([Parameter(Mandatory)][string]$FixturePath)

$ErrorActionPreference = 'Stop'
Import-Module Microsoft.PowerShell.Utility
$fixture = Get-Content -LiteralPath $FixturePath -Raw | ConvertFrom-Json -DateKind String
$project = $fixture.project
$node = $fixture.node
$session = $fixture.session
$roundDirectory = $fixture.round
$courierSaveDirectory3744 = $fixture.saveDirectory
$firewallRun = $fixture.logDirectory
$preparedPath = $fixture.preparedPath
$prepared = Get-Content -LiteralPath $preparedPath -Raw | ConvertFrom-Json -DateKind String
$statusPath = Join-Path $session 'inventory-controller-status.json'
$cfg = [pscustomobject]@{layoutInputEnabled=$true; binding=$prepared.binding}
$entry = Get-Content -LiteralPath (Join-Path $roundDirectory 'entry-request.json') -Raw | ConvertFrom-Json -DateKind String
$entryCapturedAt = ([datetimeoffset]$entry.capture.capturedAt).UtcDateTime
$nativeNonce = [uint64]$fixture.nativeNonce
$entryDone = $sourceAdopted = $startOnClick = $RepeatRounds = $MapStashJeweler3704 = $true
$NativeMonsterClasses = $finalDone = $false
$resumeMutex = $null
$ops = [Collections.Generic.List[string]]::new()
$script:snapshotReads = 0
$controller = Join-Path $project 'framework/server/candidate-controller-3744'
$abandonReader3745 = Join-Path $controller 'Read-Abandon3745.cjs'

. (Join-Path $project 'framework/server/Watch-Death3744.ps1')
. (Join-Path $project 'rglike/controller/Watch-RglikeSettlement3745.ps1')
. (Join-Path $controller 'Save-Floor3744TransitEvidence.ps1')

function Post($Operation, $Request) {
    $ops.Add($Operation)
    [Console]::WriteLine((@{operation=$Operation; body=$Request} | ConvertTo-Json -Depth 45 -Compress))
    $reply = [Console]::ReadLine() | ConvertFrom-Json -DateKind String
    if ($null -eq $reply) { throw 'Fixture closed its response stream' }
    if ($reply.ok) { return $reply.value }
    $response = [Net.Http.HttpResponseMessage]::new([Net.HttpStatusCode]$reply.status)
    $exception = [Microsoft.PowerShell.Commands.HttpResponseException]::new('Synthetic transport: staged backend rejection', $response)
    $errorRecord = [Management.Automation.ErrorRecord]::new($exception, 'FixtureResponse', [Management.Automation.ErrorCategory]::InvalidOperation, $null)
    $errorRecord.ErrorDetails = [Management.Automation.ErrorDetails]::new((@{error=$reply.error} | ConvertTo-Json -Compress))
    throw $errorRecord
}
function Read-FixtureSnapshot {
    ++$script:snapshotReads
    if ($fixture.deathDuringFinal -and $script:snapshotReads -eq 1) {
        Copy-Item -LiteralPath $fixture.deathDuringFinal -Destination (Join-Path $courierSaveDirectory3744 'DNDDeath3744.sav')
    }
    return $fixture.snapshot
}
function Deny-FixtureInitialization { throw 'Fixture begins after verified entry' }
function Wait-DndStartedRound3744 {
    # The fixture ends when the real body is ready to wait for the next click.
    return $null
}
function Get-Process {
    return @{StartTime=([datetimeoffset]$prepared.binding.clientStartUtc).UtcDateTime}
}
function Start-Process { throw 'Client process creation is outside this fixture' }
function Invoke-WebRequest { throw 'HTTP transport is outside this fixture' }

$tokens=$errors=$null
$source = Join-Path $controller 'Watch-TwoModuleObservation3744-3724.ps1'
$ast = [Management.Automation.Language.Parser]::ParseFile($source,[ref]$tokens,[ref]$errors)
if ($errors) { throw ($errors | Out-String) }
foreach ($name in 'Save-Once','Save-State','Test-DndAbandonFinalEmpty3745','Read-DndAbandon3745',
    'Post-DndAbandonControl3745','Complete-DndAbandon3745') {
    $definition = $ast.Find({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -ceq $name}, $true)
    if (-not $definition) { throw "Missing candidate function $name" }
    . ([scriptblock]::Create($definition.Extent.Text))
}
$marker = $ast.Find({param($n) $n -is [Management.Automation.Language.AssignmentStatementAst] -and
    $n.Extent.Text -ceq '$rglikeRound3745=$prepared.roundMode -ceq ''rglike'''}, $true)
if (-not $marker -or $marker.Parent.Parent -isnot [Management.Automation.Language.WhileStatementAst]) {
    throw 'Cannot locate post-entry candidate polling body'
}
$statements = $marker.Parent.Statements
$index = $statements.IndexOf($marker)
$body = ($statements[$index..($statements.Count-1)] | ForEach-Object {$_.Extent.Text}) -join "`n"
$snapshotCall = '[TutorialSnapshotReader3035]::ReadSnapshot($owned.ProcessId,$ticks,$nativeNonce,'
foreach ($phase in '$entryDone','$true') {
    $call = $snapshotCall + $phase + ')'
    if (-not $body.Contains($call)) { throw "Cannot replace candidate snapshot observation for $phase" }
    $body = $body.Replace($call, '(Read-FixtureSnapshot)')
}
$initialization = '[TutorialSnapshotReader3035]::ReadInitialization3044($owned.ProcessId,$ticks,$nativeNonce)'
$body = $body.Replace($initialization, '(Deny-FixtureInitialization)')
$sword = '[TutorialSnapshotReader3035]::ReadSwordNativeInit3194($owned.ProcessId,$ticks)'
$body = $body.Replace($sword, '(Deny-FixtureInitialization)')
if ($body.Contains('[TutorialSnapshotReader3035]')) { throw 'Unreplaced live observation in fixture' }

# The status writer can itself fail and has its own nested try/catch. Bind to
# the handler surrounding the polling loop, independent of whitespace or nesting.
$owner = $marker.Parent
while ($owner -and !($owner -is [Management.Automation.Language.TryStatementAst] -and $owner.Finally)) {
    $owner = $owner.Parent
}
if (!$owner -or $owner.CatchClauses.Count -ne 1) { throw 'Cannot locate candidate outer failure handler' }
$catch = $owner.CatchClauses[0]
$reports = @($catch.FindAll({param($n)
    $n -is [Management.Automation.Language.CommandAst] -and $n.GetCommandName() -ceq 'Save-State' -and
    $n.CommandElements[1].Value -ceq 'stopped_no_further_writes'
}, $true))
if ($reports.Count -ne 1) { throw 'Candidate outer failure handler no longer publishes its stopped state' }
$finally = $catch.Parent.Finally.Extent.Text
# Enclose the verbatim candidate statements in a bounded fixture loop. Scope
# the invocation so the candidate's normal 'return' only ends the polling body.
$driver = 'try {for ($pulse=0; $pulse -lt 4; $pulse++) {' + "`n" + $body +
    "`n} throw 'Fixture polling limit exceeded' } " + $catch.Extent.Text + ' finally ' + $finally
try {
    & ([scriptblock]::Create($driver))
    $failure = $null
} catch {
    $failure = if ($_.ErrorDetails.Message) { $_.ErrorDetails.Message } else { $_.Exception.Message }
}
[Console]::WriteLine((@{report=@{failure=$failure; ops=$ops; snapshotReads=$script:snapshotReads}} | ConvertTo-Json -Depth 12 -Compress))
