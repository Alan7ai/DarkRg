param(
    [Parameter(Mandatory)][string]$Fixture,
    [Parameter(Mandatory)][string]$GeneratedWatcher,
    [Parameter(Mandatory)][string]$FixtureNode
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Watch-CourierJournal3744.ps1')
$case = Get-Content -LiteralPath $Fixture -Raw | ConvertFrom-Json -DateKind String
$courierBackendPort = $case.port
$headers = @{'x-dnd-inventory-control' = $case.token}
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($GeneratedWatcher, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw ('Candidate controller syntax: ' + $errors[0].Message) }
$gate = $ast.Extent.Text.IndexOf('Update-DndCourierJournal3744 -BeforeExtraction')
$extract = $ast.Extent.Text.IndexOf('$receipt=Post $op $request')
if ($gate -lt 0 -or $extract -lt $gate) { throw 'Candidate extraction does not wait for the courier handoff' }
$postFunctions = @($ast.FindAll({
    param($element)
    $element -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $element.Name -ceq 'Post'
}, $true))
if ($postFunctions.Count -ne 2 -or $postFunctions[0].Extent.Text -cne $postFunctions[1].Extent.Text) {
    throw 'Candidate startup and resume must use the same inventory transport'
}
. ([scriptblock]::Create($postFunctions[0].Extent.Text))

$prepared = $case.entry
$parameters = @{SaveDirectory = $case.saveDirectory; NodePath = $FixtureNode; GameLog = $case.gameLog;
    RoundDirectory = $case.roundDirectory; ExpectedRound = $prepared}

function Publish-TestSave([int]$Visit, [object]$Snapshot) {
    $destination = Join-Path $case.saveDirectory $courierFiles3744[$Visit - 1]
    Copy-Item -LiteralPath $Snapshot.source -Destination $destination -Force
    [IO.File]::SetLastWriteTimeUtc($destination, ([datetimeoffset]$Snapshot.mtime).UtcDateTime)
}

Publish-TestSave 1 $case.staleBeforeStart
Initialize-DndCourierJournal3744 -SaveDirectory $case.saveDirectory
Publish-TestSave 1 $case.staleTouched
Publish-TestSave 2 $case.staleByDate
if (-not (Update-DndCourierJournal3744 @parameters -BeforeExtraction)) { throw 'Prior round data blocked extraction' }
if (Test-Path -LiteralPath (Join-Path $case.roundDirectory 'courier-visit-1-receipt.json')) {
    throw 'An older journal was attached to the current match'
}

if ($case.room1) {
    Publish-TestSave 1 $case.room1
    $oldSeal = Join-Path $case.saveDirectory 'DNDCourierSeal3744Visit1.sav'
    $priorHash = (Get-FileHash -LiteralPath $oldSeal).Hash
    if (Update-DndCourierJournal3744 @parameters -BeforeExtraction) { throw 'A prior plan released the first room' }
    $status=Get-Content -LiteralPath (Join-Path $case.roundDirectory 'courier-visit-1-status.json') -Raw | ConvertFrom-Json
    if ($status.Error -cnotmatch 'active round plan' -or (Get-FileHash -LiteralPath $oldSeal).Hash -cne $priorHash -or
        (Test-Path -LiteralPath (Join-Path $case.roundDirectory 'courier-visit-1-receipt.json'))) {
        throw 'A stale plan accepted a journal or altered the prior receipt'
    }
    Copy-Item -LiteralPath $case.currentPlan -Destination $case.plan -Force
    if (-not (Update-DndCourierJournal3744 @parameters -BeforeExtraction)) { throw 'Room 1 did not seal through HTTP' }
    Publish-TestSave 2 $case.room2Arrival
    if (Update-DndCourierJournal3744 @parameters -BeforeExtraction) { throw 'Room 2 arrival allowed premature extraction' }
    Publish-TestSave 2 $case.room2
    $secondSeal = Join-Path $case.saveDirectory 'DNDCourierSeal3744Visit2.sav'
    $null = New-Item -ItemType Directory -Path $secondSeal
    if (Update-DndCourierJournal3744 @parameters -BeforeExtraction) { throw 'Failed seal write allowed extraction' }
    $accepted = Join-Path $case.roundDirectory 'courier-visit-2-journal.sav'
    $pending = Join-Path $case.roundDirectory 'courier-visit-2-pending.sav'
    $terminalHash = (Get-FileHash -LiteralPath $case.room2.source).Hash
    if ((Get-FileHash -LiteralPath $accepted).Hash -cne (Get-FileHash -LiteralPath $case.room2Arrival.source).Hash -or
        (Get-FileHash -LiteralPath $pending).Hash -cne $terminalHash) { throw 'Lost committed arrival or pending terminal journal' }
    # Restart the observer with only the previous arrival in the live slot.
    # The service has already committed the terminal journal and must replay it once.
    $courierVisitRounds3744 = @{}
    $courierLastObserved3744 = @{}
    Publish-TestSave 2 $case.room2Arrival
    [IO.Directory]::Delete($secondSeal)
    if (-not (Update-DndCourierJournal3744 @parameters -BeforeExtraction)) { throw 'Room 2 did not seal through HTTP' }
    Publish-TestSave 2 $case.room1
    if (-not (Update-DndCourierJournal3744 @parameters -BeforeExtraction)) { throw 'Wrong visit displaced a committed seal' }
    Publish-TestSave 2 $case.room2Arrival
    if (-not (Update-DndCourierJournal3744 @parameters -BeforeExtraction) -or
        (Get-FileHash -LiteralPath $accepted).Hash -cne $terminalHash -or [IO.File]::Exists($pending)) {
        throw 'A late arrival invalidated the terminal HTTP receipt'
    }
}

$receipt = Post 'extract' $case.final
$receipt | ConvertTo-Json -Depth 40 -Compress
