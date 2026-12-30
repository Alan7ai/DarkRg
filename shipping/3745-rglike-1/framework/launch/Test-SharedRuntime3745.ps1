$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$reference=[IO.Path]::GetFullPath((Join-Path $root '../..'))
if((Split-Path $root -Leaf) -ne '3745-rglike-1'){throw 'Private Roguelike candidate root required'}
$sharedClient=[IO.Path]::GetFullPath((Join-Path $reference 'runtime/client'))+'\'
$blockers=[Collections.Generic.List[string]]::new()
$identity=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
$administrator=$identity.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if(-not $administrator){$blockers.Add('Administrator context is required by the existing isolated game launch')}
$clientIdle=$false
try{
 $clients=@(Get-CimInstance Win32_Process | Where-Object {
  ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($sharedClient,[StringComparison]::OrdinalIgnoreCase)) -or
  (-not $_.ExecutablePath -and $_.Name -match '^(DungeonCrawler.*|Tavern)\.exe$')
 })
 $clientIdle=$clients.Count -eq 0
 if(-not $clientIdle){$blockers.Add('An existing local client or unresolved process identity requires normal client exit')}
}catch{$blockers.Add('Shared client process identity could not be verified: '+$_.Exception.Message)}
$portsVacant=$false
try{
 $listeners=@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object {$_.LocalPort -in 18080,18081})
 $portsVacant=$listeners.Count -eq 0
 if(-not $portsVacant){$blockers.Add('Shared loopback ports are already owned; private service startup remains gated')}
}catch{$blockers.Add('Shared loopback ownership could not be verified: '+$_.Exception.Message)}
$firewall=$false
$firewallFailure=$null
try{
 . (Join-Path $reference 'runtime/FirewallGuard.ps1')
 $guard=Assert-DndFirewallIsolation
 $firewall=$guard.Verified -eq $true
 if(-not $firewall){throw 'Existing firewall guard did not verify'}
}catch{
 $firewallFailure=$_.Exception.GetBaseException().Message
 $blockers.Add('Original firewall isolation verification requires successful access: '+$firewallFailure)
}
$profile=Join-Path $root 'runtime/lower-floor-3744/client-profile/Saved/SaveGames'
if(-not (Test-Path -LiteralPath $profile -PathType Container)){$blockers.Add('Private client SaveGames location missing')}
[ordered]@{Candidate=3745;Administrator=$administrator;RuntimeIsolationVerified=$firewall;
 SharedPortsVacant=$portsVacant;SharedClientIdle=$clientIdle;
 Ready=($blockers.Count -eq 0);Blockers=@($blockers);GameLaunched=$false;ServicesStopped=$false}|ConvertTo-Json -Depth 5
