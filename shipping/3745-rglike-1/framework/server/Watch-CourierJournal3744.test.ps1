param([string]$EvidenceRuntime)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Watch-CourierJournal3744.ps1')
if (-not $EvidenceRuntime) {
    # The candidate omits the historical runs used by the replay.
    $EvidenceRuntime = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../../runtime'))
}

function New-TestReceipt($Request) {
    $last = $Request.events[-1]
    $result = [ordered]@{matchId = $Request.matchId; characterId = $Request.characterId;
        roomVisit = $Request.roomVisit; revision = $Request.events.Count - 1;
        sealed = $true; sealedAt = 1; aborted = $last.kind -ceq 'room-abort';
        pendingInventory = $true; courier = @()}
    if ($last.receiver) {
        $result.pendingInventory = $false
        $result.receiverKey = $last.receiver.key
        $result.nativeInventoryKey = $last.receiver.inventoryKey
        # Simulate a separate HTTP response. A malformed response must not mutate the request.
        $result.courier = ConvertFrom-Json -InputObject (ConvertTo-Json -InputObject $last.receiver.slots -Depth 40) -NoEnumerate
    }
    return $result
}

function Test-LateJournal([string]$Variant, [string]$Fault) {
    # Fresh watcher state and separate SaveGames and archive directories for every case.
    $courierVisitRounds3744 = @{}
    $courierLastObserved3744 = @{}
    $name = "$Variant-$Fault"
    $save = Join-Path $temporary "save-$name"
    $caseRound = Join-Path $temporary "round-$name"
    $null = New-Item -ItemType Directory -Path $save, $caseRound
    Copy-Item -LiteralPath $entryPath -Destination $caseRound
    Copy-Item -LiteralPath $planPath -Destination $save
    $slot = Join-Path $save $courierFiles3744[1]
    Copy-Item -LiteralPath $accepted -Destination $slot
    $journalFile = Join-Path $caseRound 'courier-visit-2-journal.sav'
    $pendingFile = Join-Path $caseRound 'courier-visit-2-pending.sav'
    $receiptFile = Join-Path $caseRound 'courier-visit-2-receipt.json'
    $sealFile = Join-Path $save 'DNDCourierSeal3744Visit2.sav'
    $obstruction = switch ($Fault) {
        'receipt' { $receiptFile }
        'seal' { $sealFile }
    }
    if ($obstruction) { $null = New-Item -ItemType Directory -Path $obstruction }
    $attempts = [System.Collections.Generic.List[int]]::new()
    $badReply = $Fault -in 'pending', 'receiver', 'box', 'item'
    $inject = @{Reject = $Fault -eq 'submit'; SwapPlan = $Fault -eq 'plan'; Malformed = $badReply;
        Kind = $Fault; Returned = 0;
        Replacement = Join-Path $temporary 'other-plan.sav'}
    $casePlan = Join-Path $save 'DNDRoundPlan3744.sav'
    $caseParameters = @{SaveDirectory = $save; RoundDirectory = $caseRound; GameLog = $log;
        NodePath = $nodePath; ExpectedRound = $entry; Submit = {
            param($operation, $request)
            $attempts.Add([int]$request.roomVisit)
            if ($operation -cne 'room-journal' -or $request.roomVisit -ne 2 -or
                $request.events[-1].receiver.slots.Count -ne 4) { throw 'Unexpected replay request' }
            if ($inject.Reject) { throw 'Injected first submission failure' }
            if ($inject.SwapPlan) {
                # Replace only the plan digest between validation and the HTTP reply.
                Copy-Item -LiteralPath $inject.Replacement -Destination $casePlan -Force
                $inject.SwapPlan = $false
            }
            $reply = New-TestReceipt $request
            if ($inject.Malformed) {
                switch ($inject.Kind) {
                    'pending' { $reply.pendingInventory = $true }
                    'receiver' { $reply.receiverKey += '_other' }
                    'box' { $reply.nativeInventoryKey += '_other' }
                    'item' {
                        $reply.courier[0].item.id = '900000001'
                        $reply.courier[0].item.payload.itemUniqueId = '900000001'
                        if ($reply.courier.Count -ne 4 -or $reply.courier[0].item.id -ceq $request.events[-1].receiver.slots[0].item.id) {
                            throw 'Wrong item did not alter just the response'
                        }
                    }
                }
                $inject.Returned++
            }
            return $reply
        }}

    $confirmed = $Fault -eq 'none'
    $released = Update-DndCourierJournal3744 @caseParameters -BeforeExtraction
    if ($inject.SwapPlan) { throw 'Plan was not replaced during submission' }
    if ($badReply -and $inject.Returned -ne 1) { throw 'Malformed response was not returned' }
    $mustNotSeal = $badReply -or $Fault -in 'plan', 'submit', 'receipt'
    if ($mustNotSeal -and [IO.File]::Exists($sealFile)) { throw 'Unconfirmed seal was published' }
    if ($released -ne $confirmed -or $attempts.Count -ne 1) { throw 'Initial result did not match injected fault' }
    $retained = if (-not $confirmed -and [IO.File]::Exists($pendingFile)) { $pendingFile } else { $journalFile }
    if ((Get-FileHash -LiteralPath $retained).Hash -cne $journalHash) { throw 'Current journal was not retained' }
    if ($confirmed) {
        $receiptHash = (Get-FileHash -LiteralPath $receiptFile).Hash
        $sealHash = (Get-FileHash -LiteralPath $sealFile).Hash
    }

    if ($Variant -eq 'missing') {
        [IO.File]::Delete($slot)
    } elseif ($Variant -ne 'unchanged') {
        Copy-Item -LiteralPath (Join-Path $temporary "$Variant.sav") -Destination $slot -Force
    }
    $conflict = $Variant -like 'conflict*'
    foreach ($poll in 1, 2) {
        $released = Update-DndCourierJournal3744 @caseParameters -BeforeExtraction
        if ((Get-FileHash -LiteralPath $retained).Hash -cne $journalHash) { throw "Archive overwritten on poll $poll" }
        if ($mustNotSeal -and [IO.File]::Exists($sealFile)) { throw 'Unconfirmed seal was published on retry' }
        if ($badReply -and $inject.Returned -ne ($poll + 1)) { throw 'Malformed response was not retried' }
        if ($confirmed -and ((Get-FileHash -LiteralPath $receiptFile).Hash -cne $receiptHash -or
            (Get-FileHash -LiteralPath $sealFile).Hash -cne $sealHash)) { throw 'Confirmed receipt or seal was replaced' }
        if ($released -ne ($confirmed -and -not $conflict)) { throw "Unexpected extraction decision on poll $poll ($released)" }
        if ($confirmed -and -not $conflict -and $attempts.Count -ne 1) { throw 'Late write was resubmitted' }
        # A foreign or missing slot is not proof that a detected conflict was resolved.
        if ($poll -eq 1 -and $Variant -eq 'conflict') { [IO.File]::Delete($slot) }
        if ($poll -eq 1 -and $Variant -eq 'conflict-same-stamp') {
            Copy-Item -LiteralPath (Join-Path $temporary 'foreign.sav') -Destination $slot -Force
        }
    }
    if ($confirmed -and -not $conflict) { return }

    # For a failed acknowledgement, leave the fixed slot foreign or missing.
    # Recovery must use this round's archived journal and be idempotent.
    if ($conflict) { Copy-Item -LiteralPath $accepted -Destination $slot -Force }
    if ($obstruction) { [IO.Directory]::Delete($obstruction) }
    if ($Fault -eq 'plan') { Copy-Item -LiteralPath $planPath -Destination $casePlan -Force }
    $inject.Reject = $false
    $inject.Malformed = $false
    if (-not (Update-DndCourierJournal3744 @caseParameters -BeforeExtraction)) { throw 'Recovery stayed blocked' }
    $afterRecovery = $attempts.Count
    if (-not (Update-DndCourierJournal3744 @caseParameters -BeforeExtraction) -or $attempts.Count -ne $afterRecovery) {
        throw 'Recovered visit did not remain confirmed'
    }
    $result = Get-Content -LiteralPath $receiptFile -Raw | ConvertFrom-Json
    if ($badReply -and ($afterRecovery -le $inject.Returned -or $result.pendingInventory -ne $false -or
        $result.receiverKey -cne $second.receiverKey -or $result.nativeInventoryKey -cne $second.nativeInventoryKey -or
        $result.courier.Count -ne 4 -or $result.courier[0].item.id -cne $second.courier[0].item.id)) {
        throw 'Recovery did not use the corrected response'
    }
    if ($result.matchId -cne $entry.matchId -or $result.characterId -cne $entry.characterId -or
        $result.roomVisit -ne 2 -or -not $result.sealed -or $result.aborted -or $result.revision -ne $second.revision -or
        (Get-FileHash -LiteralPath $journalFile).Hash -cne $journalHash -or
        (Get-FileHash -LiteralPath $sealFile).Hash -cne $expectedSealHash) { throw 'Incorrect recovered visit' }
}

