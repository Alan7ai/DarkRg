# A second entry in the same process can replace the live SaveGame. Archive
# stable, changed observations under their own round-plan identity first.
function Save-DndActorIdentity3744([string]$RoundDirectory, [string]$Slot, $State) {
    try {
        $file = Get-Item -LiteralPath $Slot -ErrorAction SilentlyContinue
        if (-not $file -or $file.LastWriteTimeUtc -lt $State.Entry.CapturedAt -or
            $file.LastWriteTimeUtc -eq $State.LastIdentityUtc -or $file.Length -gt 2MB) { return }
        $bytes = [IO.File]::ReadAllBytes($Slot)
        $after = Get-Item -LiteralPath $Slot
        if ($file.LastWriteTimeUtc -ne $after.LastWriteTimeUtc -or
            $file.Length -ne $after.Length -or $bytes.Length -ne $file.Length) { return }
        $text = [Text.Encoding]::ASCII.GetString($bytes)
        if (-not $text.StartsWith('GVAS', [StringComparison]::Ordinal)) { return }
        if ($text -cnotmatch 'ActorIdentityScan3744 \| match=([a-f0-9]{32}) \| generation=([0-9]{1,10}) \|') { return }
        $archive = Join-Path $RoundDirectory ("actor-identity-{0}-{1}.sav" -f $Matches[2],$Matches[1])
        [IO.File]::WriteAllBytes($archive,$bytes)
        $State.LastIdentityUtc = $after.LastWriteTimeUtc
    } catch [IO.IOException] {
        # The editor/runtime can still be publishing this file. Retry later.
    }
}

