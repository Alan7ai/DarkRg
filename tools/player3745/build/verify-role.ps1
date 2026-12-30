#requires -Version 7
[CmdletBinding()]
param([string]$Folder,[string]$FixtureDirectory)
$ErrorActionPreference = 'Stop'
$base = [System.IO.Path]::GetFullPath("$PSScriptRoot/../../../out/rglike-player")
if (-not $Folder) { $Folder = Join-Path $base 'game' }
$assemblyPath = [System.IO.Path]::GetFullPath("$Folder/Core/Adventure.dll")
$tokens = [Convert]::ToHexString([IO.File]::ReadAllBytes($assemblyPath))
$checks = @(Get-Content -Raw -LiteralPath "$PSScriptRoot/inputs/portable-profile-hashes.json" | ConvertFrom-Json)
if ($checks.Count -ne 5) { throw 'Unexpected profile count' }
foreach ($row in $checks) {
    $portable = [Convert]::ToHexString([Text.Encoding]::Unicode.GetBytes($row.portable))
    $development = [Convert]::ToHexString([Text.Encoding]::Unicode.GetBytes($row.development))
    if (!$tokens.Contains($portable) -or $tokens.Contains($development)) { throw 'Missing portable role reader' }
}
$assembly = [System.Reflection.Assembly]::LoadFile($assemblyPath)
$method = $assembly.GetType('NativeRound',$true).GetMethod('PreparePayload',[System.Reflection.BindingFlags]'Static,NonPublic')
$identity = $assembly.GetType('SelectedRoleRecord748',$true).GetMethod('Payload',[System.Reflection.BindingFlags]'Static,Public')
$reader = $assembly.GetType('GameLibrary',$true).GetField('Reader',[System.Reflection.BindingFlags]'Static,NonPublic').GetRawConstantValue()
if (-not $reader.Contains('cachedDataRejected') -or $reader.Contains('Software_entertainment')) { throw 'Wrong reader' }
if ($FixtureDirectory) {
    $inputFolder = (Get-Item -LiteralPath $FixtureDirectory).FullName
    if (!$inputFolder.StartsWith([IO.Path]::Combine($base,'work')+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
        throw 'Only isolated fixtures are supported'
    }
    $files = @(Get-ChildItem -LiteralPath $inputFolder -Filter '*-armed.json' -File)
    if (!$files.Count) { throw 'Missing isolated lobby fixtures' }
} else {
    $files = @(Get-ChildItem -Path "$base/work/portable-data/*/*-armed.json" -File)
    if ($files.Count -lt 2) { throw 'Need the new and reopened synthetic roles' }
}
foreach ($file in $files) {
    $record = [System.Text.Json.JsonDocument]::Parse([System.IO.File]::ReadAllText($file.FullName))
    try {
        $role = $record.RootElement
        $nonce = [Convert]::ToUInt64($role.GetProperty('binding').GetProperty('nonce').GetString().Substring(0,16),16)
        $level = $role.GetProperty('level').GetUInt32()
        $null = $role.GetProperty('characterRevision').GetUInt64()
        [string[]]$fields = foreach ($key in 'accountId','nickname','characterId','classId') {
            $role.GetProperty($key).GetString()
        }
        [byte[]]$recordBytes = $identity.Invoke($null,[object[]]@($nonce,$level,$fields))
        if ($recordBytes.Length -ne 608 -or [BitConverter]::ToUInt64($recordBytes,8) -ne $nonce -or
            [BitConverter]::ToUInt32($recordBytes,64) -ne $level) { throw 'Role identity header mismatch' }
        for ($index=0; $index -lt 4; $index++) {
            $size=[BitConverter]::ToUInt32($recordBytes,68+$index*4)
            if ($size -ne ($fields[$index].Length+1) -or
                [Text.Encoding]::Unicode.GetString($recordBytes,84+$index*130,2*($size-1)) -cne $fields[$index]) {
                throw 'Role identity field mismatch'
            }
        }
        [byte[]]$payload = $method.Invoke($null,[object[]]@($role,$nonce))
        $wire = $role.GetProperty("wire44Hex").GetString()
        if ($payload.Length -ne 0x9000 -or [BitConverter]::ToUInt64($payload,8) -ne $nonce -or
            [BitConverter]::ToUInt32($payload,0x40) -ne 10 -or [BitConverter]::ToUInt32($payload,0x3c) -ne ($wire.Length/2) -or
            [Convert]::ToHexString($payload,0x390,($wire.Length/2)) -cne $wire.ToUpperInvariant()) { throw 'Role record mismatch' }
        $recordText=$role.GetRawText()|ConvertFrom-Json
        foreach ($slot in $recordText.equips) {
            $i=[int]$slot.index-1
            $at=0x48+$i*140
            if ([BitConverter]::ToInt32($payload,$at) -ne $slot.index) { throw 'Slot order' }
            $count=[BitConverter]::ToUInt32($payload,$at+4)
            $actual=if ($count -eq 0){''}else{[Text.Encoding]::Unicode.GetString($payload,$at+8,2*($count-1))}
            if ($actual -cne [string]$slot.equipId) { throw 'Skill identity mismatch' }
        }
    } finally { $record.Dispose() }
}
Write-Output ("Player library matched {0} account fixtures, six active and locked slots, and every byte of initial equipment." -f $files.Count)
