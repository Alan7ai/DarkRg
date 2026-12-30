$rglikeSettlementReader3745 = Join-Path $PSScriptRoot 'Read-RglikeSettlement3745.cjs'

function Read-DndRglikeSettlement3745 {
    param([string]$NodePath, [string]$PreparedPath, [string]$RoundDirectory, [string]$SaveDirectory)

    $raw = & $NodePath $rglikeSettlementReader3745 $PreparedPath $RoundDirectory $SaveDirectory --notify 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw ('Roguelike result rejected: ' + ($raw | Out-String).Trim())
    }
    $value = ($raw -join [Environment]::NewLine) | ConvertFrom-Json -DateKind String
    if ($value -and $value.PSObject.Properties['ackWarning']) {
        Write-Warning ('Roguelike portal notification failed after native acceptance ' + $value.ackWarning)
    }
    return $value
}

function Read-DndRglikeDeathEvidence3745 {
    param([string]$NodePath, [string]$SessionDirectory, $Prepared, [string]$SaveDirectory,
        [datetime]$SourcePublishedAt)

    $deathPath = Join-Path $SaveDirectory 'DNDDeath3744.sav'
    $before = Get-Item -LiteralPath $deathPath -ErrorAction SilentlyContinue
    $observed = @(Read-DndPlayerDeath3744 $NodePath $SessionDirectory $Prepared $SaveDirectory 3>&1)
    $death = $observed | Where-Object { $_ -isnot [Management.Automation.WarningRecord] }
    if ($death) { return @{ death = $death; pending = $false } }

    $after = Get-Item -LiteralPath $deathPath -ErrorAction SilentlyContinue
    $recent = ($after -and $after.LastWriteTimeUtc -ge $SourcePublishedAt) -or
        ($before -and $before.LastWriteTimeUtc -ge $SourcePublishedAt)
    $changed = ($null -eq $before -xor $null -eq $after) -or
        ($before -and $after -and ($before.Length -ne $after.Length -or
            $before.LastWriteTimeUtc -ne $after.LastWriteTimeUtc))
    return @{ death = $null; pending = $recent -and ($changed -or ($after -and $after.Length -eq 0) -or $observed.Count) }
}

function Set-DndRglikeSettlement3745($Request, $Settlement) {
    $Request | Add-Member -NotePropertyName rglikeTerminal -NotePropertyValue $Settlement.terminal
    $Request.capture | Add-Member -NotePropertyName items -NotePropertyValue $Request.items
    $Request.PSObject.Properties.Remove('items')
    if ($Settlement.operation -ceq 'rglike-cleared') {
        $Request.capture.phase = 'rglike-cleared'
    }
}

function Assert-DndRglikeReceipt3745($Receipt, $Request) {
    $expectedOutcome = if ($Request.rglikeTerminal.outcome -ceq 'cleared') { 'cleared' } else { 'extracted' }
    if ($Receipt.kind -cne 'rglike-return-v1' -or $Receipt.state -cne 'extracted' -or
        $Receipt.outcome -cne $expectedOutcome -or $Receipt.matchId -cne $Request.matchId -or
        $Receipt.characterId -cne $Request.characterId -or $Receipt.runId -cne $Request.capture.binding.runId -or
        $Receipt.captureSequence -ne $Request.capture.sequence -or
        $Receipt.capturedAt -cne $Request.capture.capturedAt -or $null -eq $Receipt.itemCount -or
        $Receipt.itemCount -lt 0 -or $Receipt.itemCount -gt @($Request.capture.items).Count) {
        throw 'Roguelike settlement receipt does not match the submitted capture'
    }
}

function Test-DndRglikeRoleUnavailable3745($Failure) {
    if ($Failure.Exception -isnot [Microsoft.PowerShell.Commands.HttpResponseException] -or
        [int]$Failure.Exception.Response.StatusCode -ne 400) { return $false }
    try { $response = $Failure.ErrorDetails.Message | ConvertFrom-Json -ErrorAction Stop }
    catch { return $false }
    return $response.error -cin @('One authenticated current selection is required', 'Invalid session')
}

