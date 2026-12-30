#requires -Version 7
[CmdletBinding()]
param([string]$Folder)
$ErrorActionPreference = 'Stop'
$base = [System.IO.Path]::GetFullPath("$PSScriptRoot/../../../out/rglike-player")
if (-not $Folder) { $Folder = Join-Path $base 'game' }
$assembly = [System.Reflection.Assembly]::LoadFile([System.IO.Path]::GetFullPath("$Folder/Core/Adventure.dll"))
$library=$assembly.GetType('GameLibrary',$true)
$reader=$library.GetField('Reader',[System.Reflection.BindingFlags]'Static,NonPublic').GetRawConstantValue()
$flags=$library.GetField('Flags',[System.Reflection.BindingFlags]'Static,NonPublic').GetValue($null)
$dir=Join-Path $base ("work/新建存档 "+ [guid]::NewGuid().ToString('N'))
$null=[IO.Directory]::CreateDirectory($dir)
$token=[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLowerInvariant()
$pipe=[IO.Pipes.NamedPipeServerStream]::new(('Adventure_'+$token),[IO.Pipes.PipeDirection]::InOut,1,[IO.Pipes.PipeTransmissionMode]::Byte,([IO.Pipes.PipeOptions]::CurrentUserOnly -bor [IO.Pipes.PipeOptions]::Asynchronous),65536,65536)
$session=$assembly.GetType('GameSession',$true)
$info=$session.GetMethod('StartInfo',[System.Reflection.BindingFlags]'Static,NonPublic').Invoke($null,[object[]]@([IO.Path]::GetFullPath("$Folder/Core/node.exe"),$dir.PSObject.BaseObject))
$info.Environment['ADVENTURE_SESSION']=$token
foreach($arg in $flags){$info.ArgumentList.Add($arg)}
$info.CreateNoWindow=$true
$info.RedirectStandardInput=$true
$info.RedirectStandardOutput=$true
$info.RedirectStandardError=$true
$info.StandardInputEncoding=[Text.UTF8Encoding]::new($false)
$process=[Diagnostics.Process]::Start($info)
try {
    $errors=$process.StandardError.ReadToEndAsync()
    $stdout=$process.StandardOutput.ReadToEndAsync()
    $process.StandardInput.Write($reader)
    $process.StandardInput.Close()
    if(-not $pipe.WaitForConnectionAsync().Wait(60000)){throw 'Session did not connect'}
    $owner=[object[]]@($pipe.SafePipeHandle,[uint32]0)
    if(-not $session.GetMethod('GetNamedPipeClientProcessId',[System.Reflection.BindingFlags]'Static,NonPublic').Invoke($null,$owner) -or $owner[1] -ne $process.Id){throw 'Session identity'}
    $inputLine=[IO.StreamReader]::new($pipe,[Text.UTF8Encoding]::new($false,$true),$false,65536,$true)
    $wait=$inputLine.ReadLineAsync()
    if(-not $wait.Wait(60000)){throw 'No response'}
    $status=$wait.Result|ConvertFrom-Json
    if($status.command -ne 'ready' -or $status.pid -ne $process.Id -or $status.port -ne 18080 -or $status.lobby -ne 18081){throw 'Session is not ready'}
    if(-not (Test-Path -LiteralPath "$dir/runtime/lower-floor-3744/backend/data/local.sqlite")){throw 'Private save missing'}
    $pipe.Dispose()
    if(-not $process.WaitForExit(15000)){throw 'Session did not exit'}
    if($process.ExitCode -ne 0){throw $errors.Result}
    Write-Output 'Release assembly to service pipe, parent identity, fresh database and graceful close OK. No game launched.'
} finally {
    $pipe.Dispose()
    if(-not $process.HasExited){$process.Kill();$process.WaitForExit()}
    $process.Dispose()
}
