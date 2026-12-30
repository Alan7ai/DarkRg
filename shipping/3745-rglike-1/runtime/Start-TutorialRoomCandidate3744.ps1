[CmdletBinding()]
param([switch]$CheckOnly,[switch]$TutorialInventory3032,[string]$TutorialInventoryConfiguration="",[ValidateSet(2782,2794,3454,3476,3575,3583,3623,3635)][int]$CandidateVersion=2794)
$ErrorActionPreference='Stop'
$resource=Join-Path $PSScriptRoot 'Use-TutorialRoomCandidate3744.ps1'
& $resource -Action Check -CandidateVersion $CandidateVersion -TutorialInventory3032:$TutorialInventory3032
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'BluePedestalOverlay.ps1')
$null=Get-DndBluePedestalPlan
if($CheckOnly){return}
if($CandidateVersion -eq 3635){Write-Host 'Tutorial entry -> Ruins_Stables_02 HR_D with Ruins sky.'}elseif($CandidateVersion -eq 3623){Write-Host 'Tutorial entry -> Ruins_Stables_02 HR_D.'}elseif($CandidateVersion -eq 3583){Write-Host 'Tutorial entry -> Ruins_Tower_01_Destroyed HR_D.'}elseif($CandidateVersion -eq 3575){Write-Host 'Tutorial entry -> Ruins_Tower_01_Destroyed A/normal D/S.'}elseif($CandidateVersion -eq 3476){Write-Host 'Tutorial entry -> native Ruins_Bath A/HR_D/S.'}elseif($CandidateVersion -eq 3454){Write-Host 'Tutorial entry -> native Ruins_Bath A/normal D/S. Original monster and portal inputs retained.'}else{
Write-Host 'Map-only diagnostic: tutorial entry -> Refectory A/normal D/S.'
Write-Host 'Current lobby character handoff and room navigation are not yet verified.'
}
Write-Host 'Operate manually. Exit normally; the original resource container will be restored.'
$applied=$false
$mutex=[Threading.Mutex]::new($false,'Local\DND-Manual-Game-Launcher');$held=$false
try{
 try{$held=$mutex.WaitOne(0)}catch [Threading.AbandonedMutexException]{$held=$true}
 if(-not $held){throw 'Another project launcher is active'}
 & $resource -Action Apply -CandidateVersion $CandidateVersion -TutorialInventory3032:$TutorialInventory3032
 $applied=$true
 & (Join-Path $PSScriptRoot 'Start-LocalGame3744.ps1') -TutorialInventory3032:$TutorialInventory3032 -TutorialInventoryConfiguration $TutorialInventoryConfiguration
}finally{
 try{if($applied){& $resource -Action Restore -CandidateVersion $CandidateVersion -TutorialInventory3032:$TutorialInventory3032}}finally{if($held){$mutex.ReleaseMutex()};$mutex.Dispose()}
}
