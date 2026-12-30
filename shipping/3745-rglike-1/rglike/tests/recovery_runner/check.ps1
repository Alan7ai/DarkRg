# Inspect launchers without invoking them. Evaluate only the watcher writers
# and the in-memory ConvertFrom-Json pipeline against temporary fixtures.
#Requires -Version 7.5
using namespace System.Management.Automation.Language
$ErrorActionPreference = 'Stop'

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))

function Assert-True([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Read-Source([string]$Relative) {
    $tokens = $null
    $errors = $null
    $tree = [Parser]::ParseFile((Join-Path $root $Relative), [ref]$tokens, [ref]$errors)
    Assert-True ($errors.Count -eq 0) "Source has parse errors: $Relative. $errors"
    return $tree
}

function Find-Nodes($Root, [type]$Type, [string]$TextPattern) {
    $Root.FindAll({
        param($node)
        $Type.IsInstanceOfType($node) -and $node.Extent.Text -match $TextPattern
    }, $true)
}

function Find-One($Root, [type]$Type, [string]$TextPattern) {
    $nodes = @(Find-Nodes $Root $Type $TextPattern)
    Assert-True ($nodes.Count -eq 1) "Expected one $($Type.Name) for $TextPattern. Found $($nodes.Count)."
    return $nodes[0]
}

function Assert-Order([string]$Message, [Ast[]]$Nodes) {
    for ($index = 1; $index -lt $Nodes.Count; $index++) {
        Assert-True ($Nodes[$index - 1].Extent.EndOffset -le $Nodes[$index].Extent.StartOffset) $Message
    }
}

function Assert-GuardExit($Branch, [type]$ExitType) {
    $exit = Find-One $Branch $ExitType '.'
    Assert-True ($exit.Parent -eq $Branch -and $Branch.Statements[-1] -eq $exit) 'The guard must terminate its own branch.'
}

$supervisor = Read-Source 'backend/Restart-Floor3744Backend.ps1'
$watch = Read-Source 'framework/server/candidate-controller-3744/Watch-TwoModuleObservation3744-3724.ps1'
$observation = Read-Source 'runtime/Start-TwoModuleObservation3744.ps1'
$floor = Read-Source 'runtime/Start-Floor3744.ps1'
$client = Read-Source 'runtime/Start-LocalGame3744.ps1'
$range = Read-Source 'runtime/Test-Range3744.ps1'
$profileHold = Read-Source 'rglike/launch/Hold-Profile3745.ps1'

$check = Find-One $supervisor ([IfStatementAst]) '^if\s*\(\$CheckOnly\)'
Assert-GuardExit $check.Clauses[0].Item2 ([ReturnStatementAst])
$null = Find-One $check ([CommandAst]) '^ConvertTo-Json$'
Assert-True ($check.Extent.Text -match 'Restarted\s*=\s*\$false') 'Preflight should report an unchanged backend.'
$live = @(Find-Nodes $supervisor ([IfStatementAst]) '^if\s*\(@\(Get-Process -Name DungeonCrawler\b' |
    Sort-Object { $_.Extent.StartOffset })
Assert-True ($live.Count -eq 2) 'Require an immediate client guard and another before recovery.'
foreach ($guard in $live) { Assert-GuardExit $guard.Clauses[0].Item2 ([ThrowStatementAst]) }
$wrongRetire = Find-One $supervisor ([IfStatementAst]) '^if\s*\(\$RetireFloor3744 -and \$state\.floorCandidate -ne 3744\)'
Assert-GuardExit $wrongRetire.Clauses[0].Item2 ([ReturnStatementAst])
$owned = Find-One $supervisor ([IfStatementAst]) '^if\s*\(\$owned\)'
$command = Find-One $owned.Clauses[0].Item2 ([IfStatementAst]) '^if\s*\(\$state\.floorCandidate -ne 3744 .*\$entry\.CommandLine\.IndexOf\(\$server'
$image = Find-One $owned.Clauses[0].Item2 ([IfStatementAst]) '^if\s*\(\$owned\.ProcessName -ne ''node'' -or \$owned\.Path -ne \$expected\)'
$started = Find-One $owned.Clauses[0].Item2 ([IfStatementAst]) '^if\s*\(\[Math\]::Abs\(.*\$owned\.StartTime.*\$state\.startedAt'
$kill = Find-One $owned.Clauses[0].Item2 ([InvokeMemberExpressionAst]) '^\$owned\.Kill\('
$wait = Find-One $owned.Clauses[0].Item2 ([IfStatementAst]) '^if\s*\(-not \$owned\.WaitForExit\('
foreach ($guard in @($command, $image, $started, $wait)) {
    Assert-GuardExit $guard.Clauses[0].Item2 ([ThrowStatementAst])
}
Assert-Order 'Verify ownership before stopping the old process, then require its exit.' @($command, $image, $started, $kill, $wait)

$listeners = Find-One $supervisor ([IfStatementAst]) '^if\s*\(@\(Get-NetTCPConnection -State Listen'
foreach ($port in 18080, 18081, 18444, 18445) {
    $null = Find-One $listeners.Clauses[0].Item1 ([ConstantExpressionAst]) "^$port$"
}
$blockedRetire = Find-One $listeners.Clauses[0].Item2 ([IfStatementAst]) '^if\s*\(\$RetireFloor3744\)'
Assert-GuardExit $blockedRetire.Clauses[0].Item2 ([ReturnStatementAst])
$blockedStart = Find-One $listeners.Clauses[0].Item2 ([ThrowStatementAst]) 'Unowned'
Assert-Order 'With an unowned listener, retirement returns and startup throws before recovery.' @($blockedRetire, $blockedStart)
$resolveRecovery = Find-One $supervisor ([AssignmentStatementAst]) '^\$recovery\s*=\s*Join-Path \$root ''rglike/server/restart/recover\.cjs''$'
$recover = Find-One $supervisor ([CommandAst]) '^&\s*\$expected --no-warnings \$recovery --stopped$'
$failed = Find-One $supervisor ([IfStatementAst]) '^if\s*\(\$LASTEXITCODE -ne 0\)'
Assert-GuardExit $failed.Clauses[0].Item2 ([ThrowStatementAst])
$parseReport = Find-One $supervisor ([AssignmentStatementAst]) '^\$recoveryReport\s*=\s*\$recoveryJson\s*\|\s*ConvertFrom-Json$'
$held = Find-One $supervisor ([IfStatementAst]) '^if\s*\(\$recoveryReport\.held\)'
$null = Find-One $held ([CommandAst]) '^Write-Warning\b'
$retired = @(Find-Nodes $supervisor ([IfStatementAst]) '^if\s*\(\$RetireFloor3744\)\s*\{\s*return\s*\}$' |
    Where-Object { $_.Parent -eq $supervisor.EndBlock })
$spawn = Find-One $supervisor ([CommandAst]) '^Start-Process\b'
Assert-True ($retired.Count -eq 1) 'Expected one unconditional retirement return after recovery.'
$retired = $retired[0]
Assert-GuardExit $retired.Clauses[0].Item2 ([ReturnStatementAst])
Assert-Order 'Expected preflight, client guard, retire ownership guard, prior service exit, ports, client recheck, recovery, report, retire or new service.' @(
    $check, $live[0], $wrongRetire, $owned, $listeners, $live[1], $resolveRecovery, $recover, $failed, $parseReport, $held, $retired, $spawn
)

$outerCheck = Find-One $floor ([IfStatementAst]) '^if \(-not \(\$Run -or \$Restore\)\)'
Assert-GuardExit $outerCheck.Clauses[0].Item2 ([ReturnStatementAst])
$null = Find-One $outerCheck ([CommandAst]) '^& \$supervisor -CheckOnly$'
$lock = Find-One $floor ([InvokeMemberExpressionAst]) '^\$mutex\.WaitOne\(0\)$'
$restore = Find-One $floor ([IfStatementAst]) '^if \(\$Restore\)'
$restoreFinally = (Find-One $restore ([TryStatementAst]) '^try\s*\{\s*& \$entry -LowerFloor3744 -Restore').Finally
$null = Find-One $restoreFinally ([CommandAst]) '^& \$supervisor -RetireFloor3744$'
$run = Find-One $floor ([TryStatementAst]) '^try\s*\{\s*& \$entry -LowerFloor3744 -Run'
$retireRun = Find-One $run.Finally ([CommandAst]) '^& \$supervisor -RetireFloor3744$'
$unlock = Find-One $floor ([InvokeMemberExpressionAst]) '^\$mutex\.ReleaseMutex\(\)$'
Assert-Order 'The outer launcher owns the lock across restore, run cleanup and retirement.' @($outerCheck, $lock, $restore, $retireRun, $unlock)
foreach ($script in @($floor, $profileHold)) {
    $null = Find-One $script ([InvokeMemberExpressionAst]) '^\[Threading.Mutex\]::new\(\$false, ''Local\\DND-Manual-Game-Launcher''\)$'
}
$holdLock = Find-One $profileHold ([InvokeMemberExpressionAst]) '^\$mutex\.WaitOne\(0\)$'
$holdReady = Find-One $profileHold ([InvokeMemberExpressionAst]) '^\[Console\]::Out\.WriteLine\(''acquired''\)$'
$holdWait = Find-One $profileHold ([InvokeMemberExpressionAst]) '^\[Console\]::In\.ReadLine\(\)$'
$holdRelease = Find-One $profileHold ([InvokeMemberExpressionAst]) '^\$mutex\.ReleaseMutex\(\)$'
Assert-Order 'The standalone backend guard reports ready only after locking and holds its lock until the owner pipe closes.' @(
    $holdLock, $holdReady, $holdWait, $holdRelease
)
$startup = Find-One $client ([CommandAst]) '^& \(Join-Path \$project ''backend/Restart-Floor3744Backend\.ps1''\)'
$invokeGame = Find-One $client ([CommandAst]) '^& \(Join-Path \$PSScriptRoot ''Test-FirewallCopy3744\.ps1''\) -Run\b'
Assert-Order 'The real client entry starts the supervisor before delegating to the game entry.' @($startup, $invokeGame)
$lodRejection = Find-One $range ([IfStatementAst]) '^if\s*\([\s\S]*?\$preflight\[0\]\.MonsterLod3715\)\s*\{\s*throw'
Assert-GuardExit $lodRejection.Clauses[0].Item2 ([ThrowStatementAst])
$watchSelection = Find-One $observation ([AssignmentStatementAst]) '^\$watch=Join-Path .*\.{2}/framework/server/candidate-controller-3744.*3724\.ps1'
$watchJob = Find-One $observation ([CommandAst]) '^Start-Job .* -ArgumentList \$watch,'
$abortCleanup = Find-One $observation ([CommandAst]) '^& \$node .*Build-TutorialInventoryEnvelope3744\.cjs.* --abort '
Assert-Order 'The candidate selects the framework watcher and uses the bound cleanup helper when the watcher exits.' @($watchSelection, $watchJob, $abortCleanup)

$native = Find-One $watch ([CommandAst]) '^Save-Once \(\$name\+''-native\.json''\) \$snapshot$'
$envelope = Find-One $watch ([CommandAst]) '^& \$node .*Build-TutorialInventoryEnvelope3744\.cjs.* \$preparedPath \(Join-Path \$roundDirectory '
$nativeBranch = $native.Parent.Parent
$requestReader = Find-One $nativeBranch ([AssignmentStatementAst]) '^\$request\s*=\s*\$json\s*\|\s*ConvertFrom-Json -DateKind String$'
$dispatch = Find-One $watch ([CommandAst]) '^Complete-DndRglikeFinal3745 .* \$request$'
Assert-Order 'Persist the complete native snapshot before reading the envelope or dispatching settlement.' @($native, $envelope, $requestReader, $dispatch)

$save = Find-One $watch ([FunctionDefinitionAst]) '^function Save-Once\('
foreach ($command in @(Find-Nodes $save ([CommandAst]) '.')) {
    Assert-True ($command.GetCommandName() -in @('Join-Path', 'ConvertTo-Json')) 'Save-Once now calls an unexpected command. Review before evaluating its definition.'
}
$tempOpen = Find-One $save ([InvokeMemberExpressionAst]) '^\[IO.File\]::Open\(\$temp,\[IO.FileMode\]::CreateNew,\[IO.FileAccess\]::Write,\[IO.FileShare\]::None\)$'
$write = Find-One $save ([InvokeMemberExpressionAst]) '^\$stream\.Write\('
$flush = Find-One $save ([InvokeMemberExpressionAst]) '^\$stream\.Flush\(\$true\)$'
$dispose = Find-One $save ([InvokeMemberExpressionAst]) '^\$stream\.Dispose\(\)$'
$move = Find-One $save ([InvokeMemberExpressionAst]) '^\[IO.File\]::Move\(\$temp,\$destination\)$'
$delete = Find-One $save ([InvokeMemberExpressionAst]) '^\[IO.File\]::Delete\(\$temp\)$'
Assert-Order 'Publish from an exclusively created sibling file only after writing, flushing and closing it.' @(
    $tempOpen, $write, $flush, $dispose, $move, $delete
)
$publication = Find-One $save ([TryStatementAst]) '^try\s*\{\s*try\b'
$moveInTry = Find-One $publication.Body ([InvokeMemberExpressionAst]) '^\[IO.File\]::Move\(\$temp,\$destination\)$'
Assert-True ($moveInTry -eq $move) 'The move should be covered by a cleanup block.'
$null = Find-One $publication.Finally ([InvokeMemberExpressionAst]) '^\[IO.File\]::Delete\(\$temp\)$'
. ([scriptblock]::Create($save.Extent.Text))

$generateWatcher = @'
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {patchWatcher} = require(process.argv[1]);
const source = patchWatcher(fs.readFileSync(process.argv[2], 'utf8'));
assert.equal(patchWatcher(source), source);
process.stdout.write(source);
'@
$adapter = Join-Path $root 'rglike/controller/patch-watchers.cjs'
$statusDefinition = $null
foreach ($variant in '3715', '3724') {
    $relative = "framework/server/candidate-controller-3744/Watch-TwoModuleObservation3744-$variant.ps1"
    $generated = (& node -e $generateWatcher $adapter (Join-Path $root $relative)) -join "`n"
    Assert-True ($LASTEXITCODE -eq 0) "Could not generate watcher $variant."
    $errors = $null
    $patchedWatch = [Parser]::ParseInput($generated, [ref]$null, [ref]$errors)
    Assert-True ($errors.Count -eq 0) "Generated watcher $variant has parse errors. $errors"
    $originalSave = Find-One (Read-Source $relative) ([FunctionDefinitionAst]) '^function Save-Once\('
    $patchedSave = Find-One $patchedWatch ([FunctionDefinitionAst]) '^function Save-Once\('
    Assert-True (($originalSave.Extent.Text -replace '\r\n', "`n") -ceq $patchedSave.Extent.Text) "Status publishing changed Save-Once in watcher $variant."
    $status = Find-One $patchedWatch ([FunctionDefinitionAst]) '^function Save-State\('
    foreach ($command in @(Find-Nodes $status ([CommandAst]) '.')) {
        Assert-True ($command.GetCommandName() -in @('Join-Path', 'ConvertTo-Json', 'Start-Sleep')) 'Save-State now calls an unexpected command. Review its definition before evaluating it.'
    }
    if ($statusDefinition) {
        Assert-True ($statusDefinition -ceq $status.Extent.Text) 'The two watcher variants generated different status writers.'
    }
    $statusDefinition = $status.Extent.Text
}
. ([scriptblock]::Create($statusDefinition))
$reportStopped = Find-One $patchedWatch ([CatchClauseAst]) '^catch\{\s*try\{Save-State ''stopped_no_further_writes'''
$failedWatcher = [scriptblock]::Create("try{throw 'fixture original watcher failure'}" + $reportStopped.Extent.Text)

$roundDirectory = [IO.Directory]::CreateTempSubdirectory('dnd-recovery-').FullName
try {
    $statusPath = Join-Path $roundDirectory 'inventory-controller-status.json'
    $statusOutput = @(Save-State 'waiting_owned_client' @{ Nickname = '野蛮人' } *>&1)
    Assert-True ($statusOutput.Count -eq 0) 'Save-State polluted the success or diagnostic output.'
    $oldStatus = [IO.File]::ReadAllText($statusPath)
    $oldDocument = $oldStatus | ConvertFrom-Json -DateKind String
    Assert-True ($oldDocument.Phase -ceq 'waiting_owned_client' -and $oldDocument.Detail.Nickname -ceq '野蛮人' -and
        $oldDocument.AutomaticInput -eq $false -and ([DateTimeOffset]::Parse($oldDocument.Utc))) 'The initial status document changed its expected fields.'
    Assert-True ([IO.File]::ReadAllBytes($statusPath)[0] -eq 0x7b) 'Save-State failed to encode UTF-8 without a BOM.'

    if ($IsWindows) {
        $ready = [Threading.ManualResetEventSlim]::new($false)
        $reader = Start-ThreadJob -ArgumentList $statusPath, $roundDirectory, $ready -ScriptBlock {
            param($Path, $Directory, $Ready)
            $handle = [IO.File]::Open($Path, 'Open', 'Read', 'Read')
            try {
                $Ready.Set()
                $timer = [Diagnostics.Stopwatch]::StartNew()
                while (-not [IO.Directory]::GetFiles($Directory, '.inventory-status-pending-*').Count) {
                    if ($timer.ElapsedMilliseconds -ge 3000) { throw 'Writer did not create its sibling staging file.' }
                    Start-Sleep -Milliseconds 10
                }
                Start-Sleep -Milliseconds 150
                $streamReader = [IO.StreamReader]::new($handle)
                try { $streamReader.ReadToEnd() } finally { $streamReader.Dispose() }
            } finally { $handle.Dispose() }
        }
        try {
            Assert-True ($ready.Wait(5000)) 'Could not open the short-lived status reader.'
            Save-State 'lobby_ready' @{ Nickname = '野蛮人' }
            $observed = Receive-Job $reader -Wait
            Assert-True ($observed -ceq $oldStatus) 'A reader observed a partial or rewritten status before releasing its lock.'
        } finally {
            Remove-Job $reader -Force
            $ready.Dispose()
        }

        $locked = [IO.File]::Open($statusPath, 'Open', 'Read', 'Read')
        try {
            $beforeFailure = [Convert]::ToHexString([IO.File]::ReadAllBytes($statusPath))
            $timer = [Diagnostics.Stopwatch]::StartNew()
            $failure = $null
            try { Save-State 'unexpected_overwrite' $null }
            catch { $failure = $_.Exception.GetBaseException() }
            Assert-True ($null -ne $failure -and $failure.HResult -in (0x80070005, 0x80070020, 0x80070021)) 'The persistent read lock did not surface the publication failure.'
            Assert-True ($timer.ElapsedMilliseconds -ge 900) 'A persistent read lock failed before the retry budget elapsed.'
            $afterFailure = [Convert]::ToHexString([IO.File]::ReadAllBytes($statusPath))
            Assert-True ($beforeFailure -ceq $afterFailure) 'A failed status publication changed the previous bytes.'
        } finally {
            $locked.Dispose()
        }
    } else {
        Save-State 'lobby_ready' @{ Nickname = '野蛮人' }
    }
    $newDocument = [IO.File]::ReadAllText($statusPath) | ConvertFrom-Json -DateKind String
    Assert-True ($newDocument.Phase -ceq 'lobby_ready' -and $newDocument.Detail.Nickname -ceq '野蛮人') 'Status replacement did not publish the new document.'
    Assert-True (@([IO.Directory]::EnumerateFiles($roundDirectory, '.inventory-status-pending-*')).Count -eq 0) 'Status publication leaked its staging file.'

    $statusPath = Join-Path $roundDirectory 'missing/inventory-controller-status.json'
    $warning = $null
    $originalFailure = $null
    try { & $failedWatcher 3>&1 | ForEach-Object { $warning = $_ } }
    catch { $originalFailure = $_.Exception.Message }
    Assert-True ($warning -is [System.Management.Automation.WarningRecord] -and
        $warning.Message -match '^Could not publish stopped controller status: ') 'The watcher hid the stopped status publication error.'
    Assert-True ($originalFailure -ceq 'fixture original watcher failure') 'Publishing the stopped status obscured the original watcher failure.'

    $timestamp = '2026-12-26T14:12:13.1234567+00:00'
    $items = @(1..70 | ForEach-Object { @{ number = $_; payload = @{ name = "库存‑$_" } } })
    $json = @{ capture = @{ capturedAt = $timestamp; items = $items }; nickname = '野蛮人' } |
        ConvertTo-Json -Depth 12 -Compress
    $request = & ([scriptblock]::Create($requestReader.Right.Extent.Text))
    Assert-True ($request.capture.capturedAt -is [string]) 'The production request reader changed the timestamp type.'
    $successOutput = @(Save-Once 'final-request.json' $request *>&1)
    Assert-True ($successOutput.Count -eq 0) 'Save-Once polluted the success or diagnostic output.'

    $target = Join-Path $roundDirectory 'final-request.json'
    $expectedBytes = [IO.File]::ReadAllBytes($target)
    $text = [Text.UTF8Encoding]::new($false, $true).GetString($expectedBytes)
    Assert-True ($text.StartsWith('{') -and $text.Contains('野蛮人') -and $text.Contains('库存‑70')) 'Expected JSON encoded as UTF-8 without a BOM.'
    $copy = $text | ConvertFrom-Json -DateKind String
    Assert-True ($copy.capture.capturedAt -ceq $timestamp) 'The archive changed the timestamp text or precision.'
    Assert-True ($copy.capture.items.Count -eq 70) 'The archive lost inventory rows.'
    for ($index = 1; $index -le 70; $index++) {
        $item = $copy.capture.items[$index - 1]
        Assert-True ($item.number -eq $index -and $item.payload.name -ceq "库存‑$index") "Inventory row $index changed."
    }

    $directoryDestination = Join-Path $roundDirectory 'occupied.json'
    $null = [IO.Directory]::CreateDirectory($directoryDestination)
    foreach ($blocked in 'final-request.json', 'occupied.json') {
        $caught = $null
        try { $null = Save-Once $blocked @{ unexpected = 'overwrite' } }
        catch { $caught = $_.Exception.GetBaseException() }
        Assert-True ($caught -is [IO.IOException] -or $caught -is [UnauthorizedAccessException]) "Expected a blocked atomic move for $blocked."
        Assert-True (@([IO.Directory]::EnumerateFiles($roundDirectory, '.pending-*')).Count -eq 0) 'A failed publication leaked its staging file.'
    }
    Assert-True ([Convert]::ToHexString([IO.File]::ReadAllBytes($target)) -ceq [Convert]::ToHexString($expectedBytes)) 'A second write changed the first archive.'
    Assert-True ([IO.Directory]::Exists($directoryDestination)) 'A failed publication replaced an existing directory.'
} finally {
    [IO.Directory]::Delete($roundDirectory, $true)
}

'Recovery branch ordering, Save-Once archive and Save-State publication checks passed.'
