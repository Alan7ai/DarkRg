param([string]$SettlementPath, [string]$Mode)

$ErrorActionPreference = 'Stop'
# The real Post loads this module through Invoke-WebRequest. The fixture
# constructs its HTTP exception directly, even before any real sleep.
Import-Module Microsoft.PowerShell.Utility
. $SettlementPath
$script:events = [Collections.Generic.List[string]]::new()
$script:statuses = [Collections.Generic.List[string]]::new()
$script:archives = @{}
$script:terminalAttempts = 0
$script:selectionAttempts = 0
$script:releaseAttempts = 0
$script:ownerReady = $false
$script:sameProcess = $Mode -ne 'client-exited'
$prepared = [pscustomobject]@{roundMode='rglike'; matchId='match'; characterId='original'; accountId='account';
    sourceGeneration=10; binding=[pscustomobject]@{runId='run'; clientPid=71; clientStartUtc='2026-12-26T12:00:00Z'}}
$request = [pscustomobject]@{matchId='match'; characterId='original'; accountId='account'; items=@();
    capture=[pscustomobject]@{phase='final'; binding=$prepared.binding; sequence=2; capturedAt='2026-12-26T14:00:00Z'}}

function Get-Item { return @{LastWriteTimeUtc=[datetime]::UtcNow} }
function Get-Process {
    if ($script:sameProcess) { return @{StartTime=[datetimeoffset]::Parse($prepared.binding.clientStartUtc).UtcDateTime} }
}
function Start-Sleep([int]$Milliseconds, [int]$Seconds) {
    if ($Milliseconds) { Microsoft.PowerShell.Utility\Start-Sleep -Milliseconds $Milliseconds }
}
function Save-State($Phase, $Detail) {
    if ($Detail.MatchId -cne $prepared.matchId -or $Detail.SourceGeneration -ne $prepared.sourceGeneration) {
        throw 'Waiting status identifies the wrong round'
    }
    $script:statuses.Add($Phase)
}
function Save-Once($Name, $Value) {
    if ($script:archives.ContainsKey($Name)) { throw 'Unintended repeated archival' }
    $script:archives[$Name] = $Value
}
function Read-DndRglikeDeathEvidence3745 {
    $script:events.Add('death-probe')
    if ($Mode -ceq 'death-during-disconnect' -and $script:ownerReady) { return @{death='evidence'; pending=$false} }
    return @{death=$null; pending=$false}
}
function Complete-DndPlayerDeath3744($Death) {
    if ($Death -cne 'evidence') { throw 'Unexpected death evidence' }
    $script:events.Add('death-post')
    return @{outcome='death'}
}
function Read-DndRglikeSettlement3745 {
    $script:events.Add('read-terminal')
    return @{operation='rglike-extract'; terminal=@{outcome='withdrawn'}}
}
function Reject($Status, $Message) {
    $response = [Net.Http.HttpResponseMessage]::new([Net.HttpStatusCode]$Status)
    $exception = [Microsoft.PowerShell.Commands.HttpResponseException]::new('synthetic HTTP response', $response)
    $errorRecord = [Management.Automation.ErrorRecord]::new($exception, 'TestResponse', [Management.Automation.ErrorCategory]::InvalidOperation, $null)
    $errorRecord.ErrorDetails = [Management.Automation.ErrorDetails]::new((@{error=$Message} | ConvertTo-Json -Compress))
    throw $errorRecord
}
function Post($Operation, $Request) {
    $script:events.Add($Operation)
    if ($Operation -ceq 'selection') {
        ++$script:selectionAttempts
        if ($script:selectionAttempts -eq 1) { Reject 400 'Invalid session' }
        if ($script:selectionAttempts -eq 2) { return @{accountId='account'; characterId='wrong'} }
        $script:ownerReady = $true
        return @{accountId='account'; characterId='original'}
    }
    if ($Operation -ceq 'next-round') {
        ++$script:releaseAttempts
        if ($Mode -ceq 'release-forbidden') { Reject 403 'One authenticated current selection is required' }
        if ($Mode -ceq 'release-other-reason') { Reject 400 'Invalid session for another round' }
        if ($script:releaseAttempts -eq 1) { Reject 400 'One authenticated current selection is required' }
        return @{releasedMatchId='match'; sourceGeneration=10}
    }
    ++$script:terminalAttempts
    if (-not $script:archives.ContainsKey('final-request.json')) { throw 'Request was submitted before archival' }
    if ($script:terminalAttempts -eq 1) { Reject 400 'One authenticated current selection is required' }
    if (-not $script:ownerReady) { throw 'Retried before the original role returned' }
    if ($Mode -ceq 'old-generation') { Reject 400 'Roguelike terminal evidence differs from the active run' }
    return @{kind='rglike-return-v1'; state='extracted'; outcome='extracted'; matchId='match'; characterId='original';
        runId='run'; captureSequence=2; capturedAt=$Request.capture.capturedAt; itemCount=0}
}

$result = $null
$failure = $null
try {
    if ($Mode -clike 'release*') { $result = Release-DndRglikeAfterRole3745 $prepared $request }
    else { $result = (Complete-DndRglikeFinal3745 'node' 'session' 'prepared' $prepared 'round' 'saves' $request).receipt }
} catch { $failure = if ($_.ErrorDetails) { $_.ErrorDetails.Message } else { $_.Exception.Message } }
@{result=$result; failure=$failure; events=$script:events; states=$script:statuses; files=@($script:archives.Keys)} |
    ConvertTo-Json -Depth 10 -Compress
