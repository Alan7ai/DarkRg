$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$runtime = Join-Path $root 'runtime'
$dep = Get-Content -Raw -LiteralPath (Join-Path $runtime 'lower-floor-3744/deployment-hashes.json') | ConvertFrom-Json
$files = @($dep.path | Where-Object { $_ -like '*.ps1' }) + @('runtime/Test-Range3744.ps1')
foreach ($path in $files) {
    $errors = $null
    $tokens = $null
    $null = [Management.Automation.Language.Parser]::ParseFile((Join-Path $root $path),[ref]$tokens,[ref]$errors)
    if ($errors.Count) { throw "$path $($errors[0].Message)" }
}
$units = @('TwoModuleSelectedRole3744.cs','RuntimeInputGraphScanner.cs','TutorialItemDecoder3033.cs','TutorialSnapshotReader3035.cs')
Add-Type -Path @($units | ForEach-Object { Join-Path $runtime $_ })
$identity=[byte[]]::new(32)
$identity[0]=1
$identity[8]=3
$identity[16]=171
$block=[byte[]]::new(1560)
$block[0]=1
$block[4]=33
$block[8]=205
$block[9]=11
$block[10]=1
$observed=[SelectedRoleRecord748]::DecodeGradeSample3744($identity,$block,$identity)
if ($observed.generation -ne 3 -or $observed.matchKey -cne ('ab'+('00'*15)) -or $observed.catalog -cne '00000021' -or
    [BitConverter]::ToUInt32([Convert]::FromBase64String($observed.observations),0) -ne 68557) {
    throw '3744 grade observation schema mismatch'
}
$changed=[byte[]]$identity.Clone()
$changed[8]=4
if ($null -ne [SelectedRoleRecord748]::DecodeGradeSample3744($identity,$block,$changed)) {throw 'Mixed grade snapshot'}
. (Join-Path $runtime 'Watch-CryptMonsterRegistry3744.ps1')
$sampleRoot = [IO.Directory]::CreateTempSubdirectory('dnd3744-observer-').FullName
$slot = Join-Path $sampleRoot 'identity.sav'
$key = 'ab' * 16
$first = Join-Path $sampleRoot "actor-identity-1-$key.sav"
$second = Join-Path $sampleRoot "actor-identity-2-$key.sav"
try {
    $watch = New-CryptMonsterRegistryWatch3744
    $watch.Entry = @{CapturedAt=[datetime]::UtcNow.AddDays(-1)}
    $scan = "GVAS ActorIdentityScan3744 | match=$key | generation={0} | phase=0"
    foreach ($gen in 1,2) {
        [IO.File]::WriteAllText($slot,($scan -f $gen))
        [IO.File]::SetLastWriteTimeUtc($slot,[datetime]::UtcNow.AddMinutes(-10+$gen))
        Save-DndActorIdentity3744 $sampleRoot $slot $watch
    }
    if ([IO.File]::ReadAllText($first) -cne ($scan -f 1) -or [IO.File]::ReadAllText($second) -cne ($scan -f 2)) {
        throw 'Actor diagnostics mixed two rounds'
    }
    [IO.File]::WriteAllText($slot,($scan -f 1)+' stale')
    [IO.File]::SetLastWriteTimeUtc($slot,[datetime]::UtcNow.AddDays(-2))
    Save-DndActorIdentity3744 $sampleRoot $slot $watch
    if ([IO.File]::ReadAllText($first) -cne ($scan -f 1)) { throw 'Stale actor diagnostics accepted' }
} finally {
    foreach ($file in $slot,$first,$second) { [IO.File]::Delete($file) }
    [IO.Directory]::Delete($sampleRoot)
}
foreach ($variant in '3715','3724') {
    $path = Join-Path $root "framework/server/candidate-controller-3744/Watch-TwoModuleObservation3744-$variant.ps1"
    $src = Get-Content -Raw -LiteralPath $path
    foreach ($name in 'Read-DndPlayerDeath3744','Complete-DndPlayerDeath3744','death_preserved_entry_inventory') {
        if (-not $src.Contains($name)) { throw "Missing death handler in $variant" }
    }
    if ($src -match '\$cfg\.layoutReplay|TwoModuleSelectedRole3740|Get-LootClientManifest3740|CryptMonsterRegistry3743') { throw "Stale controller $variant" }
    # 3715 is the legacy LOD probe. The 3744 deployment rejects MonsterLod3715.
    $binding = if ($variant -eq '3724') { @('TwoModuleSelectedRole3744.cs','Get-LootClientManifest3744.ps1') } else { @('TwoModuleSelectedRole3715.cs') }
    foreach ($required in (@($binding) + @('Watch-CryptMonsterRegistry3744','Build-TutorialInventoryEnvelope3744.cjs','Initialize-DndCourierJournal3744','Assert-DndConsumedLayout3744'))) {
        if (-not $src.Contains($required)) { throw "Missing $variant controller dependency $required" }
    }
}
function Get-DndTestBody3744([string]$file,[string]$name) {
    $tree=[Management.Automation.Language.Parser]::ParseFile($file,[ref]$null,[ref]$null)
    $function=$tree.Find({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name},$true)
    if ($null -eq $function) { throw "Missing function $name" }
    return [scriptblock]::Create($function.Extent.Text)
}
& {
    $watcher=Join-Path $root 'framework/server/candidate-controller-3744/Watch-TwoModuleObservation3744-3724.ps1'
    . (Get-DndTestBody3744 $watcher 'Test-DndExitedRead3744')
    $missing=[int]::MaxValue
    $errorOnExit=$null
    try { $null=[Diagnostics.Process]::GetProcessById($missing) } catch { $errorOnExit=$_.Exception }
    if (-not $errorOnExit -or -not (Test-DndExitedRead3744 $errorOnExit $missing)) { throw 'PID exit unrecognized' }
    if ((Test-DndExitedRead3744 $errorOnExit $PID) -or
        (Test-DndExitedRead3744 ([InvalidOperationException]::new('identity mismatch')) $missing)) {
        throw 'Controller failure mistaken for process exit'
    }
    . (Get-DndTestBody3744 (Join-Path $runtime 'Use-TutorialRoomCandidate3744.ps1') 'Assert-Idle')
    $clientRoot=Join-Path $runtime 'client'
    $simulation=@{calls=0;always=$false}
    function Get-CimInstance($class) {
        if ($class -cne 'Win32_Process') { throw 'Unexpected process query' }
        if (++$simulation.calls -eq 1 -or $simulation.always) {
            [pscustomobject]@{Name='DungeonCrawler.exe';ExecutablePath=$null}
        }
    }
    Assert-Idle
    if ($simulation.calls -ne 2) { throw 'Process identity was not checked again' }
    $simulation.always=$true
    try { Assert-Idle; throw 'Deployment allowed while identity still unknown' }
    catch { if ($_.Exception.Message -notmatch '^Game process identity unavailable') { throw } }
}
Write-Output "3744 checked $($files.Count) PowerShell sources and compiled $($units.Count) observer sources, including exit races"
