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
