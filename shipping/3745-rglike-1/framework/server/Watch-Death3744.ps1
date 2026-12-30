$deathReader3744 = Join-Path $PSScriptRoot 'Read-Death3744.cjs'
$lastDeathFile3744 = ''

function Read-DndPlayerDeath3744 {
    param([string]$NodePath, [string]$SessionDirectory, $ExpectedRound, [string]$SaveDirectory)
    $file = Get-Item -LiteralPath (Join-Path $SaveDirectory 'DNDDeath3744.sav') -ErrorAction SilentlyContinue
    if (-not $file -or -not $file.Length) { return }
    $stamp = "$($ExpectedRound.matchId)/$($file.LastWriteTimeUtc.Ticks)/$($file.Length)"
    if ($stamp -ceq $script:lastDeathFile3744) { return }
    $withSource = $ExpectedRound.roundMode -ceq 'rglike'
    if ($withSource) {
        $raw = & $NodePath $deathReader3744 $file.FullName $SessionDirectory $ExpectedRound.sourceGeneration --with-source 2>&1
    } else {
        $raw = & $NodePath $deathReader3744 $file.FullName $SessionDirectory $ExpectedRound.sourceGeneration 2>&1
    }
    if ($LASTEXITCODE -ne 0) {
        # A synchronous UE save may have only partially reached the filesystem.
        # Retry on the next controller pass. No inventory is submitted here.
        Write-Warning ('Death receipt not yet readable: ' + ($raw | Out-String).Trim())
        return
    }
    $request = $raw | ConvertFrom-Json -DateKind String
    if (-not $request) { $script:lastDeathFile3744 = $stamp; return }
    $script:deathSource3745 = $null
    if ($withSource) {
        $script:deathSource3745 = $request.source
        $request = $request.request
    }
    if ($request.matchId -cne $ExpectedRound.matchId -or $request.characterId -cne $ExpectedRound.characterId -or
        $request.accountId -cne $ExpectedRound.accountId -or $request.generation -ne $ExpectedRound.sourceGeneration) {
        throw 'Player death belongs to another published round'
    }
    return $request
}

function Complete-DndPlayerDeath3744($Request, $RoguelikePrepared) {
    if ($script:deathSource3745) {
        Save-Once 'death-native.json' $script:deathSource3745
        $script:deathSource3745 = $null
    }
    Save-Once 'death-request.json' $Request
    while ($true) {
        try {
            $receipt = Post 'death' $Request
            break
        } catch {
            if (-not $RoguelikePrepared -or -not (Test-DndRglikeRoleUnavailable3745 $_)) { throw }
            # Retry only the submission. The native evidence and request were
            # each saved once before entering this loop.
            Wait-DndRglikeRole3745 $RoguelikePrepared 'death'
        }
    }
    if ($receipt.matchId -cne $Request.matchId -or $receipt.state -cne 'aborted' -or
        $receipt.outcome -cne 'death' -or $receipt.characterUnchanged -ne $true -or
        $receipt.planHash -cne $Request.planHash -or $receipt.generation -ne $Request.generation) {
        throw 'Unexpected death acknowledgement'
    }
    Save-Once 'death-receipt.json' $receipt
    return $receipt
}
