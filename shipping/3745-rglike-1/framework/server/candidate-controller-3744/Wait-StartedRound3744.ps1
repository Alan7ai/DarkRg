function Read-DndStartedRound3744(
 [string]$directory,
 [object]$binding,
 [uint64]$nonce,
 [uint64]$minimumGeneration,
 [string]$accountId
){
 $file=Join-Path $directory 'native-current-input.bin'
 try{
  $stream=[IO.File]::Open($file,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::Read -bor [IO.FileShare]::Delete))
 }catch [IO.FileNotFoundException]{return}
 try{
  if($stream.Length -ne (64+608+0x9000)){throw 'Published current source size mismatch'}
  $header=[byte[]]::new(64)
  $stream.ReadExactly($header,0,$header.Length)
 }finally{$stream.Dispose()}
 if([BitConverter]::ToUInt64($header,0) -ne 0x31303533444e444cL -or
    [BitConverter]::ToUInt64($header,8) -ne $nonce -or
    [BitConverter]::ToUInt32($header,16) -ne (64+608+0x9000) -or
    [BitConverter]::ToUInt32($header,20) -ne 3053){throw 'Published current source header, version or run nonce mismatch'}
 $generation=[BitConverter]::ToUInt64($header,24)
 if($generation -eq 0 -or $generation -gt 0x7fffffff){throw 'Published current source generation invalid'}
 if($generation -lt $minimumGeneration){return}

 # The backend atomically changes the pointer only after publishing these
 # immutable files. A missing manifest for this pointer is a publication error.
 $preparedPath=Join-Path $directory ("prepared-source-"+$generation+".json")
 $prepared=Get-Content -LiteralPath $preparedPath -Raw|ConvertFrom-Json -DateKind String
 $matchGuid=[Guid]::Empty
 if($prepared.version -ne 1 -or $prepared.sourceGeneration -ne $generation -or
    -not [Guid]::TryParse($prepared.matchId,[ref]$matchGuid) -or
    $prepared.accountId -ne $accountId -or
    $prepared.binding.version -ne $binding.version -or
    $prepared.binding.runId -ne $binding.runId -or
    $prepared.binding.clientPid -ne $binding.clientPid -or
    ([datetimeoffset]$prepared.binding.clientStartUtc).UtcDateTime.Ticks -ne ([datetimeoffset]$binding.clientStartUtc).UtcDateTime.Ticks -or
    $prepared.binding.nonce -cne $binding.nonce -or
    $prepared.characterRevision -ne [BitConverter]::ToUInt64($header,32) -or
    $prepared.equipmentRevision -ne [BitConverter]::ToUInt64($header,40)){
  throw 'Published current source identity or revisions mismatch'
 }
 $matchHash=[Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes([string]$prepared.matchId))
 if([Convert]::ToHexString($matchHash,0,16) -cne [Convert]::ToHexString($header,48,16)){
  throw 'Published current source match hash mismatch'
 }
 return $prepared
}

# One passive snapshot in the lobby. Windows thread creation times let an
# offline crash review correlate an unnamed worker with startup log events.
# No thread names, addresses, process memory, player data or input.
function Save-DndLobbyThreadTimes3745([string]$directory,[object]$binding,[object]$process){
 try{
  $file=Join-Path $directory 'lobby-thread-times.json'
  if($binding.runId -cne (Split-Path -Leaf $directory) -or $binding.clientPid -ne $process.Id -or
     ([datetimeoffset]$binding.clientStartUtc).UtcDateTime.Ticks -ne $process.StartTime.ToUniversalTime().Ticks -or
     [IO.File]::Exists($file)){return}
  $sampled=[datetime]::UtcNow
  $missing=0
  $rows=@(foreach($thread in $process.Threads){
   try{
    $created=$thread.StartTime.ToUniversalTime()
    if($created -lt $process.StartTime.ToUniversalTime() -or $created -gt $sampled){$missing++;continue}
    [ordered]@{id=$thread.Id;createdUtc=$created.ToString('o')}
   }catch{$missing++}
  })
  [ordered]@{version=1;runId=$binding.runId;clientPid=$process.Id;clientStartUtc=$binding.clientStartUtc
   sampledUtc=$sampled.ToString('o');unavailable=$missing;threads=$rows} |
   ConvertTo-Json -Depth 4 -Compress | Out-File -LiteralPath $file -NoClobber -Encoding utf8NoBOM -ErrorAction Stop
 }catch{Write-Verbose 'Lobby thread timing unavailable'}
}

function Wait-DndStartedRound3744(
 [string]$directory,[object]$binding,[uint64]$nonce,
 [uint64]$minimumGeneration,[string]$accountId,[object]$owned
){
 # Waiting in the lobby has no match and no deadline. A cancelled or failed
 # preparation never advances the pointer. Only process exit ends this wait.
 $sampledLobby=$false
 while($true){
  $process=Get-Process -Id $owned.ProcessId -ErrorAction SilentlyContinue
  if(-not $process){return}
  try{
   if($process.StartTime.ToUniversalTime().Ticks -ne ([datetimeoffset]$owned.StartUtc).UtcDateTime.Ticks -or
      $process.Path -ne $owned.Executable){return}
   if(-not $sampledLobby){
    $sampledLobby=$true
    Save-DndLobbyThreadTimes3745 $directory $binding $process
   }
  }finally{$process.Dispose()}
  $prepared=Read-DndStartedRound3744 $directory $binding $nonce $minimumGeneration $accountId
  if($prepared){return $prepared}
  Start-Sleep -Milliseconds 250
 }
}
