[CmdletBinding()]

param([switch]$CheckOnly,[switch]$RepeatRounds,[switch]$FollowSelection,[switch]$NativeMonsterClasses,[switch]$MimicPointTest,[switch]$MimicNativeInitialization,[switch]$ExpandedMonsters,[switch]$MummyPointTest,[switch]$BathRoom,[switch]$BathHR,[ValidateSet(0,3575,3583,3623,3635,3639,3640)][int]$RoomOverride=0,[switch]$ForceBluePortals,[switch]$BathNativePortal3654,[switch]$MummyAsyncInitialization,[ValidateSet(3461,3466,3473,3477,3479,3542,3549,3582,3585,3591,3592,3593,3595,3596,3611,3613,3617,3621,3652,3656,3657,3660,3661,3663)][int]$MummyAsyncVersion=3461,[switch]$NativeBluePedestal,[switch]$SelectedCharacterName,[switch]$RuinsSky,[switch]$HighRollerMonsters,[switch]$Ruins3x3,[switch]$Ruins5x5,[switch]$RuinsMonster512,[switch]$RuinsNav512,[switch]$RuinsCullRefresh,[switch]$Ruins2x2,[switch]$RuinsNearby,[switch]$RuinsNearbyTrace,[switch]$SkipOptionalMonsterDiagnostics,[switch]$MapStashJeweler3704,[switch]$HighRollerLoot,[switch]$MonsterLod3715)

$ErrorActionPreference='Stop'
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

$node=(Get-Command node.exe -CommandType Application -ErrorAction Stop).Source

if(-not (Test-Path -LiteralPath $node)){throw 'Existing backend Node runtime unavailable'}

$parentHash='f9fa01bbaa68d487b5c7d67b70d48677241927dfda39b27c33f92c280efed356'

$candidateHash='9aa28ed4c4c292bb6f74e64aae3f0e1f65ba57097c56e488d1c26f8bf1577586'

$target=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe'

$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3113/DungeonCrawler.exe'

if($RepeatRounds){

 $candidateHash='d99dae39c37356efab992eebdf37f2a03fdde81ff1ad17a2414cb857a754fe41'

 $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3120/DungeonCrawler.exe'

}

if($FollowSelection){

 if(-not $RepeatRounds){throw 'Dynamic selection requires repeat rounds'}

 $candidateHash='bd74129d17bcdd664ad2a3fd4ddb6b083593e94460884abe78e6857541507c86'

 $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3372/DungeonCrawler.exe'

}

if($NativeMonsterClasses){

 if(-not $FollowSelection){throw 'Native monster candidate requires current role initialization'}

 $candidateHash='7205ee545ce6f73c71d1c7b39af0c89cb0cbf74884e2d7e955527691698b6082'

 $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3397/DungeonCrawler.exe'

}

