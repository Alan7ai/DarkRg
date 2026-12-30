$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../framework/server/candidate-controller-3744/Wait-StartedRound3744.ps1')
$name='observer-'+[guid]::NewGuid().ToString('N')
$dir=Join-Path $PSScriptRoot $name
$file=Join-Path $dir 'lobby-thread-times.json'
$null=New-Item -ItemType Directory -Path $dir
$local=Get-Process -Id $PID
try{
 $binding=@{runId=$name;clientPid=$PID;clientStartUtc=$local.StartTime.ToUniversalTime().ToString('o');nonce='must-not-be-logged'}
 foreach($bad in @(@{runId='other'},@{clientPid=0},@{clientStartUtc='2000-01-01T00:00:00Z'})){
  $copy=$binding.Clone()
  foreach($key in $bad.Keys){$copy[$key]=$bad[$key]}
  Save-DndLobbyThreadTimes3745 $dir $copy $local
  if(Test-Path -LiteralPath $file){throw 'Unbound sample accepted'}
 }
 # Observe this test host only. No invocation of a launcher, game or server.
 if(@(Save-DndLobbyThreadTimes3745 $dir $binding $local).Count){throw 'Diagnostic polluted observer return value'}
 $text=Get-Content -LiteralPath $file -Raw
 $sample=$text | ConvertFrom-Json -DateKind String
 if($sample.clientPid -ne $PID -or $sample.clientStartUtc -cne $binding.clientStartUtc -or
    $sample.runId -cne $name -or $sample.threads.Count -lt 1 -or $text -match 'nonce|must-not-be-logged'){
  throw 'Missing, unbound or unsafe sample'
 }
 foreach($row in $sample.threads){
  if($row.id -le 0 -or ($row.PSObject.Properties.Name -join ',') -cne 'id,createdUtc' -or
     [datetimeoffset]$row.createdUtc -lt [datetimeoffset]$binding.clientStartUtc -or
     [datetimeoffset]$row.createdUtc -gt [datetimeoffset]$sample.sampledUtc){throw 'Invalid thread record'}
 }
 Save-DndLobbyThreadTimes3745 $dir $binding $local
 if((Get-Content -LiteralPath $file -Raw) -cne $text){throw 'Original lobby sample replaced'}
 $missing=Join-Path $dir 'missing'
 $copy=$binding.Clone()
 $copy.runId='missing'
 if(@(Save-DndLobbyThreadTimes3745 $missing $copy $local).Count){throw 'Write failure blocked the observer'}
 [ordered]@{passed=$true;observedHost='pwsh';readable=$sample.threads.Count;unavailable=$sample.unavailable;gameLaunched=$false} | ConvertTo-Json
}finally{
 $local.Dispose()
 if(Test-Path -LiteralPath $file){Remove-Item -LiteralPath $file}
 Remove-Item -LiteralPath $dir
}
