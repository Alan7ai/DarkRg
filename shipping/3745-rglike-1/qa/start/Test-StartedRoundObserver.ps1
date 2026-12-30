$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../runtime/candidate-controller-3744/Wait-StartedRound3744.ps1')
$fixture=Join-Path $PSScriptRoot ("observer-"+[Guid]::NewGuid().ToString('n'))
$null=New-Item -ItemType Directory -Path $fixture
$nonce=[uint64]0x0123456789abcdefL
$binding=@{version=1;runId='fixture';clientPid=123;clientStartUtc='2026-12-19T10:37:00.0000000Z';nonce='fixture-run'}
$account='fixture-account'
$source=Join-Path $fixture 'native-current-input.bin'
$assertions=0

function Assert-Case([bool]$condition,[string]$message){
 if(-not $condition){throw $message}
 $script:assertions++
}
function Assert-Rejected([scriptblock]$action,[string]$message){
 $failed=$false
 try{& $action|Out-Null}catch{$failed=$true}
 Assert-Case $failed $message
}
function Publish-FixtureRound([uint64]$generation,[Guid]$matchId,[uint64]$revision,[uint64]$equipmentRevision){
 $prepared=@{version=1;sourceGeneration=$generation;matchId=$matchId.ToString();accountId=$account;binding=$binding;characterRevision=$revision;equipmentRevision=$equipmentRevision}
 $prepared|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture ("prepared-source-"+$generation+".json"))
 $bytes=[byte[]]::new(64+608+0x9000)
 [BitConverter]::GetBytes([uint64]0x31303533444e444cL).CopyTo($bytes,0)
 [BitConverter]::GetBytes($nonce).CopyTo($bytes,8)
 [BitConverter]::GetBytes([uint32]$bytes.Length).CopyTo($bytes,16)
 [BitConverter]::GetBytes([uint32]3053).CopyTo($bytes,20)
 [BitConverter]::GetBytes($generation).CopyTo($bytes,24)
 [BitConverter]::GetBytes($revision).CopyTo($bytes,32)
 [BitConverter]::GetBytes($equipmentRevision).CopyTo($bytes,40)
 [Array]::Copy([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($prepared.matchId)),0,$bytes,48,16)
 [IO.File]::WriteAllBytes($source,$bytes)
 return $prepared
}

try{
 Assert-Case ($null -eq (Read-DndStartedRound3744 $fixture $binding $nonce 1 $account)) 'Initial lobby has an unpublished source'
 $process=Get-Process -Id $PID
 $wrongLifetime=@{ProcessId=$PID;StartUtc=$process.StartTime.AddSeconds(-1).ToUniversalTime().ToString('o');Executable=$process.Path}
 Assert-Case ($null -eq (Wait-DndStartedRound3744 $fixture $binding $nonce 1 $account $wrongLifetime)) 'Expired process identity must end the wait'

 $first=Publish-FixtureRound 1 ([Guid]::NewGuid()) 3 2
 $observed=Read-DndStartedRound3744 $fixture $binding $nonce 1 $account
 Assert-Case ($observed.matchId -eq $first.matchId) 'First published round is adopted'
 for($i=0;$i -lt 3;$i++){
  Assert-Case ($null -eq (Read-DndStartedRound3744 $fixture $binding $nonce 2 $account)) 'Old pointer must remain idle after settlement or cancellation'
 }
 $next=Publish-FixtureRound 2 ([Guid]::NewGuid()) 5 4
 $observed=Read-DndStartedRound3744 $fixture $binding $nonce 2 $account
 Assert-Case ($observed.matchId -eq $next.matchId -and $observed.matchId -ne $first.matchId) 'Next start gets a distinct match and generation'
 Assert-Rejected {Read-DndStartedRound3744 $fixture $binding ($nonce+1) 2 $account} 'Wrong run nonce was accepted'
 Assert-Rejected {Read-DndStartedRound3744 $fixture $binding $nonce 2 'other-account'} 'Wrong account was accepted'
 $next.characterRevision++
 $next|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'prepared-source-2.json')
 Assert-Rejected {Read-DndStartedRound3744 $fixture $binding $nonce 2 $account} 'Inconsistent source revision was accepted'
 Remove-Item -LiteralPath (Join-Path $fixture 'prepared-source-2.json')
 Assert-Rejected {Read-DndStartedRound3744 $fixture $binding $nonce 2 $account} 'Missing immutable manifest was accepted'
 [ordered]@{Passed=$true;Assertions=$assertions;GameLaunched=$false;AutomaticInput=$false}|ConvertTo-Json
}finally{
 foreach($name in @('native-current-input.bin','prepared-source-1.json','prepared-source-2.json')){
  $file=Join-Path $fixture $name
  if(Test-Path -LiteralPath $file){Remove-Item -LiteralPath $file}
 }
 Remove-Item -LiteralPath $fixture
}
