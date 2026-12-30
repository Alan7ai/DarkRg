param([Parameter(Mandatory)][string]$SessionDirectory,[Parameter(Mandatory)][datetime]$LaunchAfterUtc,[switch]$ResumeBeforePrepare,[switch]$ResumeBackendPublished,[switch]$ResumeCapturedEntry,[switch]$ResumePublishedInput,[bool]$RepeatRounds=$false,[bool]$FollowSelection=$false,[bool]$NativeMonsterClasses=$false,[bool]$MimicPointTest=$false,[bool]$ExpandedMonsters=$false,[bool]$MummyAsyncInitialization=$false,[ValidateSet(3461,3466,3473,3477,3479,3542,3549,3582,3585,3591,3592,3593,3595,3596,3611,3613,3617,3621,3652,3656,3657,3660,3661,3663)][int]$MummyAsyncVersion=3461,[switch]$NativeBluePedestal,[switch]$SelectedCharacterName,[switch]$RuinsSky,[switch]$HighRollerMonsters,[switch]$Ruins3x3,[switch]$Ruins5x5,[switch]$RuinsMonster512,[switch]$RuinsNav512,[switch]$RuinsCullRefresh,[switch]$Ruins2x2,[switch]$RuinsNearby,[switch]$RuinsNearbyTrace,[switch]$SkipOptionalMonsterDiagnostics,[switch]$MapStashJeweler3704,[switch]$HighRollerLoot,[Parameter(Mandatory)][ValidateRange(1,65535)][int]$CourierBackendPort)

$ErrorActionPreference='Stop'
$dndRuntime3744 = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../runtime'))
$sharedRuntime3744=[IO.Path]::GetFullPath((Join-Path $dndRuntime3744 '../../../runtime'))
if($MapStashJeweler3704 -and (-not $RuinsCullRefresh -or $Ruins2x2 -or $RuinsNearby -or $RuinsNearbyTrace -or -not $SkipOptionalMonsterDiagnostics)){throw '3704 requires the full 5x5 parent without nearby experiments or optional diagnostics'}
if($RuinsSky -and (-not $SelectedCharacterName -or -not $MummyAsyncInitialization -or $MummyAsyncVersion -ne 3661 -or -not $FollowSelection -or $NativeBluePedestal)){throw 'Ruins sky requires the selected-name fixed 3661 candidate'}
if($RuinsNearbyTrace -and -not $RuinsNearby){throw 'Nearby access-violation trace requires the 3698 experiment parent'}
if($RuinsNearby -and (-not $RuinsCullRefresh -or $Ruins2x2 -or -not $SkipOptionalMonsterDiagnostics)){throw 'Nearby experiment requires the reviewed full 5x5 parent without optional diagnostics'}
if($Ruins2x2 -and -not $RuinsCullRefresh){throw '2x2 comparison requires the reviewed refreshed parent'}
if($RuinsCullRefresh -and -not $RuinsNav512){throw 'Cull refresh requires the reviewed 3690 parent'}
if($RuinsNav512 -and -not $RuinsMonster512){throw 'Navigation capacity candidate requires the reviewed 512-monster parent'}
if($RuinsMonster512 -and -not $Ruins5x5){throw 'Expanded monster registry requires the reviewed 5x5 layout'}
if($Ruins5x5 -and ($Ruins3x3 -or -not $HighRollerMonsters)){throw 'Select only one reviewed Ruins layout with its monster-grade parent'}
if($Ruins3x3 -and -not $HighRollerMonsters){throw 'Eight-module Ruins requires the reviewed monster-grade parent'}
if($HighRollerMonsters -and -not $RuinsSky){throw 'Monster grade 3021 requires the reviewed Ruins sky candidate'}
if($NativeBluePedestal -and (-not $MummyAsyncInitialization -or $MummyAsyncVersion -ne 3661)){throw 'Native blue pedestal requires the fixed 3661 candidate'}
if($SelectedCharacterName -and (-not $MummyAsyncInitialization -or $MummyAsyncVersion -ne 3661 -or -not $FollowSelection)){throw 'Selected character name requires the fixed 3661 candidate with current role selection'}
if(($ResumeBeforePrepare -and $ResumeBackendPublished) -or (($ResumeBeforePrepare -or $ResumeBackendPublished) -and ($ResumeCapturedEntry -or $ResumePublishedInput))){throw 'Choose one resume mode'}

$node=(Get-Command node.exe -CommandType Application -ErrorAction Stop).Source

if(-not (Test-Path -LiteralPath $node)){throw 'Existing backend Node runtime unavailable'}

$project=Split-Path $dndRuntime3744 -Parent
. (Join-Path $PSScriptRoot '../Watch-CourierJournal3744.ps1')
. (Join-Path $PSScriptRoot '../Watch-Death3744.ps1')
. (Join-Path $project 'rglike/controller/Watch-RglikeSettlement3745.ps1')
if (-not $ResumeCapturedEntry) { Initialize-DndCourierJournal3744 }
. (Join-Path $PSScriptRoot 'Save-Floor3744TransitEvidence.ps1')
. (Join-Path $PSScriptRoot 'Wait-StartedRound3744.ps1')
. (Join-Path $dndRuntime3744 'Watch-CryptMonsterRegistry3744.ps1')
$abandonReader3745 = Join-Path $PSScriptRoot 'Read-Abandon3745.cjs'

$session=[IO.Path]::GetFullPath($SessionDirectory)

$prefix=[IO.Path]::GetFullPath((Join-Path $dndRuntime3744 'runs'))+'\'

if(-not $session.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){throw 'Session outside controlled runs'}

$statusPath=Join-Path $session 'inventory-controller-status.json'

