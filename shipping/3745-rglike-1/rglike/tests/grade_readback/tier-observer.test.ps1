$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot '../../../runtime'
Add-Type -Path @((Join-Path $runtime 'RuntimeInputGraphScanner.cs'),(Join-Path $runtime 'TwoModuleSelectedRole3744.cs'))
. (Join-Path $runtime 'Watch-CryptMonsterRegistry3744.ps1')
$key = [byte[]]::new(32)
$key[0] = 1
$key[8] = 17
$entry = @{MatchId='f005ba11-a000-4a00-a000-000000000001'}
$digest = [Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($entry.MatchId))
[array]::Copy($digest,0,$key,16,16)
$block = [byte[]]::new(1560)
$block[0] = 1
$difficulty = [byte[]]::new(16)
$difficulty[0] = 1
$difficulty[7] = 128
function New-TestGradeFrame([byte]$Tier) {
    $difficulty[15] = $Tier
    $grades = [SelectedRoleRecord748]::DecodeGradeSample3744($key,$block,$key,$null,$null,$difficulty)
    return @{round=17;grades=$grades}
}
$low = 'grade-catalog-rglike.json'
$high = 'grade-catalog.json'
foreach ($tier in 1,2,3) {
    $prepared = @{matchId=$entry.MatchId; sourceGeneration=17; roundMode='rglike'; rglike=@{tier=$tier}}
    $frame = New-TestGradeFrame $tier
    $name = Get-DndGradeCatalog3745 $frame $entry $prepared
    if ($name -cne @($low,$high,$high)[$tier-1]) { throw 'Wrong tier catalog' }
    if ($frame.grades.rglTier3745 -ne $tier) { throw 'Missing tier' }
    if ($tier -eq 3) {
        if ($frame.grades.nightmare3745 -cne 'AQAAAAAAAIA=') { throw 'Wrong bitmap ordering' }
        $hash = node -e "process.stdout.write(require('crypto').createHash('sha256').update(JSON.stringify(require(process.argv[1]).floors)).digest('hex'))" (Join-Path $PSScriptRoot '../../ruins/nightmare.json')
        if ($frame.grades.nightmareMap3745 -cne $hash) { throw 'Nightmare order changed' }
    } elseif ($frame.grades.ContainsKey('nightmare3745')) { throw 'Unexpected bitmap' }
}
if (Get-DndGradeCatalog3745 (New-TestGradeFrame 2) $entry $prepared) { throw 'Tier conflict accepted' }
if (Get-DndGradeCatalog3745 (New-TestGradeFrame 3) @{MatchId='wrong'} $prepared) { throw 'Stale sample accepted' }
$ordinary = @{matchId=$entry.MatchId;sourceGeneration=17}
foreach ($name in $high,$low) {
    $frame = New-TestGradeFrame 3
    if ((Get-DndGradeCatalog3745 $frame $entry $ordinary) -cne $name) { throw 'Wrong whole-floor catalog' }
    if ($frame.grades.ContainsKey('nightmare3745') -or $frame.grades.ContainsKey('rglTier3745')) { throw 'Whole-floor digest leaked' }
    $ordinary.dungeonDifficulty='normal'
}
$other = $key.Clone()
$other[8]++
if ($null -ne [SelectedRoleRecord748]::DecodeGradeSample3744($key,$block,$other,$null,$null,$difficulty)) { throw 'Torn sample accepted' }
Write-Output 'Synthetic grade observer and catalog checks passed'