function Test-DeferredCourierRead {
    $courierVisitRounds3744 = @{}
    $courierLastObserved3744 = @{}
    $save = Join-Path $temporary 'save-deferred'
    $caseRound = Join-Path $temporary 'round-deferred'
    $null = New-Item -ItemType Directory -Path $save, $caseRound
    Copy-Item -LiteralPath $entryPath -Destination $caseRound
    Copy-Item -LiteralPath $planPath -Destination $save
    $slot = Join-Path $save $courierFiles3744[1]
    $emptyLog = Join-Path $temporary 'empty.log'
    [IO.File]::WriteAllText($emptyLog, '')
    $count = @{Posts = 0}
    $params = @{SaveDirectory = $save; RoundDirectory = $caseRound; GameLog = $emptyLog;
        NodePath = $nodePath; ExpectedRound = $entry; Submit = {
            param($operation, $request)
            if ($request.roomVisit -ne 2 -or $request.events[-1].receiver.slots.Count -ne 4) { throw 'Bad retry' }
            $count.Posts++
            New-TestReceipt $request
        }}
    $null = New-Item -ItemType Directory -Path $slot
    if (Update-DndCourierJournal3744 @params -BeforeExtraction -WarningAction SilentlyContinue) {
        throw 'Unreadable slot was mistaken for an unused visit'
    }
    [IO.Directory]::Delete($slot)
    'Passed unreadable / slot'
    Copy-Item -LiteralPath $accepted -Destination $slot
    if ((Update-DndCourierJournal3744 @params -BeforeExtraction) -or $count.Posts -or
        (Get-FileHash -LiteralPath (Join-Path $caseRound 'courier-visit-2-pending.sav')).Hash -cne $journalHash) {
        throw 'Incomplete export was submitted or its bound source was not retained'
    }
    [IO.File]::Delete($slot)
    $params.GameLog = $log
    $courierVisitRounds3744 = @{}
    if (-not (Update-DndCourierJournal3744 @params -BeforeExtraction) -or $count.Posts -ne 1) {
        throw 'Flushed export did not recover through the retained file'
    }
    'Passed delayed / export'
    Copy-Item -LiteralPath (Join-Path $temporary 'foreign.sav') -Destination $slot
    [IO.File]::Delete((Join-Path $save 'DNDRoundPlan3744.sav'))
    if (Update-DndCourierJournal3744 @params -BeforeExtraction) { throw 'Unreadable plan released extraction' }
    Copy-Item -LiteralPath $planPath -Destination $save
    if (-not (Update-DndCourierJournal3744 @params -BeforeExtraction)) { throw 'Restored plan remained blocked' }
    'Passed temporarily missing / plan'
}

