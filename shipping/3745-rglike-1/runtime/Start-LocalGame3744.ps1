[CmdletBinding()]
param([switch]$CheckOnly,[switch]$TutorialInventory3032,[string]$TutorialInventoryConfiguration="")
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot -Parent
$client=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe'
$expected='f9fa01bbaa68d487b5c7d67b70d48677241927dfda39b27c33f92c280efed356'
if($TutorialInventory3032){. (Join-Path $PSScriptRoot 'TutorialInventoryCandidate3744.ps1');$expected=(Assert-DndTutorialInventory3032).patchedSHA256}
if($TutorialInventoryConfiguration -and -not $TutorialInventory3032){throw 'Inventory configuration requires the fixed3032 candidate'}
if((Get-FileHash -LiteralPath $client -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected){throw 'Client is not the restored lobby/tutorial baseline. Finish the current deployment before starting another session.'}
$command=Get-Command pwsh -ErrorAction SilentlyContinue
if(-not $command){
 $runtimePowerShell=(Get-Command pwsh.exe -CommandType Application -ErrorAction Stop).Source
 if(-not (Test-Path -LiteralPath $runtimePowerShell)){throw 'PowerShell 7 executable unavailable'}
 $command=Get-Command $runtimePowerShell -ErrorAction Stop
 # This process and its children only. Desktop PowerShell need not have pwsh on PATH.
 $env:PATH=(Split-Path $runtimePowerShell -Parent)+';'+$env:PATH
}
if($CheckOnly){
 [ordered]@{CheckOnly=$true;ClientSHA256=$expected;Mode='native_lobby_and_tutorial';TimeLimit=$null;CharacterRestriction=$null;AutomaticInput=$false;GameLaunched=$false;PowerShell=$command.Source}|ConvertTo-Json
 return
}
$mutex=[Threading.Mutex]::new($false,'Local\DND-Manual-Game-Launcher')
$held=$false
try{
 try{$held=$mutex.WaitOne(0)}catch [Threading.AbandonedMutexException]{$held=$true}
 if(-not $held){throw 'A DND launcher is already running. Return to the existing game window.'}
 $prefix=[IO.Path]::GetFullPath((Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client')).TrimEnd('\')+'\'
 foreach($p in @(Get-CimInstance Win32_Process)){
  if($p.ExecutablePath -and $p.ExecutablePath.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){throw 'A project game process is already running. Exit it normally before opening another session.'}
  if(-not $p.ExecutablePath -and $p.Name -match '^(DungeonCrawler.*|Tavern)\.exe$'){throw 'Cannot verify the existing game process identity; no process was stopped.'}
 }
 $boot=Get-Content (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'wfp-boot-state.json') -Raw|ConvertFrom-Json
 $bootNow=[datetime]::UtcNow.AddMilliseconds(-[Environment]::TickCount64)
 if([math]::Abs(($bootNow-([datetimeoffset]$boot.BootApproxUtc).UtcDateTime).TotalSeconds) -gt 120){
  Write-Host 'Restoring expired project-only network isolation after Windows restart.'
  & (Join-Path $env:DND_SOURCE_ROOT 'tools/WfpGate/bin/Release/net8.0/WfpGate.exe') --restore-owned-after-reboot
  if($LASTEXITCODE -ne 0){throw 'Project network isolation restoration failed. Game was not launched; inspect verify/wfp-restore-owned-after-reboot-error.txt.'}
 }
 . (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'FirewallGuard.ps1')
 $null=Assert-DndFirewallIsolation
 Write-Host 'DND local game: preparing the local backend. No keyboard or mouse automation.'
 & (Join-Path $project 'backend/Restart-Floor3744Backend.ps1') -TutorialInventoryConfiguration $TutorialInventoryConfiguration
 Write-Host 'Opening the lobby/tutorial client. Exit the game normally when finished.'
 Write-Host 'Keep this controller open for process cleanup. There is no session countdown.'
 $result=& (Join-Path $PSScriptRoot 'Test-FirewallCopy3744.ps1') -Run -InteractiveUI -SelfServiceSession -TutorialInventory3032:$TutorialInventory3032
 $result
 $state=Get-Content (Join-Path $PSScriptRoot 'firewall-test-state.json') -Raw|ConvertFrom-Json
 if($state.Detail.Reason){throw [string]$state.Detail.Reason}
}catch{
 $_ | Out-String | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'manual-launch-error.txt') -Encoding utf8
 throw
}finally{
 if($held){$mutex.ReleaseMutex()}
 $mutex.Dispose()
}