# The station reuses one reply slot, including when the page closes. Preserve
# changed, stable samples only. These observations are never replayed or used
# to decide whether a sale succeeded.
function Save-DndBoothObservation3745([string]$RoundDirectory, [string]$Profile, $State, $Prepared) {
    try {
        if ($Prepared.roundMode -cne 'rglike' -or -not $State.Entry.MatchId -or
            $Prepared.matchId -cne $State.Entry.MatchId -or [int]$Prepared.sourceGeneration -le 0) { return }
        if (-not $State.BoothKey) {
            $hash = [Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($State.Entry.MatchId))
            $State.BoothKey = [Convert]::ToHexString($hash,0,16).ToLowerInvariant()
        }
        $key = $State.BoothKey
        $slot = Join-Path $Profile "DNDRglBoothAck3745_$key.sav"
        $file = [IO.FileInfo]::new($slot)
        if (-not $file.Exists -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            $file.LastWriteTimeUtc -lt $State.Entry.CapturedAt -or $file.LastWriteTimeUtc -eq $State.LastBoothUtc -or
            $file.Length -lt 128 -or $file.Length -gt 16KB) { return }
        $bytes = [byte[]]::new($file.Length)
        $stream = [IO.File]::Open($slot,'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
        try { $stream.ReadExactly($bytes,0,$bytes.Length) } finally { $stream.Dispose() }
        $after = [IO.FileInfo]::new($slot)
        if (-not $after.Exists -or $after.LastWriteTimeUtc -ne $file.LastWriteTimeUtc -or $after.Length -ne $file.Length) { return }
        $text = [Text.Encoding]::ASCII.GetString($bytes)
        $generation = [string][int]$Prepared.sourceGeneration
        # First three narrow FStrings must identify this receipt, match and generation.
        $prefix = "DND3745.RglBooth.Receipt.1`0$([char]($key.Length + 1))`0`0`0$key`0$([char]($generation.Length + 1))`0`0`0$generation`0"
        if (-not $text.StartsWith('GVAS',[StringComparison]::Ordinal) -or
            -not $text.Contains($prefix) -or -not $text.EndsWith("None`0`0`0`0`0",[StringComparison]::Ordinal)) { return }
        $path = Join-Path $RoundDirectory ("merchant-{0}-{1}-{2}.sav" -f $generation,$key,$file.LastWriteTimeUtc.Ticks)
        $copy = [IO.File]::Open($path,'CreateNew','Write','None')
        try { $copy.Write($bytes,0,$bytes.Length) } finally { $copy.Dispose() }
        $State.LastBoothUtc = $file.LastWriteTimeUtc
    } catch {
        # An observation can be missed without interrupting the game or registry watch.
    }
}

function New-CryptMonsterRegistryWatch3744 {
    @{
        Entry = $null
        NextCheckUtc = [DateTime]::MinValue
        NextRegistryUtc = [DateTime]::MinValue
        LastIdentityUtc = [DateTime]::MinValue
        LastBoothUtc = [DateTime]::MinValue
        BoothKey = $null
        LastCheckedSave = [DateTime]::MinValue
        Recorded = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
        ReportedError = $false
    }
}

function Test-DndGradeOwner3745($Timeline, $Entry, $Prepared) {
    if ($null -eq $Timeline.grades -or -not $Entry.MatchId -or
        $Entry.MatchId -cne $Prepared.matchId -or -not $Prepared.sourceGeneration -or
        $Timeline.round -ne $Prepared.sourceGeneration -or
        $Timeline.grades.generation -ne $Prepared.sourceGeneration) { return $false }
    $digest=[System.Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($Entry.MatchId))
    return $Timeline.grades.matchKey -ceq [Convert]::ToHexString($digest,0,16).ToLowerInvariant()
}

function Get-DndGradeCatalog3745($Timeline, $Entry, $Prepared) {
    $owned = Test-DndGradeOwner3745 $Timeline $Entry $Prepared
    $grades = $Timeline.grades
    if (-not $owned -or $Prepared.roundMode -cne 'rglike') {
        if ($null -ne $grades) {
            [void]$grades.Remove('rglTier3745')
            [void]$grades.Remove('nightmare3745')
        }
        if (-not $owned) { return }
        if ($Prepared.dungeonDifficulty -ceq 'normal') { return 'grade-catalog-rglike.json' }
        return 'grade-catalog.json'
    }
    $tier = $grades['rglTier3745']
    if ($null -eq $tier -or $tier -eq 0) { $tier = 1 }
    if ($tier -notin 1,2,3 -or ($null -ne $Prepared.rglike.tier -and $Prepared.rglike.tier -ne $tier)) {
        $grades['rglTierConflict3745'] = $true
        return
    }
    if ($tier -eq 3) {
        # SHA256 of JSON.stringify(nightmare.json.floors), in bit order.
        $grades['nightmareMap3745'] = '5b9e7d395a01f36039713e4665696e26915daf508525bac028211cd6f0538fad'
    }
    if ($tier -eq 1) { return 'grade-catalog-rglike.json' }
    return 'grade-catalog.json'
}

function Watch-CryptMonsterRegistry3744([string]$RoundDirectory, [int]$ClientId, [long]$ClientStartTicks, $State, $SelectedRound) {
    $now = [DateTime]::UtcNow
    if ($now -lt $State.NextCheckUtc) { return }
    $State.NextCheckUtc = $now.AddSeconds(2)
    try {
        if (-not $State.Entry) {
            foreach ($name in 'entry-request.json','entry-resume-request.json') {
                $entryPath = Join-Path $RoundDirectory $name
                if (Test-Path -LiteralPath $entryPath -PathType Leaf) {
                    $entry = Get-Content -LiteralPath $entryPath -Raw | ConvertFrom-Json -DateKind String
                    $State.Entry = [ordered]@{
                        MatchId = [string]$entry.matchId
                        CapturedAt = ([DateTimeOffset]$entry.capture.capturedAt).UtcDateTime
                    }
                    break
                }
            }
            if (-not $State.Entry) { return }
        }

        $identity = Join-Path $PSScriptRoot 'lower-floor-3744/client-profile/Saved/SaveGames/DNDActorIdentity3744.sav'
        Save-DndActorIdentity3744 $RoundDirectory $identity $State
        Save-DndBoothObservation3745 $RoundDirectory ([IO.Path]::GetDirectoryName($identity)) $State $SelectedRound
        if ($now -ge $State.NextRegistryUtc) {
            $State.NextRegistryUtc = $now.AddSeconds(10)
            $sample = [TutorialSnapshotReader3035]::ReadAllSword3350($ClientId, $ClientStartTicks)
            $incomplete = 0; $behavior = @{}; $phase = @{}
            foreach ($actor in $sample.actors) {
                if ($actor.nativeInitCompleted -ne 1) { $incomplete++ }
                $behavior[[string]$actor.behaviorStatus]++
                $phase[[string]$actor.phaseStatus]++
            }
            $timeline = [ordered]@{matchId=$State.Entry.MatchId;capturedUtc=$now.ToString("o");round=$sample.round;
                count=$sample.count;capacity=$sample.capacity;overflow=$sample.overflow;invalidated=$sample.invalidated;
                incomplete=$incomplete;behavior=$behavior;phase=$phase;grades=$sample["grades"]}
            $gradePath=Join-Path $RoundDirectory "grade-catalog.json"
            $gradeName=Get-DndGradeCatalog3745 $timeline $State.Entry $SelectedRound
            if ($gradeName -and -not [IO.File]::Exists($gradePath)) {
                $sourceGrade=Join-Path $PSScriptRoot "lower-floor-3744/native/$gradeName"
                $catalog=([IO.File]::ReadAllText($sourceGrade) | ConvertFrom-Json).catalogHash
                if ($sample["grades"]["catalog"] -ceq $catalog.Substring(0,8)) {
                    [IO.File]::Copy($sourceGrade,$gradePath,$false)
                }
            }
            $line=$timeline | ConvertTo-Json -Compress -Depth 4
            [IO.File]::AppendAllText((Join-Path $RoundDirectory "registry-timeline.jsonl"), $line + [Environment]::NewLine)
        }
        $slot = Join-Path $PSScriptRoot 'lower-floor-3744/client-profile/Saved/SaveGames/DNDCryptTransit3728.sav'
        $file = Get-Item -LiteralPath $slot -ErrorAction SilentlyContinue
        if (-not $file -or $file.LastWriteTimeUtc -lt $State.Entry.CapturedAt -or $file.Length -gt 2MB) { return }
        if ($file.LastWriteTimeUtc -eq $State.LastCheckedSave) { return }
        $bytes = [IO.File]::ReadAllBytes($file.FullName)
        $after = Get-Item -LiteralPath $slot
        if ($after.LastWriteTimeUtc -ne $file.LastWriteTimeUtc -or $after.Length -ne $file.Length -or $bytes.Length -ne $file.Length) { return }
        $save = [Text.Encoding]::ASCII.GetString($bytes)
        if (-not $save.StartsWith('GVAS', [StringComparison]::Ordinal)) { return }

        $events = @{
            RuinsTransit = '@room-stable [0-9]'
            CryptArrival = '@crypt-arrive [0-9]'
            InfernoWindowReady = '@inferno-window-ready [0-9]'
            InfernoArrival = '@inferno-arrive [0-9]'
            CryptTutorialActor = 'CryptMonsterAppearance=/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/[^\x00]+ \| class=DCTutorialDummyCharacterBase \|'
            CatacombTutorialActor = 'CryptMonsterAppearance=/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Edge/Catacomb/[^\x00]+ \| class=DCTutorialDummyCharacterBase \|'
        }
        $new = @(foreach ($marker in 'RuinsTransit','CryptArrival','InfernoWindowReady','InfernoArrival','CryptTutorialActor','CatacombTutorialActor') {
            if (-not $State.Recorded.Contains($marker) -and $save -cmatch $events[$marker]) { $marker }
        })
        if ($new.Count) {
            $snapshot = [TutorialSnapshotReader3035]::ReadAllSword3350($ClientId, $ClientStartTicks)
            if (-not $snapshot.world -or $snapshot.capacity -ne 512) { throw 'Expected an initialized 512-slot monster registry' }
            $record = [ordered]@{
                status = 'same_round_registry'
                matchId = $State.Entry.MatchId
                capturedUtc = [DateTime]::UtcNow.ToString('o')
                saveModifiedUtc = $file.LastWriteTimeUtc.ToString('o')
                milestones = $new
                registry = [ordered]@{
                    round = $snapshot.round
                    count = $snapshot.count
                    capacity = $snapshot.capacity
                    overflow = $snapshot.overflow
                    invalidated = $snapshot.invalidated
                }
            }
            $json = $record | ConvertTo-Json -Compress -Depth 4
            [IO.File]::AppendAllText((Join-Path $RoundDirectory 'crypt-monster-registry.jsonl'), $json + [Environment]::NewLine)
            foreach ($marker in $new) { [void]$State.Recorded.Add($marker) }
        }
        $State.LastCheckedSave = $file.LastWriteTimeUtc
    } catch {
        if (-not $State.ReportedError) {
            $State.ReportedError = $true
            $errorRecord = [ordered]@{ status = 'registry_sample_unavailable'; capturedUtc = [DateTime]::UtcNow.ToString('o'); reason = $_.Exception.GetBaseException().Message }
            try {
                $json = $errorRecord | ConvertTo-Json -Compress
                [IO.File]::AppendAllText((Join-Path $RoundDirectory 'crypt-monster-registry.jsonl'), $json + [Environment]::NewLine)
            } catch { Write-Verbose $_.Exception.Message }
        }
    }
}
