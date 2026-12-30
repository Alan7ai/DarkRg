$courierVisitRounds3744 = @{}
$courierLastObserved3744 = @{}
$courierRuntime3744 = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../runtime'))
$courierSaveDirectory3744 = Join-Path $courierRuntime3744 'lower-floor-3744/client-profile/Saved/SaveGames'
$courierRawReader3744 = Join-Path $courierRuntime3744 'Read-CourierJournal3740.cjs'
$courierReader3744 = Join-Path $PSScriptRoot 'Read-BoundCourierJournal3744.cjs'
$courierSealWriter3744 = Join-Path $PSScriptRoot 'Publish-CourierSeal3744.cjs'
$layoutPublicationReader3744 = Join-Path $PSScriptRoot '../launch/Read-TutorialBackendPublication3744.cjs'
$courierFiles3744 = @('DNDCourierJournal3740.sav', 'DNDCourierJournal3744Visit2.sav')

function Assert-DndConsumedLayout3744([string]$NodePath, [string]$SessionDirectory, [uint64]$Generation) {
    $verified = & $NodePath $layoutPublicationReader3744 $SessionDirectory $Generation 2>&1
    if ($LASTEXITCODE -ne 0 -or [string]$verified -cne $Generation.ToString()) {
        throw ('Consumed 3744 layout rejected: ' + (($verified | Out-String).Trim()))
    }
}

function Invoke-DndInventoryController3744([int]$Port, [hashtable]$Headers, [string]$Operation, $Body) {
    $request = @{Method = 'Post'; Uri = ('http://127.0.0.1:' + $Port + '/__local/tutorial-inventory/' + $Operation)
        Headers = $Headers; ContentType = 'application/json'; Body = ($Body | ConvertTo-Json -Depth 45 -Compress)
        TimeoutSec = 10}
    $response = Invoke-WebRequest @request
    return ($response.Content | ConvertFrom-Json -DateKind String)
}

function Initialize-DndCourierJournal3744([string]$SaveDirectory = $courierSaveDirectory3744) {
    for ($index = 0; $index -lt $courierFiles3744.Count; $index++) {
        $file = Join-Path $SaveDirectory $courierFiles3744[$index]
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { continue }
        $hash = Get-FileHash -LiteralPath $file -Algorithm SHA256 -ErrorAction SilentlyContinue
        if ($hash) {
            $courierLastObserved3744[$index + 1] = @{MatchId = ''; Hash = $hash.Hash}
        }
    }
}

function Get-DndCourierFile3744([string]$Path) {
    try { $file = Get-Item -LiteralPath $Path -Force -ErrorAction Stop }
    catch [System.Management.Automation.ItemNotFoundException] { return $null }
    if ($file.PSIsContainer -or $file.LinkType) { throw 'Expected an ordinary courier record' }
    return $file
}

function Test-DndCourierReady3744($VisitState) {
    return $VisitState.Ignored -or ($VisitState.Receipt.sealed -eq $true -and
        $VisitState.Receipt.aborted -eq $false -and -not $VisitState.Error)
}

function Assert-DndCourierReceipt3744($Journal, $Receipt) {
    $lastEvent = $Journal.events[-1]
    $terminal = $lastEvent.kind -in @('room-expired', 'room-abort')
    if ($Receipt.sealed -isnot [bool] -or $Receipt.aborted -isnot [bool] -or
        $terminal -ne $Receipt.sealed -or ($lastEvent.kind -ceq 'room-abort') -ne $Receipt.aborted) {
        throw 'Courier receipt does not confirm this journal stage'
    }
    if (-not $terminal) { return }
    $box = $lastEvent.receiver
    if ($Receipt.courier -isnot [array]) { throw 'Missing courier receipt contents' }
    if ($Receipt.aborted -or -not $box) {
        if ($Receipt.courier.Count -or (-not $Receipt.aborted -and ($Journal.interaction -or $Receipt.nativeInventoryKey))) {
            throw 'Unexpected courier inventory for an aborted or unopened visit'
        }
        return
    }
    if ($Receipt.pendingInventory -isnot [bool] -or $Receipt.pendingInventory -or
        $Receipt.receiverKey -cne $box.key -or $Receipt.nativeInventoryKey -cne $box.inventoryKey -or
        (ConvertTo-Json -InputObject $Receipt.courier -Depth 45 -Compress) -cne
        (ConvertTo-Json -InputObject $box.slots -Depth 45 -Compress)) {
        throw 'Courier receipt does not match the submitted inventory'
    }
}