function Test-UnopenedCourier([string]$Stage) {
    $courierVisitRounds3744 = @{}
    $courierLastObserved3744 = @{}
    $save = Join-Path $temporary "save-$Stage"
    $caseRound = Join-Path $temporary "round-$Stage"
    $null = New-Item -ItemType Directory -Path $save, $caseRound
    Copy-Item -LiteralPath $entryPath -Destination $caseRound
    Copy-Item -LiteralPath $planPath -Destination $save
    Copy-Item -LiteralPath (Join-Path $temporary "$Stage.sav") -Destination (Join-Path $save $courierFiles3744[1])
    $sealFile = Join-Path $save 'DNDCourierSeal3744Visit2.sav'
    $observed = @{Count = 0; Stage = $Stage}
    $caseParameters = @{SaveDirectory = $save; RoundDirectory = $caseRound; GameLog = $log;
        NodePath = $nodePath; ExpectedRound = $entry; Submit = {
            param($operation, $request)
            if ($operation -cne 'room-journal' -or $request.roomVisit -ne 2 -or $request.interaction -or
                $request.events.Count -ne 2 -or $request.events[-1].kind -cne $observed.Stage -or
                $request.events[-1].receiver) { throw 'Wrong unopened journal' }
            $reply = New-TestReceipt $request
            if (-not $reply.sealed -or $reply.aborted -ne ($observed.Stage -ceq 'room-abort') -or
                -not $reply.pendingInventory -or $reply.courier.Count) { throw 'Wrong unopened receipt' }
            $observed.Count++
            return $reply
        }}
    $allow = $Stage -ceq 'room-expired'
    foreach ($poll in 1, 2) {
        $released = Update-DndCourierJournal3744 @caseParameters -BeforeExtraction
        if (-not $observed.Count) { throw 'Unopened terminal response was not returned' }
        if ($released -ne $allow -or [IO.File]::Exists($sealFile) -ne $allow) {
            throw "Wrong terminal decision on poll $poll (extraction=$released)"
        }
    }
}

