'use strict';

// Candidate source adapters. They make no changes until an installer applies
// them to the installed Roguelike settlement script and packaged watchers.
const roleWait = String.raw`function Test-DndRglikeRoleUnavailable3745($Failure) {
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

`;

function edit(source, changes) {
    const crlf = source.includes('\r\n');
    let result = source.replaceAll('\r\n', '\n');
    for (const [before, after] of changes) {
        if (result.split(after).length === 2) continue;
        if (result.split(before).length !== 2) throw Error(`Unexpected Roguelike offline settlement anchor: ${before}`);
        result = result.replace(before, () => after);
    }
    return crlf ? result.replaceAll('\n', '\r\n') : result;
}

function patchSettlement(source) {
    const definition = 'function Complete-DndRglikeFinal3745 {';
    const dispatch = '                $receipt = Post $settlement.operation $Request';
    return edit(source, [
        [definition, roleWait + definition],
        ['(Complete-DndPlayerDeath3744 $evidence.death)',
            '(Complete-DndPlayerDeath3744 $evidence.death $Prepared)'],
        [dispatch, `                try { $receipt = Post $settlement.operation $Request }
                catch {
                    if (-not (Test-DndRglikeRoleUnavailable3745 $_)) { throw }
                    Wait-DndRglikeRole3745 $Prepared $settlement.operation
                    # Re-enter the death arbitration before offering success again.
                    $deadline = $timer.ElapsedMilliseconds + 5000
                    continue
                }`],
    ]);
}

function patchReleaseWatcher(source) {
    source = edit(source, [['   $receipt=Complete-DndPlayerDeath3744 $playerDeath3744',
        `   $receipt=if($rglikeRound3745){Complete-DndPlayerDeath3744 $playerDeath3744 $prepared}else{Complete-DndPlayerDeath3744 $playerDeath3744}`]]);
    const current = "    $released=if($abandon3745){Post-DndAbandonControl3745 'next-round' $releaseRequest}else{Post 'next-round' $releaseRequest}";
    if (source.includes('$releaseRequest')) {
        return edit(source, [[current,
            "    $released=if($abandon3745){Post-DndAbandonControl3745 'next-round' $releaseRequest}elseif($rglikeRound3745 -and $startOnClick){Release-DndRglikeAfterRole3745 $previous $releaseRequest}else{Post 'next-round' $releaseRequest}"]]);
    }
    const older = "    $released=Post 'next-round' @{accountId=$previous.accountId;characterId=$previous.characterId;matchId=$previous.matchId}";
    return edit(source, [[older, `    $releaseBody=@{accountId=$previous.accountId;characterId=$previous.characterId;matchId=$previous.matchId}
    $released=if($rglikeRound3745 -and $startOnClick){Release-DndRglikeAfterRole3745 $previous $releaseBody}else{Post 'next-round' $releaseBody}`]]);
}

function patchDeath(source) {
    return edit(source, [
        ['function Complete-DndPlayerDeath3744($Request) {',
            'function Complete-DndPlayerDeath3744($Request, $RoguelikePrepared) {'],
        ["    $receipt = Post 'death' $Request", `    while ($true) {
        try {
            $receipt = Post 'death' $Request
            break
        } catch {
            if (-not $RoguelikePrepared -or -not (Test-DndRglikeRoleUnavailable3745 $_)) { throw }
            # Retry only the submission. The native evidence and request were
            # each saved once before entering this loop.
            Wait-DndRglikeRole3745 $RoguelikePrepared 'death'
        }
    }`],
    ]);
}

module.exports = {patchSettlement, patchReleaseWatcher, patchDeath};