function Test-DndExitedRead3744([Exception]$failure,[int]$clientId) {
 if ($failure.GetBaseException() -isnot [ArgumentException]) { return $false }
 try { $active = [Diagnostics.Process]::GetProcessById($clientId) }
 catch [ArgumentException] { return $true }
 $active.Dispose()
 return $false
}
function Save-State($phase,$detail){
 $status=[ordered]@{Utc=[datetime]::UtcNow.ToString('o');Phase=$phase;Detail=$detail;AutomaticInput=$false}
 $json=($status|ConvertTo-Json -Depth 20)+[Environment]::NewLine
 $bytes=[Text.UTF8Encoding]::new($false).GetBytes($json)
 $temp=Join-Path ([IO.Path]::GetDirectoryName($statusPath)) ('.inventory-status-pending-'+[guid]::NewGuid().ToString('N'))
 $stream=[IO.File]::Open($temp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try {
  try{$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
  for($attempt=0;;$attempt++){
   try{[IO.File]::Move($temp,$statusPath,$true);break}
   catch {
    $failure=$_.Exception.GetBaseException()
    # Move can return access denied (5) while a reader denies FileShare.Delete.
    if($attempt -ge 20 -or $failure.HResult -notin (0x80070005,0x80070020,0x80070021)){throw}
    Start-Sleep -Milliseconds 50
   }
  }
 }finally{if([IO.File]::Exists($temp)){[IO.File]::Delete($temp)}}
}

$roundDirectory=$session

$minimumGeneration=1

$expectedHash=if($RuinsNearbyTrace){'1faeeb55d89760ed5505ce923f17710540a5bf381e7baaf259d3937a90f5c94e'}elseif($RuinsNearby){'3ce6c03707f90beebbc7a10d79c5930855a72661fd3766f7ecc7860d5e602a09'}elseif($Ruins2x2){'69cdf82c69292fbe6bc67ff3344e09194f13043cbb18c325c17f0d029018fe70'}elseif($RuinsCullRefresh){'754328d123b1edd7829f75e54ad0a1854e8b04f87725263fdbc1c723c14f47fe'}elseif($RuinsNav512){'e98dcc6982ab5a28b985f62eacad9b11fac09cbf39d2572cf4cb84805fde573b'}elseif($RuinsMonster512){'bb324761862a379b790144c4eba47f2f1320ef63ef2e7e96872e9c294ad5e33f'}elseif($Ruins5x5){'00c5c2ae16b98a143822636f513431358cb5ebc29e8e950b0260874491281236'}elseif($Ruins3x3){'19a9b4c5b00d2b720becee3f887dd27c35b703b064f7cd49a60d4e56118e6872'}elseif($HighRollerMonsters){'b29c061e88294bd764b1894f7bd475f90bfa55179bce23ccda7d507a757644be'}elseif($RuinsSky){'65a08eaadad8fec4c3cc28a97a32bb0a8c86effeb1d854e3432d9abb57c6bc53'}elseif($SelectedCharacterName -and $NativeBluePedestal){'f7aed2bb94c7d4969759a79b91dbd97e5a791487ef28bb6656c07301acff5f8f'}elseif($SelectedCharacterName){'213df9b94fc5094175f2e1661711912b89ac813f20c514f524e0713be4dcace1'}elseif($NativeBluePedestal){'a0f56e879ab2f782fe764fa8994e202cb6e9c9b52bc27aca1d6b53933a8a4f04'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3663){'198db6676f8d4c8fc02a21f48c866f826a4e4d867621a3b86b4d233eb7b684f8'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3661){'b17fb990bfa8bd194ffcb5a8999a95db0d5b540106d21a85f8168eabc6b3e588'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3660){'8e9283ed2baa95a1b58086bf8dde448c2c9c5122a5c199e1cdb54fa29557dff2'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3657){'e5d102383a3b4cdf139a179eec2043c2e74b959f1d897da5e5b23370dc1b63bf'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3656){'2bcc71c820214115352405a0c7cebf2ad54bdf44955a99a4b1246da543164bfc'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3652){'a19172268ec18eae55ccc15814ce526aac8d1048d9fd6abdb2a86d12244f0294'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3621){'92db44285b576506fa59aff7481f0ff6be2518007b6141a501ced34f25e21846'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3617){'81e79fa81edc7a71cf7e81e9947c295373daeb0013d322cb6cff4f817a749a13'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3613){'53c922df5a8bca03a87f3987d26aa7b94ae6eec2d207b4ef122fbd2981b55867'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3611){'2497a5dcfb548d6203dd46b6760c175188bf91663d90ee25a2f8417c7f71b19f'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3596){'14bb1ea4e5d734c46dfcfd65ac8a76047c6f411db3d00bd6f2849cb863a86e5f'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3595){'85401d6cbf29db618a3da2a18729597abb8a2a61292cc2d816e0d685f66850d1'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3593){'a04f73217c7db207c6720370a7d323b546fc6971704435aeb3e205d44fedc0fc'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3592){'0baa616a31a7173fd18dbc9c3f3a9eece6048b6b054c60ccb773fe8c40b7a4d8'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3591){'ebc66daaa1df06e3a6734011155cd3fa45b73810013a42b7dee4dc9d7cc655f5'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3585){'bf9efcc357a73e40353718396da962b15c8f4fe9296021009a50d4ec3251149e'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3582){'2623c45c884f3eef6e439394cda8df244dc88d18e6bb3b55184855eb810c3edd'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3549){'b352f489fd386f9c6130f73e6a92ee2d82c976af3d40fa42b066e5c3bb6f3ca3'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3542){'fa6fc10c331c118e2d49b08f11d1e635f67611c94a5ec740aaaba4b0f02d8618'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3479){'7a80de812ea981a10903af46c1bc931e3b703d4159e0eaef5682b2a2a8cc4a28'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3477){'a631f01a0f72bf27da1df391648b5e3777b77c283de73cee834f2b85a79cdbc2'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3473){'70a9c1842f9e60956a6fb05ca822716f0e45d7d269429dc548690ad463cf8e24'}elseif($MummyAsyncInitialization -and $MummyAsyncVersion -eq 3466){'ab0bbf809dd1deb756231c90a8194c84366692ddf29a8007430f0b970875b1c3'}elseif($MummyAsyncInitialization){'170d40bb63460943a1645492d847f355b4e72ffc8f4322cedf438d09d0f5aa53'}elseif($ExpandedMonsters){'40c91bcbf1fec67807885f2009f9edcd103cf721f1d283dfcaf7f2788cd39ebd'}elseif($MimicPointTest){'1e49f732617d46d804d9bd7bcf3ff4d866820842c7628e75f54d7d941c6c04e4'}elseif($NativeMonsterClasses){'7205ee545ce6f73c71d1c7b39af0c89cb0cbf74884e2d7e955527691698b6082'}elseif($FollowSelection){'bd74129d17bcdd664ad2a3fd4ddb6b083593e94460884abe78e6857541507c86'}elseif($RepeatRounds){'d99dae39c37356efab992eebdf37f2a03fdde81ff1ad17a2414cb857a754fe41'}else{'9aa28ed4c4c292bb6f74e64aae3f0e1f65ba57097c56e488d1c26f8bf1577586'}

if($MapStashJeweler3704){
 . (Join-Path $sharedRuntime3744 'JewelerFeatureCandidate.ps1')
 $featureManifest=Get-DndJewelerFeature
 if($featureManifest.client.sha256 -notmatch '^[a-fA-F0-9]{64}$'){throw '3704 client hash is not frozen'}
 $expectedHash=[string]$featureManifest.client.sha256
}
if($HighRollerLoot){
 $lootManifest=& (Join-Path $dndRuntime3744 'Get-LootClientManifest3744.ps1')
 if($lootManifest.client.sha256 -notmatch '^[a-fA-F0-9]{64}$'){throw '3714 loot client hash is not frozen'}
 $expectedHash=[string]$lootManifest.client.sha256
}

function Save-Once($name,$data){
 # A reader must see either the complete evidence or an absent document,
 # including if the controller exits between the write and the HTTP post.
 $destination=Join-Path $roundDirectory $name
 $temp=Join-Path $roundDirectory ('.pending-'+[guid]::NewGuid().ToString('N'))
 $bytes=[Text.UTF8Encoding]::new($false).GetBytes(($data|ConvertTo-Json -Depth 40 -Compress))
 $stream=[IO.File]::Open($temp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try {
  try{$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
  [IO.File]::Move($temp,$destination)
 }finally{if([IO.File]::Exists($temp)){[IO.File]::Delete($temp)}}
}

function Test-DndAbandonFinalEmpty3745($Snapshot) {
    if ($Snapshot.status -cne 'not_captured' -or $Snapshot.complete -ne $false -or
        $null -eq $Snapshot.nativeSequence -or $Snapshot.nativeSequence -ne 0 -or
        $null -eq $Snapshot.nativeStatus -or $Snapshot.nativeStatus -ne 0) { return $false }
    $escape = $Snapshot.escapeObservation
    return ($escape.status -ceq 'edge_not_observed' -or
        ($escape.status -ceq 'native_edge_returned' -and $escape.accepted -eq 0 -and $escape.finalStatus -eq 0))
}

function Read-DndAbandon3745($Snapshot) {
    if (-not (Test-DndAbandonFinalEmpty3745 $Snapshot)) { return }
    $slot = Get-Item -LiteralPath (Join-Path $courierSaveDirectory3744 'DNDAbandon3745.sav') -ErrorAction SilentlyContinue
    if (-not $slot -or $slot.LastWriteTimeUtc -lt $entryCapturedAt) { return }
    $output = & $node $abandonReader3745 observe $session $roundDirectory ([string]$prepared.sourceGeneration) $courierSaveDirectory3744 $firewallRun 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Warning ('Abandonment evidence could not be read: ' + ($output | Out-String).Trim())
        return
    }
    $request = ($output -join '') | ConvertFrom-Json -DateKind String
    if (-not $request) { return }
    if ($request.matchId -cne $prepared.matchId -or $request.accountId -cne $prepared.accountId -or
        $request.characterId -cne $prepared.characterId -or $request.generation -ne $prepared.sourceGeneration) {
        throw 'Abandonment evidence belongs to a different published round'
    }
    return $request
}

function Post-DndAbandonControl3745($Operation, $Body) {
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        try { return (Post $Operation $Body) }
        catch {
            $failure = $_.Exception.GetBaseException()
            $retryable = $failure -is [Net.Http.HttpRequestException] -or
                $failure -is [TimeoutException] -or $failure -is [OperationCanceledException] -or
                $_.ErrorDetails.Message -match 'One authenticated current selection is required'
            if (-not $retryable -or $attempt -eq 3) { throw }
            Start-Sleep -Milliseconds (500 * $attempt)
        }
    }
}

function Complete-DndAbandon3745($Request) {
    Save-Once 'abandon-request.json' $Request
    $receipt = Post-DndAbandonControl3745 'abandon' $Request
    if ($receipt.matchId -cne $Request.matchId -or $receipt.state -cne 'aborted' -or
        $receipt.outcome -cne 'abandon' -or $receipt.characterUnchanged -ne $true -or
        $receipt.matchKey -cne $Request.matchKey -or $receipt.planHash -cne $Request.planHash -or
        $receipt.generation -ne $Request.generation) { throw 'Unexpected abandonment acknowledgement' }
    Save-Once 'abandon-receipt.json' $receipt
    return $receipt
}

$resumeMutex=$null
if($ResumeBeforePrepare -or $ResumeBackendPublished){
 $resumeMutex=[Threading.Mutex]::new($false,('LocalDND-ResumePrepare-'+(Split-Path $session -Leaf)))
 $resumeHeld=$false
 try{$resumeHeld=$resumeMutex.WaitOne(0)}catch [Threading.AbandonedMutexException]{$resumeHeld=$true}
 if(-not $resumeHeld){$resumeMutex.Dispose();throw 'A pre-prepare resume is already attached'}
}

try{

 if(-not $ResumeCapturedEntry -and -not $ResumePublishedInput){

 if($ResumeBeforePrepare -or $ResumeBackendPublished){
  if($MummyAsyncVersion -ne 3656 -or -not $MummyAsyncInitialization -or -not $FollowSelection -or -not $RepeatRounds){throw 'Resume requires exact 3656 watcher settings'}
  $prior=Get-Content -LiteralPath $statusPath -Raw|ConvertFrom-Json -DateKind String
  $expectedPrior=if($ResumeBackendPublished){'Pre-prepare resume refused after publication or entry|A different or stale match is active'}else{'A different or stale match is active'}
  if($prior.Phase -ne 'stopped_no_further_writes' -or $prior.Detail.Error -notmatch $expectedPrior){throw 'Expected failed pre-prepare status required'}
  foreach($name in @('prepared.json','publication.json','source-consumed.json','entry-receipt.json')){
   if(Test-Path -LiteralPath (Join-Path $session $name)){throw 'Pre-prepare resume refused after publication or entry'}
  }
  if(-not $ResumeBackendPublished -and ((Test-Path -LiteralPath (Join-Path $session 'native-current-input.bin')) -or @(Get-ChildItem -LiteralPath $session -Filter 'prepared-source-*.json').Count)){throw 'Unexpected source publication'}
  $cfg=Get-Content -LiteralPath (Join-Path $session 'controller-configuration.json') -Raw|ConvertFrom-Json -DateKind String
  $firewallRun=[IO.Path]::GetFullPath($cfg.firewallRun)
  if(-not $firewallRun.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -or (Split-Path $firewallRun -Leaf) -notlike 'FirewallStartup-*'){throw 'Owned firewall run required'}
  $owned=Get-Content -LiteralPath (Join-Path $firewallRun 'owned-client-process.json') -Raw|ConvertFrom-Json -DateKind String
  $ownedStart=([datetimeoffset]$owned.StartUtc).UtcDateTime
  $process=Get-Process -Id $owned.ProcessId -ErrorAction Stop
  $expectedPath=Join-Path $sharedRuntime3744 'client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe'
  if($cfg.binding.runId -ne (Split-Path $session -Leaf) -or $cfg.binding.clientPid -ne $owned.ProcessId -or
     ([datetimeoffset]$cfg.binding.clientStartUtc).UtcDateTime -ne $ownedStart -or $process.StartTime.ToUniversalTime() -ne $ownedStart -or
     $process.Path -ne $expectedPath -or $owned.Executable -ne $expectedPath -or $owned.SHA256 -ne $expectedHash -or
     (Get-FileHash -LiteralPath $expectedPath -Algorithm SHA256).Hash -ne $expectedHash -or
     -not $cfg.enabled -or -not $cfg.liveInputEnabled -or -not $cfg.followSelection -or -not $cfg.repeatRounds -or ($MapStashJeweler3704 -and -not $cfg.layoutInputEnabled)){
   throw 'Resume process/session identity mismatch'
  }
  $nativeNonce=[uint64]$cfg.nativeNonce
  if(-not $nativeNonce){throw 'Resume native nonce missing'}
 }else{
 Save-State 'waiting_owned_client' $null

 $deadline=[datetime]::UtcNow.AddMinutes(5);$owned=$null

 while([datetime]::UtcNow -lt $deadline){

  foreach($dir in @(Get-ChildItem (Join-Path $dndRuntime3744 'runs') -Directory -Filter 'FirewallStartup-*'|Where-Object {$_.LastWriteTimeUtc -ge $LaunchAfterUtc}|Sort-Object LastWriteTimeUtc -Descending)){

   $file=Join-Path $dir.FullName 'owned-client-process.json'

   if(-not (Test-Path $file)){continue}

   $row=Get-Content $file -Raw|ConvertFrom-Json -DateKind String

   if(([datetimeoffset]$row.StartUtc).UtcDateTime -lt $LaunchAfterUtc -or $row.SHA256 -ne $expectedHash){continue}

   $process=Get-Process -Id $row.ProcessId -ErrorAction SilentlyContinue

   if(-not $process -or $process.Path -ne $row.Executable -or $process.StartTime.ToUniversalTime().Ticks -ne ([datetimeoffset]$row.StartUtc).UtcDateTime.Ticks){continue}

   $owned=$row;$firewallRun=$dir.FullName;break

  }

  if($owned){break};Start-Sleep -Milliseconds 500

 }

 if(-not $owned){throw 'No new owned3032 client receipt within launch window'}

 $role=@()
 if(-not $FollowSelection){
  $registry=Get-Content (Join-Path $dndRuntime3744 'playable-loop-test-character.json') -Raw|ConvertFrom-Json
  $role=@($registry.registeredCharacters|Where-Object {$_.nickname -eq 'ExampleHero'})
  if($role.Count -ne 1 -or $role[0].characterId -eq $registry.protectedCharacterId){throw 'Dedicated registered test role unavailable'}
 }

 $nonceHex=[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLowerInvariant()

 $nativeNonce=[uint64]::Parse($nonceHex.Substring(0,16),[Globalization.NumberStyles]::HexNumber)

 if($nativeNonce -eq 0){throw 'Zero native nonce refused'}

 $cfg=[ordered]@{version=3032;enabled=$true;liveInputEnabled=$true;repeatRounds=$RepeatRounds;followSelection=$FollowSelection;token=[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLowerInvariant();binding=[ordered]@{version=1;runId=(Split-Path $session -Leaf);clientPid=[int]$owned.ProcessId;clientStartUtc=([datetimeoffset]$owned.StartUtc).ToString('o');nonce=$nonceHex};nativeNonce=$nativeNonce.ToString();accountId=$(if(-not $FollowSelection){$role[0].accountId});characterId=$(if(-not $FollowSelection){$role[0].characterId});firewallRun=$firewallRun}

 if($MapStashJeweler3704){
  $cfg.layoutInputEnabled=$true
  if($FollowSelection -and $RepeatRounds -and $env:DND_LOCAL_HIGHROLLER_ENTRY_3713 -ceq '1'){$cfg.startOnClick=$true}
  # Use the current match key for both floor plans.
 }
 Save-Once 'controller-configuration.json' $cfg
 }

 $headers=@{'x-dnd-inventory-control'=$cfg.token}

 function Post($op,$body){Invoke-DndInventoryController3744 $CourierBackendPort $headers $op $body}

 Add-Type -Path @((Join-Path $dndRuntime3744 'TwoModuleSelectedRole3744.cs'),(Join-Path $dndRuntime3744 'RuntimeInputGraphScanner.cs'),(Join-Path $dndRuntime3744 'TutorialItemDecoder3033.cs'),(Join-Path $dndRuntime3744 'TutorialSnapshotReader3035.cs'))

 if($FollowSelection){Save-State 'waiting_authenticated_role_selection' $null}else{Save-State 'waiting_manual_ExampleHero_selection' @{Nickname=$role[0].nickname}}

 $prepared=$null
 $startOnClick=($cfg.startOnClick -eq $true)
 $initialClickPublication=$startOnClick -and -not $ResumeBackendPublished

 if($ResumeBackendPublished){
  $generation=& $node (Join-Path $project 'framework/launch/Read-TutorialBackendPublication3744.cjs') $session
  if($LASTEXITCODE -ne 0 -or $generation -notmatch '^[1-9][0-9]*$'){throw 'Read-only backend publication validation failed'}
  $prepared=Get-Content -LiteralPath (Join-Path $session ('prepared-source-'+$generation+'.json')) -Raw|ConvertFrom-Json -DateKind String
  $ticks=([datetimeoffset]$owned.StartUtc).UtcDateTime.Ticks
  $route=[SelectedRoleRecord748]::InspectTutorialSourceRoute3656($owned.ProcessId,$ticks,$nativeNonce,(Join-Path $session 'native-current-input.bin'),[string]$prepared.matchId)
  if($route.Generation -and $route.Generation -ne [uint64]$generation){throw 'Client source generation differs from backend publication'}
 }else{
 while(Get-Process -Id $owned.ProcessId -ErrorAction SilentlyContinue){

  try{

   # Restart on each poll so the timings exclude waiting for login or a selection.
   if($initialClickPublication){$stageTimer=[Diagnostics.Stopwatch]::StartNew()}
   $selection=if($FollowSelection){Post 'selection' @{}}else{@{accountId=$cfg.accountId;characterId=$cfg.characterId}}
   if($initialClickPublication){$timingMs=[ordered]@{Selection=$stageTimer.ElapsedMilliseconds};$stageTimer.Restart()}

   $prepared=if($startOnClick){Post 'arm' $selection}else{Post 'prepare' $selection}
   if($initialClickPublication){$timingMs.Arm=$stageTimer.ElapsedMilliseconds;$stageTimer.Restart()}

   break

  }catch{

   # Only the expected pre-login/current-selection wait is retryable. Preserve

   # other failures instead of looping through malformed or unsupported data.

   if($_.ErrorDetails.Message -notmatch 'One authenticated current selection is required'){throw}

  }

  Start-Sleep -Milliseconds 500

 }

 }
 if(-not $prepared){
  if($startOnClick){Save-State 'client_exited_in_lobby' @{LastMatchId=$null};return}
  throw 'Client exited before current selection publication'
 }
 if($startOnClick -and ($prepared.matchId -or $prepared.sourceGeneration)){throw 'Lobby arm unexpectedly contains a prepared match'}

 if(-not $ResumeBackendPublished -and -not $startOnClick){Save-Once 'prepared.json' $prepared}

 $slots=@($prepared.equips|Sort-Object index)

 if($slots.Count -ne 6){throw 'Six native equipped slots required'}

 for($i=0;$i -lt 6;$i++){if($slots[$i].index -ne $i+1 -or $slots[$i].type -ne $(if($i -lt 4){1}else{2})){throw 'Native equipped slot/type mismatch'}}

 $wire=[Convert]::FromHexString($prepared.wire44Hex)

 $loadout=[SelectedRoleRecord748]::LoadoutPayload($nativeNonce,[uint32]$prepared.gender,$wire,@($prepared.items).Count,[int[]]@($slots.index),[string[]]@($slots|ForEach-Object {$_.equipId}))

 $ticks=([datetimeoffset]$owned.StartUtc).UtcDateTime.Ticks

 if($initialClickPublication){$timingMs.Payload=$stageTimer.ElapsedMilliseconds;$stageTimer.Restart()}
 if($startOnClick){
  $hash=[SelectedRoleRecord748]::PublishTutorialRouteForStart3053($owned.ProcessId,$ticks,$nativeNonce,[uint32]$prepared.level,[uint64]$prepared.characterRevision,[string[]]@($prepared.accountId,$prepared.nickname,$prepared.characterId,$prepared.classId),$loadout,(Join-Path $session 'native-current-input.bin'))
 }elseif(-not $ResumeBackendPublished -or $route.Pristine){
 $hash=[SelectedRoleRecord748]::PublishTutorial3053($owned.ProcessId,$ticks,$nativeNonce,[uint32]$prepared.level,[uint64]$prepared.characterRevision,[string[]]@($prepared.accountId,$prepared.nickname,$prepared.characterId,$prepared.classId),$loadout,(Join-Path $session 'native-current-input.bin'),[string]$prepared.matchId)

 }
 if($ResumeBackendPublished){
  Save-Once 'backend-publication-adoption.json' @{BackendGeneration=[uint64]$generation;NativeInputPublished=$route.Pristine;RoleRecordSHA256=$hash;InitialRouteStatus=$route.Status;NativeConsumed='unknown';ClientPID=$owned.ProcessId}
 }else{
  $publication=@{RoleRecordSHA256=$hash;NativeConsumed='unknown';ClientPID=$owned.ProcessId}
  if($initialClickPublication){
   $stageTimer.Stop()
   $timingMs.Publish=$stageTimer.ElapsedMilliseconds
   $publication.TimingMs=$timingMs
  }
  Save-Once 'publication.json' $publication
  if($initialClickPublication){
   $routeAck=Post 'route-ready' @{
    accountId=$prepared.accountId;characterId=$prepared.characterId
    runId=$cfg.binding.runId;clientPid=$cfg.binding.clientPid;roleRecordSHA256=$hash
   }
   if($routeAck.ready -isnot [bool] -or $routeAck.ready -ne $true){throw 'Lobby route publication was not acknowledged'}
  }
 }

 if($startOnClick){
  Save-State 'lobby_ready' @{Nickname=$prepared.nickname}
  $selectedAccount=$prepared.accountId
  $prepared=Wait-DndStartedRound3744 $session $cfg.binding $nativeNonce $minimumGeneration $selectedAccount $owned
  if(-not $prepared){Save-State 'client_exited_in_lobby' @{LastMatchId=$null};return}
  Save-Once 'prepared.json' $prepared
  $minimumGeneration=[uint64]$prepared.sourceGeneration
  Save-State 'start_published_waiting_native_entry' @{MatchId=$prepared.matchId;SourceGeneration=$minimumGeneration}
 }else{
  Save-State 'ready_for_manual_tutorial_entry' @{Nickname=$prepared.nickname;MatchId=$prepared.matchId;Items=$prepared.items}
 }

 $entryDone=$false;$finalDone=$false;$sourceAdopted=$false;$preparedPath=if($ResumeBackendPublished -or $startOnClick){Join-Path $session ('prepared-source-'+$prepared.sourceGeneration+'.json')}else{Join-Path $session 'prepared.json'}

 }else{

 $cfg=Get-Content (Join-Path $session 'controller-configuration.json') -Raw|ConvertFrom-Json -DateKind String
 $startOnClick=($cfg.startOnClick -eq $true)

 $firewallRun=$cfg.firewallRun

 $owned=Get-Content (Join-Path $firewallRun 'owned-client-process.json') -Raw|ConvertFrom-Json -DateKind String

 if($cfg.binding.runId -ne (Split-Path $session -Leaf) -or $cfg.binding.clientPid -ne $owned.ProcessId){throw 'Resume process/session identity mismatch'}

 $ticks=([datetimeoffset]$owned.StartUtc).UtcDateTime.Ticks;$nativeNonce=[uint64]$cfg.nativeNonce

 $headers=@{'x-dnd-inventory-control'=$cfg.token}

 function Post($op,$body){Invoke-DndInventoryController3744 $CourierBackendPort $headers $op $body}

 Add-Type -Path @((Join-Path $dndRuntime3744 'TwoModuleSelectedRole3744.cs'),(Join-Path $dndRuntime3744 'RuntimeInputGraphScanner.cs'),(Join-Path $dndRuntime3744 'TutorialItemDecoder3033.cs'),(Join-Path $dndRuntime3744 'TutorialSnapshotReader3035.cs'))

 if($ResumePublishedInput){
  $publication=Get-Content (Join-Path $session 'publication.json') -Raw|ConvertFrom-Json
  if($publication.ClientPID -ne $owned.ProcessId){throw 'Published process mismatch'}
  $preparedPath=Join-Path $session 'prepared.json'
  $prepared=Get-Content $preparedPath -Raw|ConvertFrom-Json
  $entryDone=$false;$finalDone=$false;$sourceAdopted=$false
  if($startOnClick){$minimumGeneration=[uint64]$prepared.sourceGeneration;Save-State 'start_published_waiting_native_entry' @{MatchId=$prepared.matchId;SourceGeneration=$minimumGeneration;RecoveredPublication=$true}}else{Save-State 'ready_for_manual_tutorial_entry' @{Nickname=$prepared.nickname;RecoveredPublication=$true}}
 }else{
 $consumed=Get-Content (Join-Path $session 'source-consumed.json') -Raw|ConvertFrom-Json -DateKind String

 $source=[TutorialSnapshotReader3035]::ReadSource3053($owned.ProcessId,$ticks,$nativeNonce)

 if($source.status -ne 100 -or $source.generation -ne $consumed.SourceGeneration){throw 'Resume consumed-source mismatch'}
 if($cfg.layoutInputEnabled){Assert-DndConsumedLayout3744 $node $session $source.generation}

 $preparedPath=Join-Path $session ('prepared-source-'+$source.generation+'.json')

 $prepared=Get-Content $preparedPath -Raw|ConvertFrom-Json -DateKind String

 $json=& $node (Join-Path $project 'tools/Build-TutorialInventoryEnvelope3744.cjs') (Join-Path $session 'controller-configuration.json') $preparedPath (Join-Path $session 'entry-native.json')

 if($LASTEXITCODE -ne 0){throw 'Resume envelope construction failed'}

 $request=$json|ConvertFrom-Json -DateKind String

 Save-Once 'entry-resume-request.json' $request

 $receipt=Post 'entry' $request;Save-Once 'entry-receipt.json' $receipt

 $entryCapturedAt=([datetimeoffset]$request.capture.capturedAt).UtcDateTime
 $entryDone=$true;$finalDone=$false;$sourceAdopted=$true

 Save-State 'entry_verified_waiting_accepted_blue_exit' @{MatchId=$prepared.matchId;Pawn=$request.capture.playerKey;ItemCount=@($request.capture.items).Count;Resumed=$true}
 }

 }

 $swordFollowProcess=$null

 $swordObservationDone=$false;$swordObservationAttempts=0;$swordFunctionalSamples=0;$swordNextSampleUtc=[datetime]::MinValue
 $portalObserved=$false
 $faultObserved=$false
 $fixedStageObserved=$false
 $fixedPortalsObserved=$false
 $navSamples=-1;$gradeRows=-1;$navNext=[datetime]::MinValue
 $cryptRegistryWatch=New-CryptMonsterRegistryWatch3744

 while(Get-Process -Id $owned.ProcessId -ErrorAction SilentlyContinue){
  if($HighRollerLoot -and $entryDone -and -not $finalDone){
   Watch-CryptMonsterRegistry3744 $roundDirectory $owned.ProcessId $ticks $cryptRegistryWatch $prepared
  }
  if($MummyAsyncVersion -eq 3663 -and $entryDone -and [datetime]::UtcNow -ge $navNext){
   $navNext=[datetime]::UtcNow.AddSeconds(2)
   try {
    $observation=[SelectedRoleRecord748]::ReadSeam3663($owned.ProcessId,$ticks,$false,$true,$true)
    if($observation.SampleCount -gt $navSamples -or $observation.GradeCount -gt $gradeRows){
     Save-Once ("seam-observation-3663-{0}-{1}.json" -f $observation.SampleCount,$observation.GradeCount) $observation
     $navSamples=$observation.SampleCount;$gradeRows=$observation.GradeCount
    }
   } catch {
    Write-Verbose ("Optional seam observation unavailable: " + $_.Exception.Message)
   }
  }
  if(-not $MapStashJeweler3704 -and $MummyAsyncVersion -in @(3661,3663) -and -not $fixedPortalsObserved){
   try {
    $layout=[SelectedRoleRecord748]::ReadFixed3661($owned.ProcessId,$ticks)
    if($layout.Stage -ge 4 -and -not $fixedStageObserved){
     Save-Once 'native-layout-3661.json' $layout
     $fixedStageObserved=$true
    }
    if($layout.Stage -in @(5,7) -or ($layout.BathResult -eq 2 -and $layout.StablesResult -eq 2)){
     Save-Once 'native-layout-3661-terminal.json' $layout
     $fixedPortalsObserved=$true
    }
   } catch {
    if($entryDone){throw}
   }
  }
  if($MummyAsyncVersion -eq 3660 -and -not $faultObserved){
   $fault=[SelectedRoleRecord748]::ReadFault3660($owned.ProcessId,$ticks)
   if($fault.Status -ge 2){
    Save-Once 'native-fault-3660.json' $fault
    $faultObserved=$true
   }
  }
  if($MummyAsyncVersion -in @(3656,3657) -and $entryDone -and -not $portalObserved){
   try {
    $portalSample=if($MummyAsyncVersion -eq 3657){[SelectedRoleRecord748]::ReadPortalCopy($owned.ProcessId,$ticks)}else{[SelectedRoleRecord748]::ReadPortal3656($owned.ProcessId,$ticks)}
    Save-Once "native-portal-$MummyAsyncVersion.json" $portalSample
   } catch {
    Save-Once "native-portal-$MummyAsyncVersion-error.json" @{Error=$_.Exception.GetBaseException().Message}
   }
   $portalObserved=$true
  }

  if($NativeMonsterClasses -and -not $SkipOptionalMonsterDiagnostics -and $entryDone -and -not $swordObservationDone){

   $swordObservationAttempts++

   try{

    $swordTrace=[TutorialSnapshotReader3035]::ReadSwordNativeInit3194($owned.ProcessId,$ticks)

    $combatReady=$swordTrace.combatInitNow -and $swordTrace.combatInitNow.status -eq 'same_selected_sword' -and $swordTrace.combatInitNow.specCount -gt 0 -and $swordTrace.combatInitNow.finishRaw -eq 1

    if($combatReady -or $swordObservationAttempts -ge 60){

     Save-Once 'sword-native-init-3372-observed.json' $swordTrace

     $swordObservationDone=$true

    }

   }catch{

    if($swordObservationAttempts -ge 60){

     Save-Once 'sword-native-init-3372-observation-error.json' @{Error=($_|Out-String)}

     $swordObservationDone=$true

    }

   }

  }

  # Bounded same-sword HP/initialization timeline for manual actions. No input.

  if($NativeMonsterClasses -and -not $SkipOptionalMonsterDiagnostics -and $entryDone -and $swordFunctionalSamples -lt 600 -and [datetime]::UtcNow -ge $swordNextSampleUtc){

   $swordFunctionalSamples++;$swordNextSampleUtc=[datetime]::UtcNow.AddSeconds(1)

   try{

    $sample=[TutorialSnapshotReader3035]::ReadSwordNativeInit3194($owned.ProcessId,$ticks)

    $sample|ConvertTo-Json -Depth 12 -Compress|Add-Content -LiteralPath (Join-Path $roundDirectory 'sword-functional-samples.jsonl') -Encoding utf8

   }catch{

    @{Utc=[datetime]::UtcNow.ToString('o');Status='unknown';Error=($_|Out-String)}|ConvertTo-Json -Compress|Add-Content -LiteralPath (Join-Path $roundDirectory 'sword-functional-samples.jsonl') -Encoding utf8

   }

  }

  if(-not $sourceAdopted){

   try{$inputTrace=[SelectedRoleRecord748]::ReadTutorialTrace3032($owned.ProcessId,$ticks)}catch{if(Test-DndExitedRead3744 $_.Exception $owned.ProcessId){break};if($_.Exception.Message -match 'trace changing'){Start-Sleep -Milliseconds 500;continue};throw}

   $inputStatus=[BitConverter]::ToUInt64($inputTrace,32)

   if($inputStatus -in @(2,3,4,5,70)){

    Save-Once 'native-source-rejected.json' ([TutorialSnapshotReader3035]::ReadSource3053($owned.ProcessId,$ticks,$nativeNonce))

    throw ('Selected producer rejected current source: '+$inputStatus)

   }

   if([BitConverter]::ToUInt64($inputTrace,88) -lt $minimumGeneration){Start-Sleep -Milliseconds 500;continue}

   if($inputStatus -eq 6 -and [BitConverter]::ToUInt64($inputTrace,64) -eq 1){

    $source=[TutorialSnapshotReader3035]::ReadSource3053($owned.ProcessId,$ticks,$nativeNonce)

    $generation=[BitConverter]::ToUInt64($inputTrace,88)

    if($source.status -ne 100 -or $source.generation -ne $generation){throw 'Native current-source consumption mismatch'}
    if($cfg.layoutInputEnabled){Assert-DndConsumedLayout3744 $node $session $generation}

    $preparedPath=Join-Path $session ('prepared-source-'+$generation+'.json')

    $latest=Get-Content -LiteralPath $preparedPath -Raw|ConvertFrom-Json -DateKind String

    if(((-not $FollowSelection) -and ($latest.matchId -ne $prepared.matchId -or $latest.characterId -ne $prepared.characterId)) -or $latest.accountId -ne $prepared.accountId -or $latest.characterRevision -ne $source.characterRevision -or $latest.equipmentRevision -ne $source.equipmentRevision){throw 'Consumed source does not match the bound match/character/revisions'}

    if($FollowSelection -and $latest.matchId -ne $prepared.matchId){

     $roundDirectory=Join-Path $session ('round-'+$latest.matchId)

     $null=New-Item -ItemType Directory -Path $roundDirectory -Force

    }

    $prepared=$latest;@{Source=$source;Binding=$cfg.binding;SourceGeneration=$generation}|ConvertTo-Json -Depth 20|Out-File (Join-Path $session 'source-consumed.json') -Encoding utf8 -NoClobber;$sourceAdopted=$true

   }

  }

  $rglikeRound3745=$prepared.roundMode -ceq 'rglike'
  $playerDeath3744=$null
  $abandon3745=$null
  if($entryDone -and $sourceAdopted){$playerDeath3744=Read-DndPlayerDeath3744 $node $session $prepared $courierSaveDirectory3744}
  if($playerDeath3744){
   $receipt=if($rglikeRound3745){Complete-DndPlayerDeath3744 $playerDeath3744 $prepared}else{Complete-DndPlayerDeath3744 $playerDeath3744}
  }else{
  try{$snapshot=[TutorialSnapshotReader3035]::ReadSnapshot($owned.ProcessId,$ticks,$nativeNonce,$entryDone)}catch{if(Test-DndExitedRead3744 $_.Exception $owned.ProcessId){break};throw}
  if($entryDone -and -not $rglikeRound3745 -and -not (Update-DndCourierJournal3744 -BeforeExtraction:$snapshot.complete)){
   Start-Sleep -Milliseconds 500
   continue
  }

  # A complete native capture includes the escape observation. Persist the
  # inventory first, so an accepted edge never precedes its available items.
  $archiveEdge=$entryDone -and $snapshot.escapeObservation.status -eq 'native_edge_returned' -and -not(Test-Path (Join-Path $roundDirectory 'escape-call-observation.json'))
  if($archiveEdge -and (-not $rglikeRound3745 -or -not $snapshot.complete)){Save-Once 'escape-call-observation.json' $snapshot.escapeObservation}

  if($snapshot.status -eq 'native_capture_rejected'){Save-Once 'native-capture-rejected.json' $snapshot;throw ('Native capture rejected: '+$snapshot.nativeStatus)}

  if($snapshot.complete){
   if($entryDone -and $rglikeRound3745 -and $snapshot.escapeObservation.status -ceq 'edge_in_progress'){
    Start-Sleep -Milliseconds 125
    continue
   }

   if(-not $entryDone){

    $initialization=[TutorialSnapshotReader3035]::ReadInitialization3044($owned.ProcessId,$ticks,$nativeNonce)

    $initialization|ConvertTo-Json -Depth 10|Set-Content (Join-Path $roundDirectory 'native-initialization-latest.json')

    if(-not $initialization.complete){

     if(($initialization.baseStatus -gt 0 -and $initialization.baseStatus -ne 100) -or ($initialization.psStatus -gt 0 -and $initialization.psStatus -ne 100)){throw 'Native selected initialization rejected; no inventory publication'}

     Start-Sleep -Milliseconds 500;continue

    }

    if($initialization.basePawn -ne $snapshot.pawn -or $initialization.enumPawn -ne $snapshot.pawn){throw 'Native role initialization and inventory snapshot belong to different Pawns'}

   }

   $name=if($entryDone){'final'}else{'entry'};Save-Once ($name+'-native.json') $snapshot
   if($archiveEdge -and $rglikeRound3745){Save-Once 'escape-call-observation.json' $snapshot.escapeObservation}

   if(-not $entryDone){

    $proofJson=& (Join-Path $dndRuntime3744 'ui-automation/Invoke-NormalWorldMemoryInputProbe.ps1') -RunDirectory $firewallRun -ClientPid $owned.ProcessId -ObserveOnly

    $proof=($proofJson -join [Environment]::NewLine)|ConvertFrom-Json -DateKind String

    if($proof.ProcessId -ne $owned.ProcessId -or $proof.ClientSHA256 -ne $expectedHash -or

       ([datetimeoffset]$proof.ProcessStartUtc).UtcDateTime.Ticks -ne $ticks -or $proof.Mode -ne 'observe_only'){

     throw 'Possessed player proof has different process identity'

    }

    Save-Once 'entry-possession-proof.json' $proof

    if([uint64]::Parse($proof.Pawn.Substring(2),[Globalization.NumberStyles]::HexNumber) -ne [uint64]::Parse($snapshot.pawn.Substring(2),[Globalization.NumberStyles]::HexNumber)){throw 'Snapshot Pawn differs from current possessed player'}

   }

   if(-not $sourceAdopted){throw 'Native snapshot arrived without identified current source'}

   $json=& $node (Join-Path $project 'tools/Build-TutorialInventoryEnvelope3744.cjs') (Join-Path $session 'controller-configuration.json') $preparedPath (Join-Path $roundDirectory ($name+'-native.json'))

   if($LASTEXITCODE -ne 0){throw 'Native envelope construction failed'}

   $request=$json|ConvertFrom-Json -DateKind String
   if($entryDone -and $rglikeRound3745){
    $dispatch3745=Complete-DndRglikeFinal3745 $node $session $preparedPath $prepared $roundDirectory $courierSaveDirectory3744 $request
    $playerDeath3744=$dispatch3745.death
    $receipt=$dispatch3745.receipt
   }else{
    Save-Once ($name+'-request.json') $request
    if($entryDone){Save-Floor3744TransitEvidence $roundDirectory $request}
    $op=if($entryDone){'extract'}else{'entry'};$receipt=Post $op $request;Save-Once ($name+'-receipt.json') $receipt
   }
  }elseif($startOnClick -and $cfg.layoutInputEnabled -and $entryDone -and $sourceAdopted){
   $candidateAbandon3745=Read-DndAbandon3745 $snapshot
   if($candidateAbandon3745){
    try{$latestFinal=[TutorialSnapshotReader3035]::ReadSnapshot($owned.ProcessId,$ticks,$nativeNonce,$true)}catch{if(Test-DndExitedRead3744 $_.Exception $owned.ProcessId){break};throw}
    if(-not (Test-DndAbandonFinalEmpty3745 $latestFinal) -or (Read-DndPlayerDeath3744 $node $session $prepared $courierSaveDirectory3744)){continue}
    $receipt=Complete-DndAbandon3745 $candidateAbandon3745
    $abandon3745=$candidateAbandon3745
   }
  }
  }
  if($playerDeath3744 -or $snapshot.complete -or $abandon3745){

   if($entryDone){

    $finalDone=-not $abandon3745

    if($playerDeath3744){Save-State 'death_preserved_entry_inventory' $receipt}
    elseif($abandon3745){Save-State 'abandon_preserved_entry_inventory' $receipt}
    else{Save-State 'final_committed_client_UI_unverified' $receipt}

    $repeatAllowed=$RepeatRounds -and -not (-not $MapStashJeweler3704 -and $MummyAsyncVersion -in @(3656,3657,3661,3663))
    if(-not $repeatAllowed -and -not $abandon3745){break}

    if($startOnClick){Save-DndBoundEvidence3745 $roundDirectory $prepared}
    $previous=$prepared

    $releaseRequest=@{accountId=$previous.accountId;characterId=$previous.characterId;matchId=$previous.matchId}
    $released=if($abandon3745){Post-DndAbandonControl3745 'next-round' $releaseRequest}elseif($rglikeRound3745 -and $startOnClick){Release-DndRglikeAfterRole3745 $previous $releaseRequest}else{Post 'next-round' $releaseRequest}
    if($startOnClick){
     if($released.releasedMatchId -ne $previous.matchId -or $released.sourceGeneration -ne $previous.sourceGeneration){throw 'Settled release identity mismatch'}
     if($abandon3745){
      Save-Once 'abandon-release.json' $released
      $releaseOutput=& $node $abandonReader3745 publish $session $roundDirectory ([string]$previous.sourceGeneration) ([string]$nativeNonce) 2>&1
      if($LASTEXITCODE -ne 0){throw ('Could not publish abandonment release: ' + ($releaseOutput | Out-String).Trim())}
      $finalDone=$true
      if(-not $repeatAllowed){break}
     }
     $minimumGeneration=[uint64]$previous.sourceGeneration+1
     Save-State 'lobby_ready' @{PreviousMatchId=$previous.matchId;PreviousSourceGeneration=$previous.sourceGeneration}
     $prepared=Wait-DndStartedRound3744 $session $cfg.binding $nativeNonce $minimumGeneration $previous.accountId $owned
     if(-not $prepared){Save-State 'client_exited_in_lobby' @{LastMatchId=$previous.matchId};return}
    }else{$prepared=$released}

    if($prepared.matchId -eq $previous.matchId -or $prepared.sourceGeneration -le $previous.sourceGeneration){throw 'Next round publication did not advance'}

    $minimumGeneration=[uint64]$prepared.sourceGeneration

    $roundDirectory=Join-Path $session ('round-'+$prepared.matchId)

    $null=New-Item -ItemType Directory -Path $roundDirectory

    if(-not $ResumeBackendPublished){Save-Once 'prepared.json' $prepared}

    $entryDone=$false;$finalDone=$false;$sourceAdopted=$false

    $swordObservationDone=$false;$swordObservationAttempts=0;$swordFunctionalSamples=0;$swordNextSampleUtc=[datetime]::MinValue
    $cryptRegistryWatch=New-CryptMonsterRegistryWatch3744

    if($startOnClick){Save-State 'start_published_waiting_native_entry' @{MatchId=$prepared.matchId;SourceGeneration=$minimumGeneration;PreviousMatchId=$previous.matchId}}else{Save-State 'ready_for_manual_tutorial_entry' @{Nickname=$prepared.nickname;MatchId=$prepared.matchId;PreviousMatchId=$previous.matchId}}

    continue

   }

   if($NativeMonsterClasses -and -not $SkipOptionalMonsterDiagnostics){

    try{Save-Once 'sword-native-init-3372.json' ([TutorialSnapshotReader3035]::ReadSwordNativeInit3194($owned.ProcessId,$ticks))}

    catch{Save-Once 'sword-native-init-3372-error.json' @{Error=($_|Out-String)}}

   }

   $entryCapturedAt=([datetimeoffset]$request.capture.capturedAt).UtcDateTime
   $entryDone=$true;Save-State 'entry_verified_waiting_accepted_blue_exit' @{MatchId=$prepared.matchId;Pawn=$snapshot.pawn;ItemCount=@($snapshot.items).Count}

   if($NativeMonsterClasses -and -not $SkipOptionalMonsterDiagnostics){

    try{

     if(-not $swordFollowProcess -or $swordFollowProcess.HasExited){

      $reader=Join-Path $dndRuntime3744 'Read-MonsterClassCandidate3185.ps1'

      $readerRuntime=Join-Path $project 'tools/portable/powershell-7.6.9/pwsh.exe'

      $swordFollowProcess=Start-Process -FilePath $readerRuntime -WindowStyle Hidden -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$reader,'-SessionDirectory',$session,'-FollowSwords','-Samples','600','-IntervalSeconds','2') -PassThru

      @{Pid=$swordFollowProcess.Id;StartUtc=$swordFollowProcess.StartTime.ToUniversalTime().ToString('o');ClientPid=$owned.ProcessId;ScriptSHA256=(Get-FileHash -LiteralPath $reader).Hash;MaximumSamples=600;MinimumIntervalSeconds=2;AutomaticInput=$false}|ConvertTo-Json|Out-File (Join-Path $roundDirectory ('sword-follow-owned-'+[datetime]::UtcNow.ToString('yyyyMMddHHmmssfffffff')+'.json')) -NoClobber -Encoding utf8

     }

    }catch{Save-Once 'sword-follow-start-error.json' @{Error=($_|Out-String);FunctionalObservation='unknown'}}

   }



  }

  Start-Sleep -Milliseconds 500

 }

 if(-not $finalDone){Save-State 'client_exited_without_verified_final_commit' @{EntryVerified=$entryDone}}

}catch{
 try{Save-State 'stopped_no_further_writes' @{Error=($_|Out-String)}}
 catch{Write-Warning ('Could not publish stopped controller status: '+$_.Exception.GetBaseException().Message) -WarningAction Continue}
 throw
}
finally{
 if($startOnClick -and -not $finalDone){Save-DndBoundEvidence3745 $roundDirectory $prepared}
 if($resumeMutex){$resumeMutex.ReleaseMutex();$resumeMutex.Dispose()}}
















