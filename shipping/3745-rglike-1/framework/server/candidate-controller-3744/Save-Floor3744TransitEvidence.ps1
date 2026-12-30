function Save-DndBoundEvidence3745([string]$Directory, $Source) {
    if (-not $Directory -or -not $Source.matchId -or -not $Source.sourceGeneration) { return }
    try {
        $archiver = Join-Path $PSScriptRoot '../Archive-Round3745.cjs'
        $attempt = & $node $archiver $Directory ([string]$Source.sourceGeneration) 2>&1
        if ($LASTEXITCODE -ne 0) { throw ($attempt | Out-String) }
    } catch {
        Write-Warning ('3745 diagnostic copy unavailable ' + $_.Exception.Message)
    }
}

function Save-Floor3744TransitEvidence([string]$Directory, $FinalRequest) {
    $source = Join-Path $dndRuntime3744 'lower-floor-3744/client-profile/Saved/SaveGames/DNDCryptTransit3728.sav'
    $archive = Join-Path $Directory 'crypt-transit-3744.sav'
    if ((Test-Path -LiteralPath $archive) -or -not (Test-Path -LiteralPath $source -PathType Leaf)) { return }

    $staging = $archive + '.new'
    try {
        $entryFile = Join-Path $Directory 'entry-request.json'
        if (-not (Test-Path -LiteralPath $entryFile -PathType Leaf)) {
            $entryFile = Join-Path $Directory 'entry-resume-request.json'
        }
        $entry = Get-Content -LiteralPath $entryFile -Raw | ConvertFrom-Json -DateKind String
        if ($entry.matchId -cne $FinalRequest.matchId -or $entry.characterId -cne $FinalRequest.characterId) {
            throw 'Transit archive received capture data from a different round'
        }
        $enteredAt = ([DateTimeOffset]$entry.capture.capturedAt).UtcDateTime
        $returnedAt = ([DateTimeOffset]$FinalRequest.capture.capturedAt).UtcDateTime
        $before = Get-Item -LiteralPath $source
        if ($before.LastWriteTimeUtc -lt $enteredAt -or $before.LastWriteTimeUtc -ge $returnedAt) { return }

        $bytes = [IO.File]::ReadAllBytes($before.FullName)
        $after = Get-Item -LiteralPath $source
        if ($after.Length -ne $before.Length -or $after.LastWriteTimeUtc -ne $before.LastWriteTimeUtc -or
            $bytes.Length -ne $before.Length) { throw 'Transit SaveGame changed while reading' }
        $record = [Text.Encoding]::ASCII.GetString($bytes)
        if (-not $record.StartsWith('GVAS', [StringComparison]::Ordinal) -or
            $record -cnotmatch '(?:room-arrive|room-stable|crypt-arrive) [0-9]') { return }

        [IO.File]::WriteAllBytes($staging, $bytes)
        [IO.File]::SetLastWriteTimeUtc($staging, $before.LastWriteTimeUtc)
        [IO.File]::Move($staging, $archive)
    } catch {
        Write-Warning ('3744 transit archive failed: ' + $_.Exception.Message)
    } finally {
        if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -ErrorAction SilentlyContinue }
    }
}