$root = (Get-Item -LiteralPath $PSScriptRoot).FullName
$temporary = Join-Path $root ('.watch-integration-' + [guid]::NewGuid())
$source = Join-Path $temporary 'native'
$round = Join-Path $temporary 'round'
$null = New-Item -ItemType Directory -Path $temporary, $source, $round
try {
    $history = Join-Path $EvidenceRuntime 'runs/InventoryRoundtrip-20261211-152527937'
    $entryPath = Join-Path $history 'entry-request.json'
    Copy-Item -LiteralPath $entryPath -Destination $round
    $entry = Get-Content -LiteralPath $entryPath -Raw | ConvertFrom-Json -DateKind String
    $entry | Add-Member -NotePropertyName sourceGeneration -NotePropertyValue 7
    $nodePath = (Get-Command node).Source
    $slotCode = Join-Path $PSScriptRoot '../layout/slot.cjs'
    $planPath = Join-Path $source 'DNDRoundPlan3744.sav'
    & $nodePath -e "const fs=require('node:fs'); const {createHash}=require('node:crypto'); const matchKey=createHash('sha256').update(process.argv[3]).digest('hex').slice(0,32); const {encodeSlot}=require(process.argv[1]); fs.writeFileSync(process.argv[2],encodeSlot(['DND3744.3',matchKey,'7','a'.repeat(64)]));" $slotCode $planPath $entry.matchId
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the replay plan slot' }
    $log = Join-Path $EvidenceRuntime 'runs/FirewallStartup-20261211-232547/game.log'
    $archived = Get-Item -LiteralPath (Join-Path $history 'courier-journal.sav')

    $posts = [System.Collections.Generic.List[int]]::new()
    $failure = @{Current = $true}
    $submit = {
        param($operation, $request)
        if ($operation -cne 'room-journal' -or $request.events[-1].receiver.slots.Count -ne 4) {
            throw 'Wrong journal envelope'
        }
        $posts.Add([int]$request.roomVisit)
        if ($request.roomVisit -eq 2 -and $failure.Current) { throw 'Injected missing second receipt' }
        New-TestReceipt $request
    }
    for ($index=0; $index -lt $courierFiles3744.Count; $index++) {
        $live = Join-Path $source $courierFiles3744[$index]
        & $nodePath -e "const fs=require('node:fs'); const {createHash}=require('node:crypto'); const key=createHash('sha256').update(process.argv[5]).digest('hex').slice(0,32); const {readEvents}=require(process.argv[1]); const {encodeSlot}=require(process.argv[2]); const lines=readEvents(fs.readFileSync(process.argv[3])); const tags=['PlanMatch='+key,'PlanGeneration=7','PlanDigest='+'a'.repeat(64),'PlanVisit='+process.argv[6]]; fs.writeFileSync(process.argv[4],encodeSlot(lines.flatMap(line => line.startsWith('@') ? [line,...tags] : [line])));" $courierRawReader3744 $slotCode $archived.FullName $live $entry.matchId ($index+1)
        if ($LASTEXITCODE -ne 0) { throw 'Could not attach replay round binding' }
        [IO.File]::SetLastWriteTimeUtc($live, $archived.LastWriteTimeUtc)
    }
    $parameters = @{SaveDirectory = $source; RoundDirectory = $round; GameLog = $log;
        NodePath = (Get-Command node).Source; ExpectedRound = $entry; Submit = $submit}
    if (Update-DndCourierJournal3744 @parameters -BeforeExtraction) {
        throw 'Extraction advanced before the second visit acknowledgement'
    }
    $failure.Current = $false
    if (-not (Update-DndCourierJournal3744 @parameters -BeforeExtraction)) { throw 'Retry did not release extraction' }
    if (-not (Update-DndCourierJournal3744 @parameters -BeforeExtraction)) { throw 'Replay did not release extraction' }
    if (($posts -join ',') -cne '1,2,2') { throw "Unexpected submissions $posts" }
    $first = Get-Content -LiteralPath (Join-Path $round 'courier-visit-1-receipt.json') -Raw | ConvertFrom-Json
    $second = Get-Content -LiteralPath (Join-Path $round 'courier-visit-2-receipt.json') -Raw | ConvertFrom-Json
    if ($first.roomVisit -ne 1 -or $second.roomVisit -ne 2) { throw 'Round archives lost the visit identifier' }
    # A new hash from a prior match can arrive after a valid receipt. Never
    # replace the active round's already authenticated journal with that file.
    $activeArchive = Join-Path $round 'courier-visit-1-journal.sav'
    $acceptedHash = (Get-FileHash -LiteralPath $activeArchive).Hash
    $live = Join-Path $source $courierFiles3744[0]
    & $nodePath -e "const fs=require('node:fs'); const {decodeSlot,encodeSlot}=require(process.argv[1]); const lines=decodeSlot(fs.readFileSync(process.argv[2])); fs.writeFileSync(process.argv[3],encodeSlot(lines.map(line => line.startsWith('PlanMatch=') ? 'PlanMatch='+'b'.repeat(32) : line)));" $slotCode $activeArchive $live
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare a late prior-round file' }
    if (-not (Update-DndCourierJournal3744 @parameters -BeforeExtraction)) { throw 'Foreign later write invalidated an accepted seal' }
    if (($posts -join ',') -cne '1,2,2' -or (Get-FileHash -LiteralPath $activeArchive).Hash -cne $acceptedHash) {
        throw 'Late journal from a different round replaced the current accepted archive'
    }
    $accepted = Join-Path $round 'courier-visit-2-journal.sav'
    $journalHash = (Get-FileHash -LiteralPath $accepted).Hash
    $expectedSealHash = (Get-FileHash -LiteralPath (Join-Path $source 'DNDCourierSeal3744Visit2.sav')).Hash
    $variants = @'
const fs = require('node:fs'), path = require('node:path');
const {decodeSlot, encodeSlot} = require(process.argv[1]);
const lines = decodeSlot(fs.readFileSync(process.argv[2]));
const save = (name, events) => fs.writeFileSync(path.join(process.argv[3], name + '.sav'), encodeSlot(events));
const plan = decodeSlot(fs.readFileSync(process.argv[4]));
plan[3] = 'c'.repeat(64);
save('other-plan', plan);
const expiry = lines.findIndex(line => line.startsWith('@room-expired '));
if (expiry <= 1) throw new Error('Expected a journal with a distinct expiry stage');
const arrival = lines.slice(0, lines.findIndex(line => line.startsWith('@room-open ')));
for (const stage of ['room-abort', 'room-expired']) {
    save(stage, [...arrival, lines[expiry].replace('room-expired', stage), ...arrival.slice(1)]);
}
save('prefix', lines.slice(0, expiry));
save('conflict-truncated', lines.slice(0, expiry - 1));
save('cross', lines.map(line => line === 'PlanVisit=2' ? 'PlanVisit=1' : line));
save('foreign', lines.map(line => line.startsWith('PlanMatch=') ? 'PlanMatch=' + 'b'.repeat(32) : line));
// Keep the four-item terminal journal readable and change the event times,
// including a collision on the watcher's quick (mtime, length) fingerprint.
const changed = lines.map(line => line.replace(/^(@room-\w+ )(\d+)/, (_, tag, n) => tag + (+n + 1)));
save('conflict', changed);
save('conflict-same-stamp', changed);
save('conflict-prefix', changed.slice(0, expiry));
'@
    & $nodePath -e $variants $slotCode $accepted $temporary $planPath
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare late journal variants' }
    foreach ($variant in 'conflict', 'conflict-same-stamp') {
        $path = Join-Path $temporary "$variant.sav"
        $time = $archived.LastWriteTimeUtc
        if ($variant -eq 'conflict') { $time = $time.AddMilliseconds(50) }
        [IO.File]::SetLastWriteTimeUtc($path, $time)
        $output = & $nodePath $courierReader3744 $path $entryPath $log $planPath 7 2
        if ($LASTEXITCODE -ne 0 -or ($output | ConvertFrom-Json).events[-1].receiver.slots.Count -ne 4 -or
            (Get-FileHash -LiteralPath $path).Hash -ceq $journalHash -or
            (Get-Item -LiteralPath $path).Length -ne (Get-Item -LiteralPath $accepted).Length) {
            throw 'Expected a different but valid complete journal'
        }
    }
    Test-DeferredCourierRead
    $errors = @()
    foreach ($stage in 'room-abort', 'room-expired') {
        try {
            Test-UnopenedCourier $stage
            "Passed unopened / $stage"
        } catch {
            $errors += "$stage - $($_.Exception.Message) (line $($_.InvocationInfo.ScriptLineNumber))"
        }
    }
    foreach ($fault in 'pending', 'receiver', 'box', 'item', 'none', 'submit', 'receipt', 'seal', 'plan') {
        $cases = switch ($fault) {
            'none' { 'prefix', 'cross', 'conflict', 'conflict-same-stamp', 'conflict-prefix', 'conflict-truncated' }
            { $_ -in 'submit', 'receipt', 'seal' } { 'foreign', 'missing' }
            default { 'unchanged' }
        }
        foreach ($variant in $cases) {
            try {
                Test-LateJournal $variant $fault
                "Passed $variant / $fault"
            } catch {
                $errors += "$variant / $fault - $($_.Exception.Message) (line $($_.InvocationInfo.ScriptLineNumber))"
            }
        }
    }
    if ($errors.Count) { throw ($errors -join [Environment]::NewLine) }
    '3744 courier watcher replay passed'
} finally {
    $target = Get-Item -LiteralPath $temporary
    if ($target.Parent.FullName -ne $root -or $target.LinkType) { throw 'Unexpected replay directory' }
    Remove-Item -LiteralPath $target.FullName -Recurse -Force
}