$portalCandidate=2981
if($MimicPointTest -or $MimicNativeInitialization){
 if(-not $NativeMonsterClasses){throw 'Mimic point test requires native monster initialization'}
 $candidateHash='1e49f732617d46d804d9bd7bcf3ff4d866820842c7628e75f54d7d941c6c04e4'
 $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3408/DungeonCrawler.exe'
 if($MimicPointTest){$portalCandidate=3408}
}
if($ExpandedMonsters){
 if(-not $NativeMonsterClasses -or $MimicPointTest){throw 'Expanded monsters requires native classes and original-probability resources'}
 $candidateHash='40c91bcbf1fec67807885f2009f9edcd103cf721f1d283dfcaf7f2788cd39ebd'
 $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3432/DungeonCrawler.exe'
}
if($MummyPointTest){if(-not $ExpandedMonsters -or $MimicPointTest){throw 'Mummy point requires explicit expanded candidate'};$portalCandidate=3441}
if($BathRoom -and (-not $ExpandedMonsters -or $MummyPointTest -or $MimicPointTest -or $ForceBluePortals)){throw 'Bath uses unchanged expanded initialization with original room inputs'}
if($MummyAsyncInitialization){
 if(-not $BathRoom -or -not $ExpandedMonsters){throw 'Mummy async candidate is scoped to the existing Bath test'}
 $candidateHash='170d40bb63460943a1645492d847f355b4e72ffc8f4322cedf438d09d0f5aa53'
 $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3461/DungeonCrawler.exe'
 if($MummyAsyncVersion -eq 3473){$candidateHash='70a9c1842f9e60956a6fb05ca822716f0e45d7d269429dc548690ad463cf8e24';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3473/DungeonCrawler.exe'}
 if($MummyAsyncVersion -eq 3477){$candidateHash='a631f01a0f72bf27da1df391648b5e3777b77c283de73cee834f2b85a79cdbc2';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3477/DungeonCrawler.exe'}
 if($MummyAsyncVersion -eq 3479){$candidateHash='7a80de812ea981a10903af46c1bc931e3b703d4159e0eaef5682b2a2a8cc4a28';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3479/DungeonCrawler.exe'}
 if($MummyAsyncVersion -eq 3542){$candidateHash='fa6fc10c331c118e2d49b08f11d1e635f67611c94a5ec740aaaba4b0f02d8618';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3542/DungeonCrawler.exe'}
 if($MummyAsyncVersion -eq 3582){$candidateHash='2623c45c884f3eef6e439394cda8df244dc88d18e6bb3b55184855eb810c3edd';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3582/DungeonCrawler.exe'}
 if($MummyAsyncVersion -eq 3663){
  if(-not $BathRoom -or $BathHR -or $RoomOverride -or $BathNativePortal3654 -or $ForceBluePortals -or $MimicNativeInitialization){throw '3663 requires the fixed ordinary Bath host'}
  $candidateHash='198db6676f8d4c8fc02a21f48c866f826a4e4d867621a3b86b4d233eb7b684f8'
  $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3670-door-transition-final/DungeonCrawler.exe'
  $portalCandidate=3663
 }
 elseif($MummyAsyncVersion -eq 3661){
  if(-not $BathRoom -or $BathHR -or $RoomOverride -or $BathNativePortal3654 -or $ForceBluePortals -or $MimicNativeInitialization){throw '3661 requires the ordinary Bath host and fixed Ruins inputs'}
  $candidateHash='b17fb990bfa8bd194ffcb5a8999a95db0d5b540106d21a85f8168eabc6b3e588'
  $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3661-fixed-ruins-spawnfix/DungeonCrawler.exe'
  if($NativeBluePedestal){
   $candidateHash='a0f56e879ab2f782fe764fa8994e202cb6e9c9b52bc27aca1d6b53933a8a4f04'
   $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-pedestal-blue-20261108-v2/DungeonCrawler.exe'
  }
  if($SelectedCharacterName){
   $candidateHash=if($NativeBluePedestal){'f7aed2bb94c7d4969759a79b91dbd97e5a791487ef28bb6656c07301acff5f8f'}else{'213df9b94fc5094175f2e1661711912b89ac813f20c514f524e0713be4dcace1'}
   $nameCandidate=if($NativeBluePedestal){'3661-selected-character-name-blue'}else{'3661-selected-character-name'}
   $source=Join-Path $PSScriptRoot "tutorial-inventory-candidate-$nameCandidate/DungeonCrawler.exe"
  }
  if($RuinsSky){
   $candidateHash='65a08eaadad8fec4c3cc28a97a32bb0a8c86effeb1d854e3432d9abb57c6bc53'
   $source=Join-Path $PSScriptRoot 'ruins-sky-client-3680/DungeonCrawler.exe'
  }
  if($HighRollerMonsters){
   $candidateHash='b29c061e88294bd764b1894f7bd475f90bfa55179bce23ccda7d507a757644be'
   $source=Join-Path $PSScriptRoot 'ruins-sky-hr-client-3686/DungeonCrawler.exe'
  }
  if($Ruins3x3){
   $candidateHash='19a9b4c5b00d2b720becee3f887dd27c35b703b064f7cd49a60d4e56118e6872'
   $source=Join-Path $PSScriptRoot 'ruins-3x3-client-3687/DungeonCrawler.exe'
  }
  if($Ruins5x5){
   $candidateHash='00c5c2ae16b98a143822636f513431358cb5ebc29e8e950b0260874491281236'
   $source=Join-Path $PSScriptRoot 'ruins-5x5-client-3688/DungeonCrawler.exe'
  }
  if($RuinsMonster512){
   $candidateHash='bb324761862a379b790144c4eba47f2f1320ef63ef2e7e96872e9c294ad5e33f'
   $source=Join-Path $PSScriptRoot 'ruins-5x5-client-3689/DungeonCrawler.exe'
  }
  if($RuinsNav512){
   $candidateHash='e98dcc6982ab5a28b985f62eacad9b11fac09cbf39d2572cf4cb84805fde573b'
   $source=Join-Path $PSScriptRoot 'ruins-5x5-client-3690/DungeonCrawler.exe'
  }
  if($RuinsCullRefresh){
   $candidateHash='754328d123b1edd7829f75e54ad0a1854e8b04f87725263fdbc1c723c14f47fe'
   $source=Join-Path $PSScriptRoot 'ruins-5x5-client-3693/DungeonCrawler.exe'
  }
  if($Ruins2x2){
   $candidateHash='69cdf82c69292fbe6bc67ff3344e09194f13043cbb18c325c17f0d029018fe70'
   $source=Join-Path $PSScriptRoot 'ruins-2x2-client-3694/DungeonCrawler.exe'
  }
  if($RuinsNearby){
   $candidateHash='3ce6c03707f90beebbc7a10d79c5930855a72661fd3766f7ecc7860d5e602a09'
   $source=Join-Path $PSScriptRoot 'ruins-5x5-client-3698/DungeonCrawler.exe'
  }
  if($RuinsNearbyTrace){
   $candidateHash='1faeeb55d89760ed5505ce923f17710540a5bf381e7baaf259d3937a90f5c94e'
   $source=Join-Path $PSScriptRoot 'ruins-5x5-client-3699/DungeonCrawler.exe'
  }
  $portalCandidate=3661
 }
 elseif($MummyAsyncVersion -eq 3660){
  if($BathHR -or $RoomOverride -or $BathNativePortal3654 -or $ForceBluePortals -or $MimicNativeInitialization){throw '3660 is the exact ordinary Bath failure experiment'}
  $candidateHash='8e9283ed2baa95a1b58086bf8dde448c2c9c5122a5c199e1cdb54fa29557dff2'
  $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3660-fault-corrected/DungeonCrawler.exe'
  $portalCandidate=3660
 }
 elseif($MummyAsyncVersion -eq 3657){
  if($BathHR -or $RoomOverride -or $BathNativePortal3654 -or $ForceBluePortals -or $MimicNativeInitialization){throw 'Portal-copy is a single ordinary Bath experiment'}
  $candidateHash='e5d102383a3b4cdf139a179eec2043c2e74b959f1d897da5e5b23370dc1b63bf'
  $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3657-portal-copy/DungeonCrawler.exe'
  $portalCandidate=3657
 }
 elseif($MummyAsyncVersion -eq 3656){
  if($BathHR -or $RoomOverride -or $BathNativePortal3654 -or $ForceBluePortals -or $MimicNativeInitialization){throw '3656 is a single ordinary Bath portal experiment'}
  $candidateHash='2bcc71c820214115352405a0c7cebf2ad54bdf44955a99a4b1246da543164bfc'
  $source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3656-portal-corrected/DungeonCrawler.exe'
  $portalCandidate=3656
 }
 elseif($MummyAsyncVersion -eq 3652){$candidateHash='a19172268ec18eae55ccc15814ce526aac8d1048d9fd6abdb2a86d12244f0294';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3652/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3621){$candidateHash='92db44285b576506fa59aff7481f0ff6be2518007b6141a501ced34f25e21846';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3621/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3617){$candidateHash='81e79fa81edc7a71cf7e81e9947c295373daeb0013d322cb6cff4f817a749a13';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3617/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3613){$candidateHash='53c922df5a8bca03a87f3987d26aa7b94ae6eec2d207b4ef122fbd2981b55867';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3613/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3611){$candidateHash='2497a5dcfb548d6203dd46b6760c175188bf91663d90ee25a2f8417c7f71b19f';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3611/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3596){$candidateHash='14bb1ea4e5d734c46dfcfd65ac8a76047c6f411db3d00bd6f2849cb863a86e5f';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3596/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3595){$candidateHash='85401d6cbf29db618a3da2a18729597abb8a2a61292cc2d816e0d685f66850d1';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3595/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3593){$candidateHash='a04f73217c7db207c6720370a7d323b546fc6971704435aeb3e205d44fedc0fc';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3593/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3592){$candidateHash='0baa616a31a7173fd18dbc9c3f3a9eece6048b6b054c60ccb773fe8c40b7a4d8';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3592/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3591){$candidateHash='ebc66daaa1df06e3a6734011155cd3fa45b73810013a42b7dee4dc9d7cc655f5';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3591/DungeonCrawler.exe'}
 elseif($MummyAsyncVersion -eq 3585){$candidateHash='bf9efcc357a73e40353718396da962b15c8f4fe9296021009a50d4ec3251149e';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3585/DungeonCrawler.exe'}
 if($MummyAsyncVersion -eq 3549){$candidateHash='b352f489fd386f9c6130f73e6a92ee2d82c976af3d40fa42b066e5c3bb6f3ca3';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3549/DungeonCrawler.exe'}
 if($MummyAsyncVersion -eq 3466){$candidateHash='ab0bbf809dd1deb756231c90a8194c84366692ddf29a8007430f0b970875b1c3';$source=Join-Path $PSScriptRoot 'tutorial-inventory-candidate-3466/DungeonCrawler.exe'}
}
if(Test-Path -LiteralPath (Join-Path (Split-Path $source -Parent) 'withdrawn.json')){throw 'This inventory candidate failed same-character entry; prepare a corrected candidate before another run'}

if($MapStashJeweler3704){
 . (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'JewelerFeatureCandidate.ps1')
 $featureManifest=Get-DndJewelerFeature
 if($featureManifest.client.sha256 -notmatch '^[a-fA-F0-9]{64}$'){throw '3704 client hash is not frozen'}
 $candidateHash=[string]$featureManifest.client.sha256
 $source=Join-Path (Split-Path $PSScriptRoot -Parent) $featureManifest.client.path
}
if($HighRollerLoot){
 $lootManifest=& (Join-Path $PSScriptRoot 'Get-LootClientManifest3744.ps1')
 if($lootManifest.client.sha256 -notmatch '^[a-fA-F0-9]{64}$'){throw '3714 loot client hash is not frozen'}
 $candidateHash=[string]$lootManifest.client.sha256
 $source=Join-Path (Split-Path $PSScriptRoot -Parent) $lootManifest.client.path
}
if($MonsterLod3715){
 $lodManifest=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'monster-lod-3715/manifest.json') -Raw | ConvertFrom-Json
 if($lodManifest.client.sha256 -notmatch '^[a-fA-F0-9]{64}$'){throw '3715 monster LOD client hash is not frozen'}
 $candidateHash=[string]$lodManifest.client.sha256
 $source=Join-Path (Split-Path $PSScriptRoot -Parent) $lodManifest.client.path
}

if((Get-FileHash $target).Hash -ne $parentHash -or (Get-FileHash $source).Hash -ne $candidateHash){throw 'Inventory deployment preimage mismatch'}

$prefix=[IO.Path]::GetFullPath((Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client'))+'\'

function Assert-Idle {

 foreach($p in @(Get-CimInstance Win32_Process)){

  if($p.ExecutablePath -and $p.ExecutablePath.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){throw 'Project client still running'}

  if(-not $p.ExecutablePath -and $p.Name -match '^(DungeonCrawler.*|Tavern)\.exe$'){throw 'Existing game identity unavailable'}

 }

}

if (-not $CheckOnly) { Assert-Idle }

if($BathHR -and (-not $BathRoom -or -not $MummyAsyncInitialization -or $MummyAsyncVersion -notin @(3473,3477,3479,3542,3549))){throw 'Bath HR requires a reviewed Bath candidate'}
$roomVersion=if($RoomOverride){$RoomOverride}elseif($BathHR){3476}elseif($BathRoom){3454}else{2794}
if($RoomOverride -in @(3635,3639,3640) -and ($ForceBluePortals -or $MimicPointTest -or $MummyPointTest)){throw 'Stables sky uses its own overlay slot'}
if($RoomOverride -in @(3635,3639,3640)){$portalCandidate=if($RoomOverride -in @(3639,3640)){$RoomOverride}else{3638}}
if($BathNativePortal3654){
 if(-not $BathRoom -or $BathHR -or $RoomOverride -or $ForceBluePortals -or -not $MummyAsyncInitialization -or $MummyAsyncVersion -ne 3652){throw '3654 requires ordinary Bath and the 3652 diagnostic'}
 $portalCandidate=3654
}
$usePortalOverlay=[bool]($portalCandidate -in @(3656,3657,3660,3661,3663) -or $BathNativePortal3654 -or $ForceBluePortals -or $MimicPointTest -or $MummyPointTest -or $RoomOverride -in @(3635,3639,3640))
if(-not $usePortalOverlay){
 foreach($suffix in @('pak','ucas','utoc')){if(Test-Path -LiteralPath (Join-Path $PSScriptRoot "client/DungeonCrawler/Content/Paks/pakchunk2893-Windows_0_P.$suffix")){throw 'Prior portal test overlay must be restored first'}}
 & (Join-Path $PSScriptRoot 'Start-TutorialRoomCandidate3744.ps1') -CheckOnly -CandidateVersion $roomVersion
}else{
& (Join-Path $PSScriptRoot 'Start-RefectoryPortals3744.ps1') -CheckOnly -CandidateVersion $portalCandidate
}

if($CheckOnly){[ordered]@{ReadyForControlledDeployment=$true;GameLaunched=$false;AutomaticInput=$false;MapStashJeweler3704=[bool]$MapStashJeweler3704;HighRollerLoot=[bool]$HighRollerLoot;MonsterLod3715=[bool]$MonsterLod3715;CandidateSHA256=$candidateHash;RuinsNearby=[bool]$RuinsNearby;RuinsNearbyTrace=[bool]$RuinsNearbyTrace;SkipOptionalMonsterDiagnostics=[bool]$SkipOptionalMonsterDiagnostics}|ConvertTo-Json;return}

$session=Join-Path $PSScriptRoot ('runs/InventoryRoundtrip-'+[datetime]::UtcNow.ToString('yyyyMMdd-HHmmssfff'))

$null=New-Item -ItemType Directory -Path $session

$backup=Join-Path $session 'DungeonCrawler.parent.exe'

[IO.File]::Copy($target,$backup,$false)

. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'GuardedFileReplacement.ps1')

$mutex=[Threading.Mutex]::new($false,'Local\DND-Manual-Game-Launcher');$held=$false;$staged=$false;$job=$null;$errorText=$null;$restoreError=$null

try{

 try{$held=$mutex.WaitOne(0)}catch [Threading.AbandonedMutexException]{$held=$true}

 if(-not $held){throw 'Another DND controller is active'}

 Assert-Idle

 Invoke-DndFileReplacement -Files @(@{Target=$target;Source=$source;Backup=$backup;BeforeHash=$parentHash;AfterHash=$candidateHash})

 $staged=$true

 $after=[datetime]::UtcNow

 $watch=Join-Path (Join-Path $PSScriptRoot '../framework/server/candidate-controller-3744') $(if($MonsterLod3715){'Watch-TwoModuleObservation3744-3715.ps1'}else{'Watch-TwoModuleObservation3744-3724.ps1'})

 $job=Start-Job -ScriptBlock {param($script,$directory,$after,$repeat,$follow,$monsters,$mimic,$expanded,$mummyAsync,$mummyAsyncVersion,$nativeBluePedestal,$selectedCharacterName,$ruinsSky,$highRollerMonsters,$ruins3x3,$ruins5x5,$ruinsMonster512,$ruinsNav512,$ruinsCullRefresh,$ruins2x2,$ruinsNearby,$ruinsNearbyTrace,$skipOptionalMonsterDiagnostics,$mapStashJeweler3704,$highRollerLoot,$monsterLod3715,$affixRework,$craftStones,$highRollerEntry);$env:DND_LOCAL_HIGHROLLER_ENTRY_3713=$highRollerEntry;$env:DND_LOCAL_AFFIX_REWORK_3711=$affixRework;$env:DND_LOCAL_CRAFT_STONES_3712=$craftStones;& $script -CourierBackendPort 18080 -SessionDirectory $directory -LaunchAfterUtc $after -RepeatRounds $repeat -FollowSelection $follow -NativeMonsterClasses $monsters -MimicPointTest $mimic -ExpandedMonsters $expanded -MummyAsyncInitialization $mummyAsync -MummyAsyncVersion $mummyAsyncVersion -NativeBluePedestal:$nativeBluePedestal -SelectedCharacterName:$selectedCharacterName -RuinsSky:$ruinsSky -HighRollerMonsters:$highRollerMonsters -Ruins3x3:$ruins3x3 -Ruins5x5:$ruins5x5 -RuinsMonster512:$ruinsMonster512 -RuinsNav512:$ruinsNav512 -RuinsCullRefresh:$ruinsCullRefresh -Ruins2x2:$ruins2x2 -RuinsNearby:$ruinsNearby -RuinsNearbyTrace:$ruinsNearbyTrace -SkipOptionalMonsterDiagnostics:$skipOptionalMonsterDiagnostics -MapStashJeweler3704:$mapStashJeweler3704 -HighRollerLoot:$highRollerLoot} -ArgumentList $watch,$session,$after,([bool]$RepeatRounds),([bool]$FollowSelection),([bool]$NativeMonsterClasses),([bool]($MimicPointTest -or $MimicNativeInitialization)),([bool]$ExpandedMonsters),([bool]$MummyAsyncInitialization),$MummyAsyncVersion,([bool]$NativeBluePedestal),([bool]$SelectedCharacterName),([bool]$RuinsSky),([bool]$HighRollerMonsters),([bool]$Ruins3x3),([bool]$Ruins5x5),([bool]$RuinsMonster512),([bool]$RuinsNav512),([bool]$RuinsCullRefresh),([bool]$Ruins2x2),([bool]$RuinsNearby),([bool]$RuinsNearbyTrace),([bool]$SkipOptionalMonsterDiagnostics),([bool]$MapStashJeweler3704),([bool]$HighRollerLoot),([bool]$MonsterLod3715),$env:DND_LOCAL_AFFIX_REWORK_3711,$env:DND_LOCAL_CRAFT_STONES_3712,$env:DND_LOCAL_HIGHROLLER_ENTRY_3713

 Write-Host ('Inventory session: '+$session)

 if($env:DND_LOCAL_HIGHROLLER_ENTRY_3713 -ceq '1'){
  Write-Host 'Manual play: select your character. After lobby_ready, select High Roller (Random or Ruins) and click Start Matchmaking.'
 }else{
  Write-Host 'Manual test only: select ExampleHero. Wait for ready_for_manual_tutorial_entry before entering tutorial.'
  if($portalCandidate -eq 3661){Write-Host '3661 is the fixed Bath plus Stables02 test. Do not re-enter after a failure. Exit normally after the result.'}
 }
 if($portalCandidate -eq 3660){Write-Host '3660 intentionally aborts the first tutorial before spawn. Observe the lobby return, then exit normally.'}
 if($portalCandidate -in @(3656,3657)){Write-Host 'The portal candidate is a single-entry test. Exit the client after the first result so the launcher can restore the exact baseline.'}

 if(-not $usePortalOverlay){
 & (Join-Path $PSScriptRoot 'Start-TutorialRoomCandidate3744.ps1') -CandidateVersion $roomVersion -TutorialInventory3032 -TutorialInventoryConfiguration (Join-Path $session 'controller-configuration.json')
 }else{
 & (Join-Path $PSScriptRoot 'Start-RefectoryPortals3744.ps1') -CandidateVersion $portalCandidate -TutorialInventory3032 -TutorialInventoryConfiguration (Join-Path $session 'controller-configuration.json')
 }

}catch{$errorText=$_|Out-String;throw}finally{

 try{

  if($job){if($job.State -in @('Running','NotStarted')){$null=Wait-Job $job -Timeout 8};if($job.State -in @('Running','NotStarted')){Stop-Job $job};Receive-Job $job -ErrorAction Continue 2>&1|Out-File (Join-Path $session 'watcher-output.txt');Remove-Job $job}

  if($staged){Assert-Idle;if((Get-FileHash $target).Hash -ne $candidateHash -or (Get-FileHash $backup).Hash -ne $parentHash){throw 'Unexpected client or backup state; automatic restore refused'};[IO.File]::Copy($backup,$target,$true);if((Get-FileHash $target).Hash -ne $parentHash){throw 'Client restoration hash mismatch'}}

  $preparedFiles=@(Join-Path $session 'prepared.json')

  if($RepeatRounds){$preparedFiles+=@(Get-ChildItem -LiteralPath $session -Filter 'prepared-source-*.json' | ForEach-Object FullName)}

  $closed=[Collections.Generic.HashSet[string]]::new()

  $cleanupRecords=@(foreach($preparedFile in $preparedFiles){

   if(-not (Test-Path -LiteralPath $preparedFile)){continue}

   $preparedMatch=Get-Content -LiteralPath $preparedFile -Raw|ConvertFrom-Json -DateKind String

   if(-not $closed.Add($preparedMatch.matchId)){continue}

   $cleanup=& $node (Join-Path (Split-Path $PSScriptRoot -Parent) 'tools/Build-TutorialInventoryEnvelope3744.cjs') --abort (Join-Path $session 'controller-configuration.json') $preparedFile

   if($LASTEXITCODE -ne 0){throw 'Bound match cleanup failed; preserve session before another run'}

   $cleanup

  })

  if($cleanupRecords.Count){$cleanupRecords|Out-File (Join-Path $session 'match-cleanup.json') -NoClobber}

 }catch{$restoreError=$_|Out-String;throw}finally{

  [ordered]@{FinishedUtc=[datetime]::UtcNow.ToString('o');Error=$errorText;CleanupError=$restoreError;ClientRestored=((Get-FileHash $target).Hash -eq $parentHash);AutomaticInput=$false}|ConvertTo-Json|Out-File (Join-Path $session 'cleanup.json') -NoClobber

  if($held){$mutex.ReleaseMutex()};$mutex.Dispose()

 }

}