function Wait-DndRglikeRole3745($Prepared, [string]$Operation) {
    Save-State 'rglike_waiting_for_original_lobby_role' @{
        MatchId = $Prepared.matchId; SourceGeneration = $Prepared.sourceGeneration; Operation = $Operation
    }
    $binding = $Prepared.binding
    $expectedStart = ([datetimeoffset]$binding.clientStartUtc).UtcDateTime
    while ($true) {
        $process = Get-Process -Id $binding.clientPid -ErrorAction SilentlyContinue
        if (-not $process -or $process.StartTime.ToUniversalTime() -ne $expectedStart) {
            throw 'Roguelike terminal evidence preserved after the original client exited'
        }
        Start-Sleep -Seconds 1
        try { $owner = Post 'selection' @{} }
        catch {
            if (-not (Test-DndRglikeRoleUnavailable3745 $_)) { throw }
            continue
        }
        if ($owner.accountId -ceq $Prepared.accountId -and $owner.characterId -ceq $Prepared.characterId) {
            return
        }
    }
}

function Release-DndRglikeAfterRole3745($Prepared, $Request) {
    while ($true) {
        try { return (Post 'next-round' $Request) }
        catch {
            if (-not (Test-DndRglikeRoleUnavailable3745 $_)) { throw }
            Wait-DndRglikeRole3745 $Prepared 'next-round'
        }
    }
}

function Complete-DndRglikeFinal3745 {
    param([string]$NodePath, [string]$SessionDirectory, [string]$PreparedPath, $Prepared,
        [string]$RoundDirectory, [string]$SaveDirectory, $Request)

    $sourcePublishedAt = (Get-Item -LiteralPath $PreparedPath).LastWriteTimeUtc
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $deadline = 5000
    $settlement = $null
    $settlementError = $null
    $observeUntil = 0
    $archived = $false
    do {
        $evidence = Read-DndRglikeDeathEvidence3745 $NodePath $SessionDirectory $Prepared $SaveDirectory $sourcePublishedAt
        if ($evidence.death) {
            return @{ death = $evidence.death; receipt = (Complete-DndPlayerDeath3744 $evidence.death $Prepared) }
        }
        if (-not $evidence.pending) {
            if (-not $settlement -and -not $settlementError) {
                try {
                    $settlement = Read-DndRglikeSettlement3745 $NodePath $PreparedPath $RoundDirectory $SaveDirectory
                } catch {
                    $settlementError = $_
                }
                if ($settlement) {
                    # Keep the existing controller's 500 ms sampling interval
                    # for death during the terminal handoff.
                    $observeUntil = $timer.ElapsedMilliseconds + 500
                    $deadline = [Math]::Max($deadline, $observeUntil + 125)
                }
            } elseif ($settlement -and $timer.ElapsedMilliseconds -ge $observeUntil) {
                if (-not $archived) {
                    Set-DndRglikeSettlement3745 $Request $settlement
                    Save-Once 'rglike-terminal.json' $settlement.terminal
                    Save-Once 'final-request.json' $Request
                    $archived = $true
                    continue
                }
                # The loop probed for death again after writing the request.
                try { $receipt = Post $settlement.operation $Request }
                catch {
                    if (-not (Test-DndRglikeRoleUnavailable3745 $_)) { throw }
                    Wait-DndRglikeRole3745 $Prepared $settlement.operation
                    # Re-enter the death arbitration before offering success again.
                    $deadline = $timer.ElapsedMilliseconds + 5000
                    continue
                }
                Assert-DndRglikeReceipt3745 $receipt $Request
                Save-Once 'final-receipt.json' $receipt
                return @{ death = $null; receipt = $receipt }
            }
        }
        Start-Sleep -Milliseconds 125
    } while ($timer.ElapsedMilliseconds -lt $deadline)

    if ($evidence.pending) { throw 'Roguelike settlement could not resolve a recent death record' }
    if ($settlementError) { throw $settlementError }
    throw 'Native final inventory was captured, but its Roguelike result did not arrive'
}
