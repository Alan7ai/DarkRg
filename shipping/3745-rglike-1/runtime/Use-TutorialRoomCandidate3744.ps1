[CmdletBinding()]
param([switch]$TutorialInventory3032,[ValidateSet('Check','Apply','Restore')][string]$Action='Check',[ValidateSet(2782,2794,3454,3476,3575,3583,3623,3635)][int]$CandidateVersion=2782)
$ErrorActionPreference='Stop'
$candidateRoot=Join-Path $PSScriptRoot ('tutorial-room-candidate-'+$CandidateVersion)
$clientRoot=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client'
$paks=Join-Path $clientRoot 'DungeonCrawler/Content/Paks'
$manifest=Get-Content (Join-Path $candidateRoot 'deployment-manifest.json') -Raw|ConvertFrom-Json
$statePath=Join-Path $candidateRoot 'active-deployment.json'
function Hash([string]$Path){(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash}
function Assert-Idle {
 $prefix=[IO.Path]::GetFullPath($clientRoot).TrimEnd('\')+'\'
 $watch=[Diagnostics.Stopwatch]::StartNew()
 do{
  $blocking=@()
  foreach($p in @(Get-CimInstance Win32_Process)){
   if($p.ExecutablePath -and $p.ExecutablePath.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){$blocking+=,$p}
   if(-not $p.ExecutablePath -and $p.Name -match '^(DungeonCrawler.*|Tavern)\.exe$'){if($watch.Elapsed.TotalSeconds -ge 5){throw 'Game process identity unavailable; resource files were not changed'};$blocking+=,$p}
  }
  if(-not $blocking.Count){return}
  if($watch.Elapsed.TotalSeconds -ge 5){throw 'Project game process is running; resource files were not changed'}
  Start-Sleep -Milliseconds 250
 }while($true)
}
if($manifest.Version -ne $CandidateVersion -or $manifest.Files.Count -ne 2 -or (@($manifest.Files.Name|Sort-Object) -join ',') -ne 'pakchunk2810-Windows.ucas,pakchunk2810-Windows.utoc'){throw 'Fixed two-file resource manifest required'}
$expectedClientHash=$manifest.ClientSHA256
if($TutorialInventory3032){. (Join-Path $PSScriptRoot 'TutorialInventoryCandidate3744.ps1');$inventoryCandidate=Assert-DndTutorialInventory3032;if($manifest.ClientSHA256 -ne $inventoryCandidate.parentSHA256){throw 'Resource candidate parent mismatch'};$expectedClientHash=$inventoryCandidate.patchedSHA256}
if((Hash (Join-Path $clientRoot 'DungeonCrawler/Binaries/Win64/DungeonCrawler.exe')) -ne $expectedClientHash){throw 'Restored tutorial client required'}
if((Hash (Join-Path $paks 'pakchunk2810-Windows.pak')) -ne $manifest.UnchangedPakSHA256){throw 'Unexpected original companion pak'}
foreach($f in $manifest.Files){if((Hash (Join-Path $candidateRoot $f.Name)) -ne $f.CandidateSHA256){throw 'Candidate resource hash mismatch'}}
$audit=Get-Content (Join-Path (Split-Path $PSScriptRoot -Parent) ('research/evidence/'+$manifest.OfflineResourceAudit)) -Raw|ConvertFrom-Json
if($audit.status -ne 'offline_candidate_decoded' -or -not $audit.allExportPayloadsPreserved -or $audit.preservedExportCount -ne 43){throw 'Required offline resource audit unavailable'}
if($CandidateVersion -eq 2794 -and (-not $audit.headerLayoutAccepted -or -not $audit.nativeAlignmentPaddingAccepted -or $audit.headerDelta -ne -24 -or -not $audit.bulkMapPreserved)){throw 'Corrected alignment/header audit required'}
if($CandidateVersion -eq 3454 -and (-not $audit.headerLayoutAccepted -or -not $audit.nativeAlignmentPaddingAccepted -or $audit.headerDelta -ne -72 -or -not $audit.bulkMapPreserved)){throw 'Bath header audit required'}
if($CandidateVersion -eq 3476 -and (-not $audit.headerLayoutAccepted -or -not $audit.nativeAlignmentPaddingAccepted -or $audit.headerDelta -ne -64 -or -not $audit.bulkMapPreserved)){throw 'Bath header audit required'}
if($CandidateVersion -eq 3635){
 $skyReadback=Join-Path (Split-Path $PSScriptRoot -Parent) 'research/evidence/3635-sky-packed-readback.log'
 if((Hash $skyReadback) -ne $manifest.SkyReadbackSHA256){throw 'Stables sky readback mismatch'}
}
$withdrawn=Test-Path -LiteralPath (Join-Path $candidateRoot 'withdrawn.json')
if($withdrawn -and $Action -eq 'Apply'){throw 'Candidate withdrawn after runtime failure; apply refused'}
if($Action -eq 'Check'){
 $rows=@(foreach($f in $manifest.Files){$actual=Hash (Join-Path $paks $f.Name);if($actual -ne $f.SourceSHA256 -and $actual -ne $f.CandidateSHA256){throw 'Unknown deployed resource'};[pscustomobject]@{Name=$f.Name;State=if($actual -eq $f.SourceSHA256){'original'}else{'candidate'}}})
 [pscustomobject]@{CheckOnly=$true;CandidateVersion=$CandidateVersion;CandidateWithdrawn=$withdrawn;Files=$rows;CandidateOfflineValidated=$true;GameLaunched=$false;CharacterInputChanged=$false;NavigationCoverageVerified=$false}|ConvertTo-Json -Depth 5
 return
}
$mutex=[Threading.Mutex]::new($false,'Local\DND-Manual-Game-Launcher');$held=$false
try{
try{$held=$mutex.WaitOne(0)}catch [Threading.AbandonedMutexException]{$held=$true}
if(-not $held){throw 'Another project launcher owns the client resources'}
Assert-Idle
if($Action -eq 'Apply'){
 if(Test-Path -LiteralPath $statePath){$prior=Get-Content $statePath -Raw|ConvertFrom-Json;if(-not $prior.Restored){throw 'Previous resource deployment requires restoration first'}}
 foreach($f in $manifest.Files){if((Hash (Join-Path $paks $f.Name)) -ne $f.SourceSHA256){throw 'Original resource baseline required'}}
 $backup=Join-Path $candidateRoot ('restore-'+[datetime]::UtcNow.ToString('yyyyMMdd-HHmmssfffffff'))
 $null=New-Item -ItemType Directory -Path $backup
 foreach($f in $manifest.Files){Copy-Item -LiteralPath (Join-Path $paks $f.Name) -Destination (Join-Path $backup $f.Name);if((Hash (Join-Path $backup $f.Name)) -ne $f.SourceSHA256){throw 'Restore backup mismatch'}}
 $state=[ordered]@{Version=$CandidateVersion;BackupDirectory=$backup;StartedUtc=[datetime]::UtcNow.ToString('o');Applied=$false;Restored=$false;FinishedUtc=$null}
 $state|ConvertTo-Json|Set-Content (Join-Path $backup 'deployment-start.json') -Encoding utf8
 $state|ConvertTo-Json|Set-Content $statePath -Encoding utf8
 try{
  foreach($f in $manifest.Files){Copy-Item -LiteralPath (Join-Path $candidateRoot $f.Name) -Destination (Join-Path $paks $f.Name) -Force;if((Hash (Join-Path $paks $f.Name)) -ne $f.CandidateSHA256){throw 'Resource application mismatch'}}
  $state.Applied=$true;$state|ConvertTo-Json|Set-Content $statePath -Encoding utf8
  $state|ConvertTo-Json|Set-Content (Join-Path $backup 'deployment-applied.json') -Encoding utf8
 }catch{
  # Restore only our two known byte sequences. Unknown changes remain untouched.
  & $PSCommandPath -Action Restore -CandidateVersion $CandidateVersion -TutorialInventory3032:$TutorialInventory3032
  throw
 }
 [pscustomobject]@{Applied=$true;BackupDirectory=$backup;GameLaunched=$false;Scope='map-only diagnostic; original tutorial character and navigation retained'}|ConvertTo-Json
 return
}
if(-not (Test-Path -LiteralPath $statePath)){throw 'No owned resource deployment to restore'}
$state=Get-Content $statePath -Raw|ConvertFrom-Json
$backup=[IO.Path]::GetFullPath($state.BackupDirectory)
$allowed=[IO.Path]::GetFullPath($candidateRoot).TrimEnd('\')+'\restore-'
if($state.Version -ne $CandidateVersion -or -not $backup.StartsWith($allowed,[StringComparison]::OrdinalIgnoreCase) -or [IO.Path]::GetDirectoryName($backup) -ne [IO.Path]::GetFullPath($candidateRoot)){throw 'Owned restore directory required'}
foreach($f in $manifest.Files){
 if((Hash (Join-Path $backup $f.Name)) -ne $f.SourceSHA256){throw 'Restore backup identity mismatch'}
 $actual=Hash (Join-Path $paks $f.Name)
 if($actual -ne $f.SourceSHA256 -and $actual -ne $f.CandidateSHA256){throw 'Resource changed externally; automatic restoration refused'}
}
foreach($f in $manifest.Files){Copy-Item -LiteralPath (Join-Path $backup $f.Name) -Destination (Join-Path $paks $f.Name) -Force;if((Hash (Join-Path $paks $f.Name)) -ne $f.SourceSHA256){throw 'Resource restore mismatch'}}
$state.Restored=$true;$state.FinishedUtc=[datetime]::UtcNow.ToString('o')
$state|ConvertTo-Json|Set-Content $statePath -Encoding utf8
$state|ConvertTo-Json|Set-Content (Join-Path $backup 'deployment-restored.json') -Encoding utf8
[pscustomobject]@{Restored=$true;BackupDirectory=$backup;GameLaunched=$false}|ConvertTo-Json
}finally{if($held){$mutex.ReleaseMutex()};$mutex.Dispose()}