function Update-DndCourierJournal3744 {
    param(
        [switch]$BeforeExtraction,
        [string]$SaveDirectory = $courierSaveDirectory3744,
        [string]$RoundDirectory = $roundDirectory,
        [string]$GameLog = (Join-Path $firewallRun 'game.log'),
        [string]$NodePath = $node,
        [object]$ExpectedRound = $prepared,
        [scriptblock]$Submit = { param($Operation, $Body) Post $Operation $Body }
    )

    $entryPath = Join-Path $RoundDirectory 'entry-request.json'
    if (-not (Test-Path -LiteralPath $entryPath)) {
        $entryPath = Join-Path $RoundDirectory 'entry-resume-request.json'
    }
    if (-not (Test-Path -LiteralPath $entryPath)) { return (-not $BeforeExtraction) }

    $entry = Get-Content -LiteralPath $entryPath -Raw | ConvertFrom-Json -DateKind String
    $entryTime = ([datetimeoffset]$entry.capture.capturedAt).UtcDateTime
    $matchId = [string]$ExpectedRound.matchId
    if ($entry.matchId -cne $matchId -or $entry.accountId -cne $ExpectedRound.accountId -or
        $entry.characterId -cne $ExpectedRound.characterId) {
        throw 'Courier entry envelope belongs to a different round'
    }

    $canExtract = $true
    for ($index = 0; $index -lt $courierFiles3744.Count; $index++) {
        $visit = $index + 1
        $key = "$matchId/$visit"
        $prefix = Join-Path $RoundDirectory "courier-visit-$visit"
        $archive = "$prefix-journal.sav"
        $pending = "$prefix-pending.sav"
        $status = "$prefix-status.json"
        $round = $courierVisitRounds3744[$key]
        try {
            $file = Get-DndCourierFile3744 (Join-Path $SaveDirectory $courierFiles3744[$index])
            $saved = Get-DndCourierFile3744 $pending
            if (-not $saved) { $saved = Get-DndCourierFile3744 $archive }
            $retained = $saved.FullName
            if (-not $file -or $file.LastWriteTimeUtc -lt $entryTime) { $file = $saved }
            if (-not $round) { $priorStatus = Get-DndCourierFile3744 $status }
        } catch {
            # An inaccessible slot is not evidence that the visit was unused.
            $canExtract = $false
            Write-Warning "Courier visit $visit could not read its records: $($_.Exception.Message)"
            continue
        }
        if (-not $round -and ($file -or $priorStatus)) {
            $round = @{Stamp = $null; Receipt = $null; Error = $null; Ignored = $false; Blocked = $false
                RetryAt = [datetime]::MinValue; Failures = 0}
            if ($priorStatus) {
                $last = Get-Content -LiteralPath $status -Raw | ConvertFrom-Json -DateKind String
                if ($last.MatchId -cne $matchId -or $last.RoomVisit -ne $visit) { throw 'Foreign courier status' }
                $round.Blocked = $last.Blocked -eq $true
                $round.Error = $last.Error
            }
            $courierVisitRounds3744[$key] = $round
        }
        if (-not $round) { continue }
        if (-not $file) {
            if (-not (Test-DndCourierReady3744 $round)) { $canExtract = $false }
            continue
        }
        $stamp = $file.FullName + ':' + $file.LastWriteTimeUtc.Ticks.ToString() + ':' + $file.Length.ToString()
        $retry = $round.Error -and ($BeforeExtraction -or [datetime]::UtcNow -ge $round.RetryAt)
        if ($round.Stamp -cne $stamp -or $retry -or $BeforeExtraction) {
            $staging = $null
            $receiptTemp = $null
            try {
                # Keep normal polling inexpensive. Recheck bytes before a final
                # decision, including overwrites with the same length and mtime.
                if ($round.Stamp -ceq $stamp -and -not $round.Error -and $round.Hash -and
                    (Get-FileHash -LiteralPath $file.FullName -ErrorAction Stop).Hash -ceq $round.Hash) {
                    if (-not (Test-DndCourierReady3744 $round)) { $canExtract = $false }
                    continue
                }
                $round.Stamp = $stamp
                $round.Ignored = $false
                $journalSource = $file.FullName
                if ($journalSource -cne $retained) {
                    $staging = "$archive.new"
                    [IO.File]::Copy($file.FullName, $staging, $true)
                    $current = Get-Item -LiteralPath $file.FullName
                    $copy = Get-Item -LiteralPath $staging
                    if ($current.LastWriteTimeUtc -ne $file.LastWriteTimeUtc -or $current.Length -ne $file.Length -or
                        $copy.Length -ne $file.Length) { throw 'Courier SaveGame was changing during archive' }
                    [IO.File]::SetLastWriteTimeUtc($staging, $file.LastWriteTimeUtc)
                    $journalSource = $staging
                }
                $hash = (Get-FileHash -LiteralPath $journalSource -Algorithm SHA256 -ErrorAction Stop).Hash
                $previous = $courierLastObserved3744[$visit]
                if (-not $retained -and -not $round.Receipt -and -not $round.Error -and $previous -and
                    $previous.MatchId -cne $matchId -and $previous.Hash -ceq $hash) {
                    $round.Ignored = $true
                    $round.Hash = $hash
                    continue
                }
                $planSlot = Join-Path $SaveDirectory 'DNDRoundPlan3744.sav'
                $mode = if ($round.Blocked) { 'blocked' }
                    elseif ($round.Receipt -and -not $round.Error -and $retained -ceq $archive) { 'confirmed' }
                    else { 'observe' }
                $arguments = @($journalSource, $entryPath, $GameLog, $planSlot, [string]$ExpectedRound.sourceGeneration, [string]$visit, $mode)
                if ($retained) { $arguments += $retained }
                $output = & $NodePath $courierReader3744 @arguments 2>&1
                if ($LASTEXITCODE -ne 0) {
                    $message = ($output | Out-String).Trim()
                    if ($staging -and $LASTEXITCODE -ne 3) {
                        $round.Blocked = $true
                        [IO.File]::Copy($staging, "$prefix-rejected.sav", $true)
                    }
                    throw $message
                }
                $observation = ($output -join '') | ConvertFrom-Json -DateKind String
                if ($observation.action -ceq 'foreign') {
                    if ($round.Error -or $round.Receipt -or $retained) { throw 'Missing current courier journal after an earlier observation' }
                    $round.Ignored = $true
                    $round.Hash = $hash
                    continue
                }
                if ($observation.action -ceq 'unchanged') {
                    $round.Hash = $hash
                    if (-not (Test-DndCourierReady3744 $round)) { $canExtract = $false }
                    continue
                }
                if ($observation.action -ceq 'wait-export') {
                    if ($observation.retainSource -and $staging) {
                        [IO.File]::Move($staging, $pending, $true)
                        $staging = $null
                        $round.Blocked = $false
                    }
                    throw 'No complete courier property export for this room deadline'
                }
                $journal = $observation.journal
                if (-not $journal -or $journal.matchId -cne $matchId -or
                    $journal.accountId -cne $ExpectedRound.accountId -or $journal.characterId -cne $ExpectedRound.characterId) {
                    throw 'Courier journal could not be matched to the bound round'
                }

                # A failed POST, lost response or failed local write must leave a
                # durable retry source without displacing the last accepted file.
                if ($observation.action -ceq 'submit' -and $staging) {
                    [IO.File]::Move($staging, $pending, $true)
                    $staging = $null
                    $retained = $pending
                } elseif ($observation.action -cne 'retry' -or -not $retained) {
                    throw 'Missing bound courier retry source'
                }
                $round.Blocked = $false
                $journal | Add-Member -NotePropertyName roomVisit -NotePropertyValue $visit
                $receipt = & $Submit 'room-journal' $journal
                if ($receipt.matchId -cne $matchId -or $receipt.roomVisit -ne $visit -or
                    $receipt.characterId -cne $ExpectedRound.characterId -or
                    $receipt.revision -ne ($journal.events.Count - 1)) {
                    throw 'Courier receipt belongs to a different room visit'
                }
                Assert-DndCourierReceipt3744 $journal $receipt
                $receiptTemp = "$prefix-receipt.json.new"
                $receipt | ConvertTo-Json -Depth 40 | Set-Content -LiteralPath $receiptTemp -Encoding utf8 -ErrorAction Stop
                # Persist the service acknowledgement before making the seal
                # visible. The pending file remains authoritative until both succeed.
                [IO.File]::Move($receiptTemp, "$prefix-receipt.json", $true)
                if ($receipt.sealed) {
                    $seal = @{expected = @{matchId = $matchId; characterId = $ExpectedRound.characterId;
                        sourceGeneration = $ExpectedRound.sourceGeneration; planDigest = $observation.planDigest}; visit = $visit;
                        receipt = @{matchId = $receipt.matchId; characterId = $receipt.characterId;
                            roomVisit = $receipt.roomVisit; revision = $receipt.revision; sealed = $receipt.sealed;
                            sealedAt = $receipt.sealedAt; aborted = $receipt.aborted};
                        revision = $journal.events.Count - 1} | ConvertTo-Json -Depth 10 -Compress
                    $sealResult = $seal | & $NodePath $courierSealWriter3744 $SaveDirectory 2>&1
                    if ($LASTEXITCODE -ne 0) { throw (($sealResult | Out-String).Trim()) }
                }
                if ($retained -ceq $pending) { [IO.File]::Move($pending, $archive, $true) }
                $courierLastObserved3744[$visit] = @{MatchId = $matchId; Hash = (Get-FileHash -LiteralPath $archive).Hash}
                $round.Hash = $hash
                $round.Receipt = $receipt
                $round.Error = $null
                $round.Failures = 0
                Set-Content -LiteralPath $status -Value (
                    [ordered]@{MatchId = $matchId; RoomVisit = $visit; Sealed = $receipt.sealed
                        JournalSHA256 = $courierLastObserved3744[$visit].Hash; Error = $null} |
                    ConvertTo-Json -Compress
                ) -Encoding utf8
            } catch {
                $round.Ignored = $false
                $round.Error = $_.Exception.Message
                $round.Failures = [Math]::Min(5, $round.Failures + 1)
                $round.RetryAt = [datetime]::UtcNow.AddSeconds([Math]::Min(30, [Math]::Pow(2, $round.Failures)))
                [ordered]@{Utc = [datetime]::UtcNow.ToString('o'); MatchId = $matchId; RoomVisit = $visit;
                    Sealed = $round.Receipt.sealed; Blocked = $round.Blocked; Error = $round.Error} | ConvertTo-Json |
                    Set-Content -LiteralPath $status -Encoding utf8
            } finally {
                if ($staging -and [IO.File]::Exists($staging)) { [IO.File]::Delete($staging) }
                if ($receiptTemp -and [IO.File]::Exists($receiptTemp)) { [IO.File]::Delete($receiptTemp) }
            }
        }
        if (-not (Test-DndCourierReady3744 $round)) { $canExtract = $false }
    }
    return (-not $BeforeExtraction -or $canExtract)
}
