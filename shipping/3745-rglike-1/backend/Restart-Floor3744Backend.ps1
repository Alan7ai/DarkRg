param([ValidateSet('zero','server_one','observed_echo')][string]$ReplyHeaderMode='server_one',[ValidateSet('','127.0.0.1:18081')][string]$LoginAddress='',[ValidateSet('SUCCESS','SUCCESS_FIRST')][string]$LoginResult='SUCCESS',[ValidateSet('NONE','DISAGREE')][string]$EulaStatus='DISAGREE',[ValidateSet('catalog','empty')][string]$MerchantDirectory='catalog',[string]$WorldManifest='',[string]$RoleHandoffConfiguration='',[string]$TutorialInventoryConfiguration='',[switch]$OpenDungeonProbe,[switch]$CustomRoomUi,[switch]$BackupBeforeTutorialMigration,[switch]$CheckOnly,[switch]$RetireFloor3744)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$floorCandidate='3744'
if(-not $RetireFloor3744 -and $env:DND_LOCAL_FLOOR_CANDIDATE -cne $floorCandidate){throw '3744 backend requires the candidate launcher'}
$instance=Join-Path $root 'runtime/lower-floor-3744/backend'
$server=Join-Path $instance 'src/server.cjs'
$database=Join-Path $instance 'data/local.sqlite'
if(-not $RetireFloor3744){
 if(-not (Test-Path -LiteralPath $server -PathType Leaf) -or -not (Test-Path -LiteralPath $database -PathType Leaf)){throw 'Prepare the isolated 3744 backend first'}
 if($BackupBeforeTutorialMigration){throw '3744 uses the separate candidate profile and its frozen source backup'}
}
if($CheckOnly){[ordered]@{Candidate=$floorCandidate;Server=$server;Database=$database;Http=18080;Lobby=18081;Restarted=$false}|ConvertTo-Json;return}
if(@(Get-Process -Name DungeonCrawler -ErrorAction SilentlyContinue).Count){throw 'Game still running'}
$statePath=Join-Path $PSScriptRoot 'run-state.json'
$state=if(Test-Path -LiteralPath $statePath){Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json}
if($RetireFloor3744 -and $state.floorCandidate -ne 3744){return}
$resolvedInventoryConfiguration=$null
if($TutorialInventoryConfiguration){
 $resolvedInventoryConfiguration=[IO.Path]::GetFullPath($TutorialInventoryConfiguration,$root)
 $inventoryPrefix=[IO.Path]::GetFullPath((Join-Path $root 'runtime/runs'))+[IO.Path]::DirectorySeparatorChar
 if(-not $resolvedInventoryConfiguration.StartsWith($inventoryPrefix,[StringComparison]::OrdinalIgnoreCase)){throw 'Inventory configuration must remain in controlled DND runs'}
}
$resolvedRoleConfiguration=$null
if($RoleHandoffConfiguration){
 $resolvedRoleConfiguration=[IO.Path]::GetFullPath($RoleHandoffConfiguration,$root)
 $rolePrefix=[IO.Path]::GetFullPath((Join-Path $root 'runtime/runs'))+[IO.Path]::DirectorySeparatorChar
 if(-not $resolvedRoleConfiguration.StartsWith($rolePrefix,[StringComparison]::OrdinalIgnoreCase)){throw 'Role configuration must remain in controlled DND runs'}
}
$resolvedWorldManifest=$null
if($WorldManifest){
 $candidate=if([IO.Path]::IsPathRooted($WorldManifest)){$WorldManifest}else{Join-Path $root $WorldManifest}
 $resolvedWorldManifest=[IO.Path]::GetFullPath($candidate)
 $projectPrefix=$root.TrimEnd([IO.Path]::DirectorySeparatorChar)+[IO.Path]::DirectorySeparatorChar
 if(-not $resolvedWorldManifest.StartsWith($projectPrefix,[StringComparison]::OrdinalIgnoreCase)){throw 'World manifest must remain in DND'}
}
$owned=if($state -and $state.pid){Get-Process -Id $state.pid -ErrorAction SilentlyContinue}
$expected=(Get-Command node.exe -CommandType Application -ErrorAction Stop).Source
if($owned){
 $entry=Get-CimInstance Win32_Process -Filter ('ProcessId='+$owned.Id)
 if($state.floorCandidate -ne 3744 -or -not $entry.CommandLine -or $entry.CommandLine.IndexOf($server,[StringComparison]::OrdinalIgnoreCase) -lt 0){throw 'Private backend command identity mismatch'}
 if($owned.ProcessName -ne 'node' -or $owned.Path -ne $expected){throw 'Backend identity mismatch'}
 if([Math]::Abs(($owned.StartTime.ToUniversalTime()-([DateTimeOffset]$state.startedAt).UtcDateTime).TotalSeconds) -gt 30){throw 'Backend start time mismatch'}
 $owned.Kill()
 if(-not $owned.WaitForExit(10000)){throw 'Backend did not exit within10s after verified termination; replacement not started'}
}elseif(-not $RetireFloor3744){
 Write-Output 'Recorded backend process is absent; starting a fresh owned backend.'
}
if(@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object {$_.LocalPort -in 18080,18081,18444,18445}).Count){
 if($RetireFloor3744){return}
 throw 'Unowned lobby or discovery listener; private service was not started'
}
# The outer launcher holds the single launch mutex. No recovery in preflight,
# with a live game, or before the previous owned service has actually exited.
if(@(Get-Process -Name DungeonCrawler -ErrorAction SilentlyContinue).Count){throw 'Game still running before Roguelike recovery'}
$recovery=Join-Path $root 'rglike/server/restart/recover.cjs'
$recoveryJson=& $expected --no-warnings $recovery --stopped
if($LASTEXITCODE -ne 0){throw 'Roguelike recovery failed; previous run files preserved'}
$recoveryReport=$recoveryJson|ConvertFrom-Json
if($recoveryReport.held){Write-Warning ('Roguelike recovery preserved unresolved matches: '+$recoveryJson)}
if($RetireFloor3744){return}
if($BackupBeforeTutorialMigration){
 $backup=Join-Path $root ('research/evidence/243-production-db-before-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fffffff'))
 $null=New-Item -ItemType Directory -Path $backup
 $rows=@(foreach($name in @('local.sqlite','local.sqlite-wal','local.sqlite-shm')){
  $source=Join-Path $PSScriptRoot ('data/'+$name)
  if(Test-Path -LiteralPath $source){
   $before=Get-FileHash -LiteralPath $source -Algorithm SHA256
   $destination=Join-Path $backup $name
   [IO.File]::Copy($source,$destination,$false)
   $after=Get-FileHash -LiteralPath $source -Algorithm SHA256
   $copy=Get-FileHash -LiteralPath $destination -Algorithm SHA256
   if($before.Hash -ne $after.Hash -or $copy.Hash -ne $before.Hash){throw 'Stopped backend database changed during backup'}
   [pscustomobject]@{Name=$name;Present=$true;SHA256=$copy.Hash;Bytes=(Get-Item -LiteralPath $destination).Length}
  }else{[pscustomobject]@{Name=$name;Present=$false}}
 })
 if(-not @($rows|Where-Object {$_.Name -eq 'local.sqlite' -and $_.Present}).Count){throw 'Production database absent; migration not started'}
 [ordered]@{Utc=[DateTime]::UtcNow.ToString('o');BackendStopped=$true;MigrationStarted=$false;Files=$rows;Restore='Stop verified owned backend; restore this complete database set before reopening old source. No database is opened by backup.'}|ConvertTo-Json -Depth 5|Set-Content -LiteralPath (Join-Path $backup 'backup-receipt.json') -Encoding utf8
 Write-Output ('Tutorial database backup: '+$backup)
}
if($resolvedRoleConfiguration){$env:DND_ROLE_HANDOFF_CONFIGURATION=$resolvedRoleConfiguration}else{Remove-Item Env:DND_ROLE_HANDOFF_CONFIGURATION -ErrorAction SilentlyContinue}
if($resolvedInventoryConfiguration){$env:DND_TUTORIAL_INVENTORY_CONFIGURATION=$resolvedInventoryConfiguration}else{Remove-Item Env:DND_TUTORIAL_INVENTORY_CONFIGURATION -ErrorAction SilentlyContinue}
$env:DND_LOCAL_REPLY_HEADER_MODE=$ReplyHeaderMode
$env:DND_LOCAL_LOGIN_ADDRESS=$LoginAddress
$env:DND_LOCAL_LOGIN_RESULT=$LoginResult
$env:DND_LOCAL_EULA_STATUS=$EulaStatus
$env:DND_LOCAL_MERCHANT_DIRECTORY=$MerchantDirectory
if($resolvedWorldManifest){
 $env:DND_LOCAL_WORLD_MANIFEST=$resolvedWorldManifest
}else{
 Remove-Item Env:DND_LOCAL_WORLD_MANIFEST -ErrorAction SilentlyContinue
}
$env:DND_LOCAL_OPEN_DUNGEON_PROBE=if($OpenDungeonProbe){'1'}else{'0'}
$env:DND_LOCAL_CUSTOM_ROOM_UI=if($CustomRoomUi){'1'}else{'0'}
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$null=New-Item -ItemType Directory -Path (Join-Path $instance 'logs') -Force
$new=Start-Process -FilePath $expected -ArgumentList @('"'+$server+'"') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $instance "logs\start-$stamp.stdout.txt") -RedirectStandardError (Join-Path $instance "logs\start-$stamp.stderr.txt") -PassThru
$readyDeadline=[DateTime]::UtcNow.AddSeconds(20)
$lastReadyError='not observed'
do {
 $new.Refresh()
 if($new.HasExited){throw 'Restarted backend exited before readiness'}
 try {
  $receipt=Get-Content -LiteralPath (Join-Path $instance 'run-state.json') -Raw | ConvertFrom-Json
  if($receipt.pid -ne $new.Id -or [string]$receipt.floorCandidate -cne [string]$floorCandidate){throw 'New owned backend readiness receipt pending'}
  $health=Invoke-RestMethod -Uri 'http://127.0.0.1:18080/__local/status' -TimeoutSec 1
  if($health.replyHeaderMode -ne $ReplyHeaderMode -or $health.loginAddress -ne $LoginAddress -or $health.loginResult -ne $LoginResult -or $health.eulaStatus -ne $EulaStatus -or $health.merchantDirectory -ne $MerchantDirectory -or [bool]$health.openDungeonProbe -ne [bool]$OpenDungeonProbe){throw 'New backend configuration readiness mismatch'}
  $new.Refresh()
  if($new.HasExited){throw 'New backend exited during readiness verification'}
  if($receipt.event -cne 'service_ready' -or $receipt.address.address -cne '127.0.0.1' -or $receipt.address.port -ne 18080 -or $receipt.lobbyAddress.address -cne '127.0.0.1' -or $receipt.lobbyAddress.port -ne 18081){throw 'Unexpected 3744 service receipt'}
  $ownerPath=Join-Path $PSScriptRoot 'run-state.json'
  $pending=$ownerPath+'.'+[Guid]::NewGuid().ToString('N')+'.tmp'
  try {
   [IO.File]::WriteAllText($pending,($receipt | ConvertTo-Json -Depth 6))
   [IO.File]::Move($pending,$ownerPath,$true)
  } finally { if([IO.File]::Exists($pending)){[IO.File]::Delete($pending)} }
  $health | ConvertTo-Json
  return
 } catch {
  $lastReadyError=$_.Exception.Message
  Start-Sleep -Milliseconds 250
 }
} while([DateTime]::UtcNow -lt $readyDeadline)
# Only this controller-created handle is eligible for timeout cleanup.
$new.Refresh()
if(-not $new.HasExited -and $new.Path -eq $expected){$new.Kill();$null=$new.WaitForExit(3000)}
throw ('New owned backend readiness timed out: '+$lastReadyError)







