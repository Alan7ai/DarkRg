param([switch]$TutorialInventory3032,[switch]$SelfServiceSession,[switch]$TutorialMapExperiment257,[switch]$HostLifecycleV72Check,[ValidateSet('','entry-standalone','entry-config-default','entry-profile-default','entry-profile-server','entry-profile-listen','entry-profile-exec-listen','dungeon-profile-listen','dungeon-profile-listen-nosteam','dungeon-profile-dedicated-nosteam','dungeon-profile-clienthost-nosteam','dungeon-profile-account','login-exec-listen')][string]$WorldProbe='',[switch]$SubsystemDiagnostics,[switch]$ProbeLoginEnter,[switch]$InteractiveUI,[switch]$HiddenInteractiveWindow,[switch]$SimpleMenuProbe,[switch]$SimpleMovementProbe,[switch]$MemoryMovementProbe,[switch]$DefaultMovementContext,[switch]$CaptureRuntimeNames,[switch]$CaptureInputGraph,[switch]$Run,[switch]$WaitForOffline,[ValidateRange(10,3600)][int]$Seconds=40,[ValidateRange(30,600)][int]$WaitSeconds=300)
$ErrorActionPreference='Stop'
if($Run -and (-not $SelfServiceSession -or -not $InteractiveUI -or -not $TutorialInventory3032)){throw 'Private 3745 launch requires the manual inventory session'}
if($SelfServiceSession -and (-not $InteractiveUI -or @($PSBoundParameters.Keys|Where-Object {$_ -notin @('Run','InteractiveUI','SelfServiceSession','TutorialInventory3032')}).Count)){throw 'Self-service mode requires only Run, InteractiveUI and SelfServiceSession; no diagnostic or automated input flags'}
if($Seconds -gt 60 -and -not $InteractiveUI){throw 'Runs beyond 60 seconds require interactive UI'}
$project=Split-Path $PSScriptRoot -Parent
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'FirewallGuard.ps1')
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'WorldProbeArguments.ps1')
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'ProbeProfile.ps1')
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'ServerProbeGuard.ps1')
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'SubsystemDiagnostics.ps1')
function Test-FirewallGuard {$null=Assert-DndFirewallIsolation;return $true}
function Active-Interfaces {
 @([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object { $_.NetworkInterfaceType -ne [Net.NetworkInformation.NetworkInterfaceType]::Loopback -and $_.OperationalStatus -eq [Net.NetworkInformation.OperationalStatus]::Up } | ForEach-Object {
   $interface=$_
   $properties=$interface.GetIPProperties()
   $addresses=@($properties.UnicastAddresses | Where-Object {-not [Net.IPAddress]::IsLoopback($_.Address)} | ForEach-Object {$_.Address.ToString()})
   if($addresses.Count -gt 0){[pscustomobject]@{Name=$interface.Name;Type=$interface.NetworkInterfaceType.ToString();Status=$interface.OperationalStatus.ToString();Addresses=$addresses;Gateways=@($properties.GatewayAddresses | ForEach-Object {$_.Address.ToString()})}}
 })
}
if($HostLifecycleV72Check){if($Run){throw 'Fixed host mode is gate-only; use owned normal launcher'};. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'HostLifecycleV72.ps1');$b=Assert-DndStagedHostV72;$null=& (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'Manage-HostLifecycleV72Firewall.ps1') -Action Verify;[ordered]@{CheckOnly=$true;FixedHostPath=$b.Path;Hash=$b.SHA256;NonLoopbackAndExactAppWfpVerified=$true;GameLaunched=$false}|ConvertTo-Json;exit}
$active=@(Active-Interfaces)
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'BluePedestalOverlay.ps1')
$bluePedestalFiles=@()
$null=Get-DndBluePedestalPlan
if(-not $Run){$guard=Assert-DndFirewallIsolation;[ordered]@{CheckOnly=$true;FirewallVerified=$guard;ActiveInterfaces=$active;GameLaunched=$false} | ConvertTo-Json -Depth 6;exit 0}
$approvalPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'firewall-test-approval.json'
if(-not (Test-Path -LiteralPath $approvalPath) -or -not ((Get-Content -LiteralPath $approvalPath -Raw | ConvertFrom-Json).UserApprovedFirewallTest)){throw 'Explicit firewall-test approval is required; game not launched'}
$networkValidation=Get-Content -LiteralPath (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'firewall-isolation-validation.json') -Raw | ConvertFrom-Json
if(-not $networkValidation.ReadyForGame){throw 'Game launch blocked: proxy isolation not proven'}
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'MemoryGuard.ps1')
$memoryPreflight=if($SelfServiceSession){Get-DndMemoryHeadroom}else{Assert-DndMemoryHeadroom}
$manifestPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v1.json'
$experimentPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v2.json'
if(Test-Path -LiteralPath $experimentPath){$experiment=Get-Content -LiteralPath $experimentPath -Raw | ConvertFrom-Json;if($experiment.state -eq 'applied'){$manifestPath=$experimentPath}}
$adapterPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v3.json'
if(Test-Path -LiteralPath $adapterPath){$adapter=Get-Content -LiteralPath $adapterPath -Raw | ConvertFrom-Json;if($adapter.state -eq 'applied'){$manifestPath=$adapterPath}}
$observerPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v4.json'
if(Test-Path -LiteralPath $observerPath){$observer=Get-Content -LiteralPath $observerPath -Raw | ConvertFrom-Json;if($observer.state -eq 'applied'){$manifestPath=$observerPath}}
$popupObserverPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v5.json'
if(Test-Path -LiteralPath $popupObserverPath){$popupObserver=Get-Content -LiteralPath $popupObserverPath -Raw | ConvertFrom-Json;if($popupObserver.state -eq 'applied'){$manifestPath=$popupObserverPath}}
$stateObserverPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v6.json'
if(Test-Path -LiteralPath $stateObserverPath){$stateObserver=Get-Content -LiteralPath $stateObserverPath -Raw | ConvertFrom-Json;if($stateObserver.state -eq 'applied'){$manifestPath=$stateObserverPath}}
$ownerObserverPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v7.json'
if(Test-Path -LiteralPath $ownerObserverPath){$ownerObserver=Get-Content -LiteralPath $ownerObserverPath -Raw | ConvertFrom-Json;if($ownerObserver.state -eq 'applied'){$manifestPath=$ownerObserverPath}}
$instanceObserverPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v8.json'
if(Test-Path -LiteralPath $instanceObserverPath){$instanceObserver=Get-Content -LiteralPath $instanceObserverPath -Raw | ConvertFrom-Json;if($instanceObserver.state -eq 'applied'){$manifestPath=$instanceObserverPath}}
$creationObserverPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v9b.json'
if(Test-Path -LiteralPath $creationObserverPath){$creationObserver=Get-Content -LiteralPath $creationObserverPath -Raw | ConvertFrom-Json;if($creationObserver.state -eq 'applied'){$manifestPath=$creationObserverPath}}
$accountCreatePath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v10b.json'
if(Test-Path -LiteralPath $accountCreatePath){$accountCreate=Get-Content -LiteralPath $accountCreatePath -Raw | ConvertFrom-Json;if($accountCreate.state -eq 'applied'){$manifestPath=$accountCreatePath}}
$accountCreateObserverPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v11c.json'
if(Test-Path -LiteralPath $accountCreateObserverPath){$accountCreateObserver=Get-Content -LiteralPath $accountCreateObserverPath -Raw | ConvertFrom-Json;if($accountCreateObserver.state -eq 'applied'){$manifestPath=$accountCreateObserverPath}}
$accountCreateObserverV11dPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v11d.json'
if(Test-Path -LiteralPath $accountCreateObserverV11dPath){$accountCreateObserverV11d=Get-Content -LiteralPath $accountCreateObserverV11dPath -Raw | ConvertFrom-Json;if($accountCreateObserverV11d.state -eq 'applied'){$manifestPath=$accountCreateObserverV11dPath}}
$dedicatedContextV12aPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v12a.json'
if(Test-Path -LiteralPath $dedicatedContextV12aPath){$dedicatedContextV12a=Get-Content -LiteralPath $dedicatedContextV12aPath -Raw | ConvertFrom-Json;if($dedicatedContextV12a.state -eq 'applied'){$manifestPath=$dedicatedContextV12aPath}}
$loginOptionsV13bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v13b.json'
if(Test-Path -LiteralPath $loginOptionsV13bPath){$loginOptionsV13b=Get-Content -LiteralPath $loginOptionsV13bPath -Raw | ConvertFrom-Json;if($loginOptionsV13b.state -eq 'applied'){$manifestPath=$loginOptionsV13bPath}}
$loginAccountV14Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v14.json'
if(Test-Path -LiteralPath $loginAccountV14Path){$loginAccountV14=Get-Content -LiteralPath $loginAccountV14Path -Raw | ConvertFrom-Json;if($loginAccountV14.state -eq 'applied'){$manifestPath=$loginAccountV14Path}}
$accountResultV15bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v15b.json'
if(Test-Path -LiteralPath $accountResultV15bPath){$accountResultV15b=Get-Content -LiteralPath $accountResultV15bPath -Raw | ConvertFrom-Json;if($accountResultV15b.state -eq 'applied'){$manifestPath=$accountResultV15bPath}}
$gatedAccountV16bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v16b.json'
if(Test-Path -LiteralPath $gatedAccountV16bPath){$gatedAccountV16b=Get-Content -LiteralPath $gatedAccountV16bPath -Raw | ConvertFrom-Json;if($gatedAccountV16b.state -eq 'applied'){$manifestPath=$gatedAccountV16bPath}}
$initPlayerObserverV17bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v17b.json'
if(Test-Path -LiteralPath $initPlayerObserverV17bPath){$initPlayerObserverV17b=Get-Content -LiteralPath $initPlayerObserverV17bPath -Raw | ConvertFrom-Json;if($initPlayerObserverV17b.state -eq 'applied'){$manifestPath=$initPlayerObserverV17bPath}}
$callerOptionsV18bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v18b.json'
if(Test-Path -LiteralPath $callerOptionsV18bPath){$callerOptionsV18b=Get-Content -LiteralPath $callerOptionsV18bPath -Raw | ConvertFrom-Json;if($callerOptionsV18b.state -eq 'applied'){$manifestPath=$callerOptionsV18bPath}}
$runtimeOptionsV19bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v19b.json'
if(Test-Path -LiteralPath $runtimeOptionsV19bPath){$runtimeOptionsV19b=Get-Content -LiteralPath $runtimeOptionsV19bPath -Raw | ConvertFrom-Json;if($runtimeOptionsV19b.state -eq 'applied'){$manifestPath=$runtimeOptionsV19bPath}}
$runtimeOptionsV20Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v20.json'
if(Test-Path -LiteralPath $runtimeOptionsV20Path){$runtimeOptionsV20=Get-Content -LiteralPath $runtimeOptionsV20Path -Raw | ConvertFrom-Json;if($runtimeOptionsV20.state -eq 'applied'){$manifestPath=$runtimeOptionsV20Path}}
$vtableObserverV21bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v21b.json'
if(Test-Path -LiteralPath $vtableObserverV21bPath){$vtableObserverV21b=Get-Content -LiteralPath $vtableObserverV21bPath -Raw | ConvertFrom-Json;if($vtableObserverV21b.state -eq 'applied'){$manifestPath=$vtableObserverV21bPath}}
$vtableEntryV22bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v22b.json'
if(Test-Path -LiteralPath $vtableEntryV22bPath){$vtableEntryV22b=Get-Content -LiteralPath $vtableEntryV22bPath -Raw | ConvertFrom-Json;if($vtableEntryV22b.state -eq 'applied'){$manifestPath=$vtableEntryV22bPath}}
$vtableEntryV22cPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v22c.json'
if(Test-Path -LiteralPath $vtableEntryV22cPath){$vtableEntryV22c=Get-Content -LiteralPath $vtableEntryV22cPath -Raw | ConvertFrom-Json;if($vtableEntryV22c.state -eq 'applied'){$manifestPath=$vtableEntryV22cPath}}
$gatedHandoffV23Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v23b.json'
if(Test-Path -LiteralPath $gatedHandoffV23Path){$gatedHandoffV23=Get-Content -LiteralPath $gatedHandoffV23Path -Raw | ConvertFrom-Json;if($gatedHandoffV23.state -eq 'applied'){$manifestPath=$gatedHandoffV23Path}}
$clientHandoffV24Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v24.json'
if(Test-Path -LiteralPath $clientHandoffV24Path){$clientHandoffV24=Get-Content -LiteralPath $clientHandoffV24Path -Raw | ConvertFrom-Json;if($clientHandoffV24.state -eq 'applied'){$manifestPath=$clientHandoffV24Path}}
$branchObserverV25Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v25.json'
if(Test-Path -LiteralPath $branchObserverV25Path){$branchObserverV25=Get-Content -LiteralPath $branchObserverV25Path -Raw | ConvertFrom-Json;if($branchObserverV25.state -eq 'applied'){$manifestPath=$branchObserverV25Path}}
$serviceCallV26Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v26b.json'
if(Test-Path -LiteralPath $serviceCallV26Path){$serviceCallV26=Get-Content -LiteralPath $serviceCallV26Path -Raw | ConvertFrom-Json;if($serviceCallV26.state -eq 'applied'){$manifestPath=$serviceCallV26Path}}
$primaryCheckV27Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v27.json'
if(Test-Path -LiteralPath $primaryCheckV27Path){$primaryCheckV27=Get-Content -LiteralPath $primaryCheckV27Path -Raw | ConvertFrom-Json;if($primaryCheckV27.state -eq 'applied'){$manifestPath=$primaryCheckV27Path}}
$localListenV28Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v28.json'
if(Test-Path -LiteralPath $localListenV28Path){$localListenV28=Get-Content -LiteralPath $localListenV28Path -Raw | ConvertFrom-Json;if($localListenV28.state -eq 'applied'){$manifestPath=$localListenV28Path}}
$standaloneListenV29Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v29.json'
if(Test-Path -LiteralPath $standaloneListenV29Path){$standaloneListenV29=Get-Content -LiteralPath $standaloneListenV29Path -Raw | ConvertFrom-Json;if($standaloneListenV29.state -eq 'applied'){$manifestPath=$standaloneListenV29Path}}
$standaloneListenV30Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v30.json'
if(Test-Path -LiteralPath $standaloneListenV30Path){$standaloneListenV30=Get-Content -LiteralPath $standaloneListenV30Path -Raw | ConvertFrom-Json;if($standaloneListenV30.state -eq 'applied'){$manifestPath=$standaloneListenV30Path}}
$directWorldListenV31bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v31b.json'
if(Test-Path -LiteralPath $directWorldListenV31bPath){$directWorldListenV31b=Get-Content -LiteralPath $directWorldListenV31bPath -Raw | ConvertFrom-Json;if($directWorldListenV31b.state -eq 'applied'){$manifestPath=$directWorldListenV31bPath}}
$standaloneListenV30bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v30b.json'
if(Test-Path -LiteralPath $standaloneListenV30bPath){$standaloneListenV30b=Get-Content -LiteralPath $standaloneListenV30bPath -Raw | ConvertFrom-Json;if($standaloneListenV30b.state -eq 'applied'){$manifestPath=$standaloneListenV30bPath}}
$directWorldListenV32bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v32b.json'
if(Test-Path -LiteralPath $directWorldListenV32bPath){$directWorldListenV32b=Get-Content -LiteralPath $directWorldListenV32bPath -Raw | ConvertFrom-Json;if($directWorldListenV32b.state -eq 'applied'){$manifestPath=$directWorldListenV32bPath}}
$earlyListenV33Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v33.json'
if(Test-Path -LiteralPath $earlyListenV33Path){$earlyListenV33=Get-Content -LiteralPath $earlyListenV33Path -Raw | ConvertFrom-Json;if($earlyListenV33.state -eq 'applied'){$manifestPath=$earlyListenV33Path}}
$earlyListenV34Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v34.json'
if(Test-Path -LiteralPath $earlyListenV34Path){$earlyListenV34=Get-Content -LiteralPath $earlyListenV34Path -Raw | ConvertFrom-Json;if($earlyListenV34.state -eq 'applied'){$manifestPath=$earlyListenV34Path}}
$listenSessionV35Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v35.json'
if(Test-Path -LiteralPath $listenSessionV35Path){$listenSessionV35=Get-Content -LiteralPath $listenSessionV35Path -Raw | ConvertFrom-Json;if($listenSessionV35.state -eq 'applied'){$manifestPath=$listenSessionV35Path}}
$listenSessionV36Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v36.json'
if(Test-Path -LiteralPath $listenSessionV36Path){$listenSessionV36=Get-Content -LiteralPath $listenSessionV36Path -Raw | ConvertFrom-Json;if($listenSessionV36.state -eq 'applied'){$manifestPath=$listenSessionV36Path}}
$listenSessionV37Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v37.json'
if(Test-Path -LiteralPath $listenSessionV37Path){$listenSessionV37=Get-Content -LiteralPath $listenSessionV37Path -Raw | ConvertFrom-Json;if($listenSessionV37.state -eq 'applied'){$manifestPath=$listenSessionV37Path}}
$listenSessionV38Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v38.json'
if(Test-Path -LiteralPath $listenSessionV38Path){$listenSessionV38=Get-Content -LiteralPath $listenSessionV38Path -Raw | ConvertFrom-Json;if($listenSessionV38.state -eq 'applied'){$manifestPath=$listenSessionV38Path}}
$listenSessionV39Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v39.json'
if(Test-Path -LiteralPath $listenSessionV39Path){$listenSessionV39=Get-Content -LiteralPath $listenSessionV39Path -Raw | ConvertFrom-Json;if($listenSessionV39.state -eq 'applied'){$manifestPath=$listenSessionV39Path}}
 $pawnObserverV40Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v40.json'
 if(Test-Path -LiteralPath $pawnObserverV40Path){$pawnObserverV40=Get-Content -LiteralPath $pawnObserverV40Path -Raw | ConvertFrom-Json;if($pawnObserverV40.state -eq 'applied'){$manifestPath=$pawnObserverV40Path}}
 $controllerBranchV41Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v41.json'
 if(Test-Path -LiteralPath $controllerBranchV41Path){$controllerBranchV41=Get-Content -LiteralPath $controllerBranchV41Path -Raw | ConvertFrom-Json;if($controllerBranchV41.state -eq 'applied'){$manifestPath=$controllerBranchV41Path}}
 $postLoginV42Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v42.json'
 if(Test-Path -LiteralPath $postLoginV42Path){$postLoginV42=Get-Content -LiteralPath $postLoginV42Path -Raw | ConvertFrom-Json;if($postLoginV42.state -eq 'applied'){$manifestPath=$postLoginV42Path}}
 $restartBranchV43Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v43.json'
 if(Test-Path -LiteralPath $restartBranchV43Path){$restartBranchV43=Get-Content -LiteralPath $restartBranchV43Path -Raw | ConvertFrom-Json;if($restartBranchV43.state -eq 'applied'){$manifestPath=$restartBranchV43Path}}
 $handleStartingPlayerV44Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v44.json'
 if(Test-Path -LiteralPath $handleStartingPlayerV44Path){$handleStartingPlayerV44=Get-Content -LiteralPath $handleStartingPlayerV44Path -Raw | ConvertFrom-Json;if($handleStartingPlayerV44.state -eq 'applied'){$manifestPath=$handleStartingPlayerV44Path}}
 $localStartGateV45Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v45.json'
 if(Test-Path -LiteralPath $localStartGateV45Path){$localStartGateV45=Get-Content -LiteralPath $localStartGateV45Path -Raw | ConvertFrom-Json;if($localStartGateV45.state -eq 'applied'){$manifestPath=$localStartGateV45Path}}
 $spawnActorIdentityV46Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v46.json'
 if(Test-Path -LiteralPath $spawnActorIdentityV46Path){$spawnActorIdentityV46=Get-Content -LiteralPath $spawnActorIdentityV46Path -Raw | ConvertFrom-Json;if($spawnActorIdentityV46.state -eq 'applied'){$manifestPath=$spawnActorIdentityV46Path}}
 $worldContextDedicatedV47Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v47.json'
 if(Test-Path -LiteralPath $worldContextDedicatedV47Path){$worldContextDedicatedV47=Get-Content -LiteralPath $worldContextDedicatedV47Path -Raw | ConvertFrom-Json;if($worldContextDedicatedV47.state -eq 'applied'){$manifestPath=$worldContextDedicatedV47Path}}
 $worldContextDedicatedV47bPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v47b.json'
 if(Test-Path -LiteralPath $worldContextDedicatedV47bPath){$worldContextDedicatedV47b=Get-Content -LiteralPath $worldContextDedicatedV47bPath -Raw | ConvertFrom-Json;if($worldContextDedicatedV47b.state -eq 'applied'){$manifestPath=$worldContextDedicatedV47bPath}}
 $worldContextDedicatedV47cPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v47c.json'
 if(Test-Path -LiteralPath $worldContextDedicatedV47cPath){$worldContextDedicatedV47c=Get-Content -LiteralPath $worldContextDedicatedV47cPath -Raw | ConvertFrom-Json;if($worldContextDedicatedV47c.state -eq 'applied'){$manifestPath=$worldContextDedicatedV47cPath}}
 $worldContextDedicatedV47dPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v47d.json'
 if(Test-Path -LiteralPath $worldContextDedicatedV47dPath){$worldContextDedicatedV47d=Get-Content -LiteralPath $worldContextDedicatedV47dPath -Raw | ConvertFrom-Json;if($worldContextDedicatedV47d.state -eq 'applied'){$manifestPath=$worldContextDedicatedV47dPath}}
 $clientRestartMovementV62Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v62.json'
 if(Test-Path -LiteralPath $clientRestartMovementV62Path){$clientRestartMovementV62=Get-Content -LiteralPath $clientRestartMovementV62Path -Raw | ConvertFrom-Json;if($clientRestartMovementV62.state -eq 'applied'){$manifestPath=$clientRestartMovementV62Path}}
 $clientRestartMovementV63Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v63.json'
 if(Test-Path -LiteralPath $clientRestartMovementV63Path){$clientRestartMovementV63=Get-Content -LiteralPath $clientRestartMovementV63Path -Raw | ConvertFrom-Json;if($clientRestartMovementV63.state -eq 'applied'){$manifestPath=$clientRestartMovementV63Path}}
 $mappingHelperV64Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v64.json'
 if(Test-Path -LiteralPath $mappingHelperV64Path){$mappingHelperV64=Get-Content -LiteralPath $mappingHelperV64Path -Raw | ConvertFrom-Json;if($mappingHelperV64.state -eq 'applied'){$manifestPath=$mappingHelperV64Path}}
 $mappingHelperV65Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v65.json'
 if(Test-Path -LiteralPath $mappingHelperV65Path){$mappingHelperV65=Get-Content -LiteralPath $mappingHelperV65Path -Raw | ConvertFrom-Json;if($mappingHelperV65.state -eq 'applied'){$manifestPath=$mappingHelperV65Path}}
 $mappingContextV66Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v66.json'
 if(Test-Path -LiteralPath $mappingContextV66Path){$mappingContextV66=Get-Content -LiteralPath $mappingContextV66Path -Raw | ConvertFrom-Json;if($mappingContextV66.state -eq 'applied'){$manifestPath=$mappingContextV66Path}}
 $addMappingV67Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v67.json'
 if(Test-Path -LiteralPath $addMappingV67Path){$addMappingV67=Get-Content -LiteralPath $addMappingV67Path -Raw | ConvertFrom-Json;if($addMappingV67.state -eq 'applied'){$manifestPath=$addMappingV67Path}}
 $mappingEnumV68Path=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v68.json'
 if(Test-Path -LiteralPath $mappingEnumV68Path){$mappingEnumV68=Get-Content -LiteralPath $mappingEnumV68Path -Raw | ConvertFrom-Json;if($mappingEnumV68.state -eq 'applied'){$manifestPath=$mappingEnumV68Path}}
if($TutorialMapExperiment257){
 if(-not $InteractiveUI -or $WorldProbe -or $ProbeLoginEnter -or $SimpleMenuProbe -or $SimpleMovementProbe -or $MemoryMovementProbe){throw 'Map experiment requires manual interactive tutorial entry only'}
 $manifestPath=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'patches\startup-local-v257.json'
 $mapExperiment=Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
 if($mapExperiment.state -ne 'applied' -or $mapExperiment.version -ne 257 -or $mapExperiment.parentSHA256 -ne 'f9fa01bbaa68d487b5c7d67b70d48677241927dfda39b27c33f92c280efed356' -or $mapExperiment.experimentMap -ne '/Game/DungeonCrawler/Maps/Dungeon/Layouts/GoblinCave_5x5_R_P'){throw 'Unreviewed tutorial map experiment manifest'}
}
$manifest=Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
if($TutorialInventory3032){
 if(-not $SelfServiceSession){throw 'Inventory candidate requires manual self-service session'}
 . (Join-Path $PSScriptRoot 'TutorialInventoryCandidate3744.ps1')
 $inventoryCandidate=Assert-DndTutorialInventory3032
 if($manifest.patchedSHA256 -ne $inventoryCandidate.parentSHA256){throw 'Selected startup manifest is not the reviewed3032 parent'}
 # Retain inherited startup diagnostic schema; record the added candidate separately.
 $manifest.patchedSHA256=$inventoryCandidate.patchedSHA256
 $manifest|Add-Member -NotePropertyName inventoryCandidateVersion -NotePropertyValue $inventoryCandidate.version
}
$nearbyCrashTrace = $manifest.patchedSHA256 -eq '1faeeb55d89760ed5505ce923f17710540a5bf381e7baaf259d3937a90f5c94e'
if ($nearbyCrashTrace -and (-not $SelfServiceSession -or -not $TutorialInventory3032)) {throw 'Nearby crash trace requires the isolated tutorial session'}
$mapEntryCrashTrace = $inventoryCandidate.jewelerFeatureVersion -in 3710,3711,3712 -or
 $manifest.patchedSHA256 -eq '19ac0086f134c7b03164851a504e2e27887e1ba5e72160cb06124d46e5d62c40'
if ($mapEntryCrashTrace -and (-not $SelfServiceSession -or -not $TutorialInventory3032)) {throw 'Map entry trace requires the isolated tutorial session'}
$appendStatUnit = $env:DND_RUINS_STAT_UNIT_3697 -ceq '1'
if ($appendStatUnit -and (-not $SelfServiceSession -or -not $TutorialInventory3032 -or
    $manifest.patchedSHA256 -ne '754328d123b1edd7829f75e54ad0a1854e8b04f87725263fdbc1c723c14f47fe')) {
    throw 'Stat Unit display requires the exact isolated Ruins 3693 candidate'
}
$memorySampleInterval=if($manifest.version -in @(13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,61,62,63,64,65,66,67,68,'30b')){0.25}else{1}
$exe=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client\DungeonCrawler\Binaries\Win64\DungeonCrawler.exe'
if((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.patchedSHA256){throw 'Clone does not match recorded patch'}
$backend=Invoke-RestMethod -Uri 'http://127.0.0.1:18080/__local/status' -TimeoutSec 2 -UseBasicParsing
if($backend.version -ne '0.18.157.10335'){throw 'Local backend not ready'}
if($mapEntryCrashTrace){
 . (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'JewelerFeatureCandidate.ps1')
 $feature=Get-DndJewelerFeature
 if($feature.version -ne $inventoryCandidate.jewelerFeatureVersion -or $feature.client.sha256 -ne $manifest.patchedSHA256 -or
    $feature.backend.nativeGoldsmithDirectorySHA256 -notmatch '^[a-f0-9]{64}$' -or
    $backend.nativeGoldsmithDirectorySHA256 -ne $feature.backend.nativeGoldsmithDirectorySHA256 -or
    $feature.backend.nativeSocketEnchantSHA256 -notmatch '^[a-f0-9]{64}$' -or
    $backend.nativeSocketEnchantSHA256 -ne $feature.backend.nativeSocketEnchantSHA256 -or
    $backend.merchantDirectory -ne 'catalog' -or $backend.jewelerPreview -ne $false){throw 'Jeweler candidate requires the frozen native rules and disabled crystal preview'}
 if($feature.version -in 3711,3712){
  if($backend.affixRework -ne $true -or
     $feature.backend.affixReworkSHA256 -cnotmatch '^[a-f0-9]{64}$' -or
     $feature.backend.nativeJewelerAffixesSHA256 -cnotmatch '^[a-f0-9]{64}$' -or
     $backend.affixReworkSHA256 -cne $feature.backend.affixReworkSHA256 -or
     $backend.nativeJewelerAffixesSHA256 -cne $feature.backend.nativeJewelerAffixesSHA256){throw 'Affix rework requires the active frozen backend'}
  if($feature.version -eq 3712 -and ($feature.backend.nativeCraftQualitySHA256 -cnotmatch '^[a-f0-9]{64}$' -or
     $backend.nativeCraftQualitySHA256 -cne $feature.backend.nativeCraftQualitySHA256 -or
     $feature.backend.affixReworkImplementationSHA256 -cnotmatch '^[a-f0-9]{64}$' -or
     $backend.affixReworkImplementationSHA256 -cne $feature.backend.affixReworkImplementationSHA256)){
      throw '3712 requires the frozen native quality catalog and active operation implementation'
  }
  $null=Get-DndAffixReworkMaterialFiles $feature -Staged
 }else{
  if($backend.affixRework -eq $true){throw '3710 requires the 3711 backend mode disabled'}
  Assert-DndAffixReworkMaterialsAbsent
 }
 $paks=Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client/DungeonCrawler/Content/Paks'
 foreach($extension in 'ucas','pak','utoc'){
  $name="pakchunk3709-Windows_0_P.$extension"
  $expected=@($feature.jewelerOverlay | Where-Object File -eq $name)
  if($expected.Count -ne 1 -or (Get-FileHash -LiteralPath (Join-Path $paks $name)).Hash -ne $expected[0].Hash){throw "3709 staged overlay mismatch: $name"}
  if(Test-Path -LiteralPath (Join-Path $paks "pakchunk3703-Windows_0_P.$extension")){throw 'Prior crystal overlay is still staged'}
  if(Test-Path -LiteralPath (Join-Path $paks "pakchunk3708-Windows_0_P.$extension")){throw 'Prior Goldsmith overlay is still staged'}
 }
 if(Test-Path -LiteralPath (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client/DungeonCrawler/Config/Tags/DndAffixCrystal.ini')){throw 'Prior crystal tag is still staged'}
}
$runDirectory=Join-Path $PSScriptRoot ('runs\FirewallStartup-'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $runDirectory,(Join-Path $runDirectory 'user'),(Join-Path $runDirectory 'localappdata'),(Join-Path $runDirectory 'appdata'),(Join-Path $runDirectory 'temp') -Force | Out-Null
$memoryPreflight | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'memory-preflight.json') -Encoding UTF8
$statePath=Join-Path $PSScriptRoot 'firewall-test-state.json'
function State([string]$value,[object]$detail){if($script:lastDisplayedState -ne $value){Write-Host $value -ForegroundColor Cyan;$script:lastDisplayedState=$value};[ordered]@{State=$value;UpdatedUtc=[DateTime]::UtcNow.ToString('o');RunDirectory=$runDirectory;Detail=$detail} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $statePath -Encoding UTF8}
foreach($proxyName in @('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY')){[Environment]::SetEnvironmentVariable($proxyName,$null,'Process')}
$env:NO_PROXY='*'
$env:LOCALAPPDATA=Join-Path $runDirectory 'localappdata';$env:APPDATA=Join-Path $runDirectory 'appdata';$env:TEMP=Join-Path $runDirectory 'temp';$env:TMP=$env:TEMP
Add-Type -Path (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'TcpObservation.cs')
Add-Type -Path (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'MemoryObservation.cs')
if($InteractiveUI){Add-Type -Path (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'WindowEvidence.cs')}
. (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'MemoryEvidence.ps1')
$source=$env:DND_ORIGINAL_ROOT
if (-not $source) { throw 'DND_ORIGINAL_ROOT is required for this legacy workspace check.' }
$before=@(Get-ChildItem -LiteralPath $source -Recurse -File | Select-Object FullName,Length,LastWriteTimeUtc)
 $process=$null;$reason=$null;$exitCode=$null;$stayedAlive=$false;$connections=@();$samples=@();$memorySamples=@();$nextMemorySample=0;$stackSampleAttempted=$false;$nextUiSample=15;$uiSamples=@();$loginEnterSent=$false;$launched=$false;$offset=0;$pawnObjectCaptured=$false;$acknowledgedPawnObjectCaptured=$false;$runtimeNameScanAttempted=$false;$inputGraphScanAttempted=$false;$simpleMenuProbeAttempted=$false;$simpleMovementProbeAttempted=$false;$memoryMovementProbeAttempted=$false
$serverLog=Join-Path $project 'runtime/lower-floor-3744/backend/logs/service.jsonl'
try {
 $guard=Assert-DndFirewallIsolation
 $guard | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'firewall-verified.json') -Encoding UTF8
 & (Join-Path $env:DND_SOURCE_ROOT 'tools\FirewallProbe\bin\Release\net8.0\FirewallProbe.exe') | Set-Content -LiteralPath (Join-Path $runDirectory 'isolation-probe-output.json') -Encoding UTF8
 $probe=Get-Content -LiteralPath (Join-Path $env:DND_SOURCE_ROOT 'verify\firewall-probe-result.json') -Raw | ConvertFrom-Json
 if(-not $probe.local.connected -or -not $probe.nonlocal.accessDenied -or -not $probe.proxy.accessDenied){throw 'Firewall probe did not prove local access and outbound denial; game not launched'}
 State 'firewall_isolation_ready_network_may_stay_connected' $guard
 $userProfile=Join-Path $PSScriptRoot 'lower-floor-3744/client-profile'
 if($WorldProbe){
  $probeMap=if($WorldProbe -in @('dungeon-profile-listen','dungeon-profile-listen-nosteam','dungeon-profile-dedicated-nosteam','dungeon-profile-clienthost-nosteam','dungeon-profile-account')){'/Game/DungeonCrawler/Maps/Dungeon/Layouts/GoblinCave_5x5_HR_R_P'}else{'/Game/DungeonCrawler/Maps/DungeonEntry_P'}
  $probeOptions=''
  if($WorldProbe -eq 'dungeon-profile-account'){
   $worldContextPath=Join-Path $project 'runtime/local-world-context.json'
   if(-not (Test-Path -LiteralPath $worldContextPath)){throw 'Local world context is missing; export it read-only before launch'}
   $worldContext=Get-Content -LiteralPath $worldContextPath -Raw | ConvertFrom-Json
   $probeOptions='?Name='+[Uri]::EscapeDataString([string]$worldContext.nickname)+'?AccountId='+[Uri]::EscapeDataString($worldContext.accountId)+'?listen'
  }
  $profileInput=New-DndProbeProfile -SourceProfile $userProfile -DestinationProfile (Join-Path $runDirectory 'probe-profile') -MapPath $probeMap -MapOptions $probeOptions -UseDungeonEntryMap:($WorldProbe -in @('entry-profile-default','entry-profile-server','entry-profile-listen','entry-profile-exec-listen','dungeon-profile-listen','dungeon-profile-listen-nosteam','dungeon-profile-dedicated-nosteam','dungeon-profile-clienthost-nosteam','dungeon-profile-account')) -UseServerDefaultMap:($WorldProbe -in @('entry-profile-server','entry-profile-listen','entry-profile-exec-listen','dungeon-profile-listen','dungeon-profile-listen-nosteam','dungeon-profile-dedicated-nosteam','dungeon-profile-clienthost-nosteam','dungeon-profile-account')) -InputDiagnostics:([bool]$SimpleMovementProbe) -DefaultMovementContext:([bool]$DefaultMovementContext)
  $userProfile=$profileInput.EffectiveProfile
 }
 if(Test-Path -LiteralPath $serverLog){$offset=(Get-Item -LiteralPath $serverLog).Length}
 $arguments=@('-nosound','-unattended','-nosplash','-stdout','-FullStdOutLogOutput',('-UserDir='+$userProfile),('-ABSLOG='+(Join-Path $runDirectory 'game.log')),'-SaveToUserDir','-d3d12','-RenderOffscreen','-windowed','-ResX=800','-ResY=600')
if($SimpleMovementProbe -or $MemoryMovementProbe){$arguments+=@('-LogCmds="LogCharacterMovement VeryVerbose,LogNetPlayerMovement VeryVerbose,LogPlayerInput VeryVerbose,LogEnhancedInput VeryVerbose"')}
 if($WorldProbe){
  if($ProbeLoginEnter){throw 'World probe cannot send login input'}
  $arguments=@(Get-DndWorldProbeArguments -Mode $WorldProbe)+$arguments
 }
 if($SubsystemDiagnostics){$arguments+=@(Get-DndSubsystemDiagnosticArguments)}
 if($InteractiveUI -and $HiddenInteractiveWindow){throw 'InteractiveUI and HiddenInteractiveWindow are mutually exclusive'}
 if($InteractiveUI -or $HiddenInteractiveWindow){$arguments=@($arguments | Where-Object {$_ -ne '-RenderOffscreen'})}
 if($InteractiveUI -or $HiddenInteractiveWindow){$arguments=@($arguments | Where-Object {$_ -ne '-unattended'})}
 if($SelfServiceSession){$arguments=@($arguments|Where-Object {$_ -notin @('-nosound','-ResX=800','-ResY=600')})}
 if ($appendStatUnit) { $arguments += '-ExecCmds="stat unit"' }
 $extraExec = [Environment]::GetEnvironmentVariable('DND_P0_EXTRA_EXEC_CMDS','Process')
 if ($extraExec) { $arguments += ('-ExecCmds="' + $extraExec + '"') }
 $windowStyle=if($InteractiveUI){'Normal'}else{'Hidden'}
 $mapEntryCrashTracePath=if($mapEntryCrashTrace){Join-Path $runDirectory 'map-entry-crash-3704.bin'}
 [ordered]@{StartUtc=[DateTime]::UtcNow.ToString('o');Arguments=$arguments;AppendStatUnitEnabled=$appendStatUnit;NearbyCrashTraceEnabled=$nearbyCrashTrace;MapEntryCrashTraceEnabled=$mapEntryCrashTrace;SubsystemDiagnostics=[bool]$SubsystemDiagnostics;WorldProbe=$WorldProbe;WorldStage='Dungeon';VisibilityMode=if($InteractiveUI){'interactive_visible'}elseif($HiddenInteractiveWindow){'hidden_window'}else{'offscreen_hidden'};SimpleMenuProbe=[bool]$SimpleMenuProbe;SimpleMovementProbe=[bool]$SimpleMovementProbe;MemoryMovementProbe=[bool]$MemoryMovementProbe;DefaultMovementContext=[bool]$DefaultMovementContext;CaptureRuntimeNames=[bool]$CaptureRuntimeNames;CaptureInputGraph=[bool]$CaptureInputGraph;PatchSHA256=$manifest.patchedSHA256;InventoryCandidateVersion=$manifest.inventoryCandidateVersion;EnvironmentOverrides=@{AGONES_SDK_HTTP_PORT=$env:AGONES_SDK_HTTP_PORT;DND_MAP_ENTRY_CRASH_3704_PATH=$mapEntryCrashTracePath};BackendConfiguration=$backend;NetworkGuard='Nine nonloopback rules plus 36 exact-program WFP port filters validated before/during test; backend connected and nonlocal/7890 AccessDenied probes passed.'} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $runDirectory 'launch.json') -Encoding UTF8
 if(-not (Test-FirewallGuard)){throw 'Firewall validation failed before launch; game not launched'}
 
 $bluePedestalFiles=@(Add-DndBluePedestalOverlay)
 $childOptions=@{}
 if ($nearbyCrashTrace) {
  $childOptions.Environment=@{DND_NEARBY_CRASH_3699_PATH=(Join-Path $runDirectory 'nearby-crash-3699.bin')}
 }
 if ($mapEntryCrashTrace) {
  $childOptions.Environment=@{DND_MAP_ENTRY_CRASH_3704_PATH=$mapEntryCrashTracePath}
 }
 $process=Start-Process @childOptions -FilePath $exe -ArgumentList $arguments -WorkingDirectory (Split-Path $exe) -WindowStyle $windowStyle -RedirectStandardOutput (Join-Path $runDirectory 'stdout.txt') -RedirectStandardError (Join-Path $runDirectory 'stderr.txt') -PassThru
 [ordered]@{ProcessId=$process.Id;StartUtc=$process.StartTime.ToUniversalTime().ToString('o');Executable=$exe;SHA256=$manifest.patchedSHA256} | ConvertTo-Json | Out-File -LiteralPath (Join-Path $runDirectory 'owned-client-process.json') -Encoding UTF8 -NoClobber
 $handle=$process.Handle;$launched=$true;State 'testing_with_firewall_network_connected' @{Pid=$process.Id;MaxSeconds=if($SelfServiceSession){$null}else{$Seconds};SelfServiceSession=[bool]$SelfServiceSession}
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $uiWatchAt=-5
 while(-not $process.HasExited -and ($SelfServiceSession -or $watch.Elapsed.TotalSeconds -lt $Seconds)){
 if(-not $SelfServiceSession -and $watch.Elapsed.TotalSeconds-$uiWatchAt -ge 5){
  $uiWatchAt=$watch.Elapsed.TotalSeconds
  if($WorldProbe -in @('entry-profile-server','entry-profile-listen','entry-profile-exec-listen','dungeon-profile-listen','dungeon-profile-listen-nosteam','dungeon-profile-dedicated-nosteam','dungeon-profile-clienthost-nosteam','dungeon-profile-account','login-exec-listen')){
   $bindingEvidence=Assert-DndServerProbeBindings -ProcessId $process.Id -ServerPort 18081
   $bindingEvidence | ConvertTo-Json -Depth 5 | Add-Content -LiteralPath (Join-Path $runDirectory 'server-bindings.jsonl') -Encoding UTF8
  }
  & (Join-Path $PSScriptRoot 'ui-automation\Watchdog.ps1') -RunDirectory $runDirectory
 }
 if(Test-Path -LiteralPath (Join-Path $runDirectory 'automation-stop.json')){$stop=Get-Content -LiteralPath (Join-Path $runDirectory 'automation-stop.json') -Raw | ConvertFrom-Json;$reason='UI automation stopped: '+$stop.Reason;break}
 if($ProbeLoginEnter -and $InteractiveUI -and -not $loginEnterSent -and $watch.Elapsed.TotalSeconds -ge 35){
  $gameLog=Join-Path $runDirectory 'game.log'
  if(Test-Path -LiteralPath $gameLog){
   $lastWidget=@(Select-String -LiteralPath $gameLog -Pattern 'Applying input config for leaf-most node' | Select-Object -Last 1)
   if($lastWidget.Count -eq 1 -and $lastWidget[0].Line -match '\[WB_Login_C_'){
    $loginEnterSent=[DndWindowEvidence]::PostEnterIfForeground($process.Id)
    if($loginEnterSent){[pscustomobject]@{Seconds=[math]::Round($watch.Elapsed.TotalSeconds,2);Pid=$process.Id;Action='One Enter key on observed login background';Guard='Latest UI route is WB_Login_C and foreground belongs to this PID';DeliveryOnly=$true;ResultingLoginUnproven=$true} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'login-enter-action.json') -Encoding UTF8}
   }
  }
 }
 if(-not $InteractiveUI -and -not $stackSampleAttempted -and $watch.Elapsed.TotalSeconds -ge 16){
  $stackSampleAttempted=$true
  $observer=Join-Path $env:DND_SOURCE_ROOT 'tools\WindowStackObserver\bin\Release\net8.0\WindowStackObserver.exe'
  if(@(Active-Interfaces).Count -eq 0){
   & $observer --sample-threads-pid $process.Id (Join-Path $runDirectory 'thread-samples') | Set-Content -LiteralPath (Join-Path $runDirectory 'thread-sample-output.json') -Encoding UTF8
  }
 }
 if(-not $SelfServiceSession -and $InteractiveUI -and $watch.Elapsed.TotalSeconds -ge $nextUiSample){
  $nextUiSample=$watch.Elapsed.TotalSeconds+10
  try{$uiResult=[DndWindowEvidence]::CaptureForegroundClient($process.Id,(Join-Path $runDirectory ('game-window-'+[int]$watch.Elapsed.TotalSeconds+'.bmp')))}catch{$uiResult=$_.Exception.Message}
  $uiSamples += [pscustomobject]@{Seconds=[math]::Round($watch.Elapsed.TotalSeconds,2);Result=$uiResult}
  ConvertTo-Json -InputObject @($uiSamples) | Set-Content -LiteralPath (Join-Path $runDirectory 'ui-capture-results.json') -Encoding UTF8
 }
 if(-not $SelfServiceSession -and $watch.Elapsed.TotalSeconds -ge $nextMemorySample){
  $nextMemorySample=$watch.Elapsed.TotalSeconds+$memorySampleInterval
  $regions=@(@{Name='CallbackHex';Rva=0x69ac3b0;Length=16},@{Name='InitializerHex';Rva=0x69cf420;Length=16},@{Name='ServiceUrlHex';Rva=0xc183070;Length=44})
  if($manifest.version -ge 3){$regions+=@(@{Name='DiscoveryAdapterHex';Rva=[uint32]::Parse($manifest.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=39},@{Name='DiscoveryAdapterCallHex';Rva=0x66a2bd9;Length=5})}
  if($manifest.version -eq 4){$regions+=@(@{Name='LoginObserverCodeHex';Rva=[uint32]::Parse($manifest.observerStubRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=191},@{Name='LoginEventSnapshotHex';Rva=[uint32]::Parse($manifest.observerSnapshotRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=80})}
  if($manifest.version -eq 5){$regions+=@(@{Name='PopupErrorSnapshotHex';Rva=[uint32]::Parse($manifest.observerSnapshotRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=64});foreach($stub in $manifest.observerStubs){$regions+=@{Name=('PopupObserverCode'+$stub.route+'Hex');Rva=[uint32]::Parse($stub.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=$stub.stubBytes};$regions+=@{Name=('PopupObserverCall'+$stub.route+'Hex');Rva=[uint32]::Parse($stub.callSiteRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=5}}}
  if($manifest.version -in @(6,7,8,'9b','10b')){$regions+=@(@{Name='StateObserverSnapshot0Hex';Rva=[uint32]::Parse($manifest.observerSnapshotRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=256},@{Name='StateObserverSnapshot1Hex';Rva=([uint32]::Parse($manifest.observerSnapshotRva.Substring(2),[Globalization.NumberStyles]::HexNumber)+256);Length=256},@{Name='StateObserverSnapshot2Hex';Rva=([uint32]::Parse($manifest.observerSnapshotRva.Substring(2),[Globalization.NumberStyles]::HexNumber)+512);Length=16},@{Name='StateObserverCodeHex';Rva=[uint32]::Parse($manifest.observerStubRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=$manifest.observerCodeBytes},@{Name='StateObserverEntryHex';Rva=[uint32]::Parse($manifest.callSiteRva.Substring(2),[Globalization.NumberStyles]::HexNumber);Length=6})}
  if($manifest.version -in @('9b',11,12,13,14,15,16,17,18,19,20,21,22)){
   $creationSnapshotRva=[uint32]::Parse($manifest.snapshotRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $enumerationRva=[uint32]::Parse($manifest.enumeration.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $enumerationSiteRva=[uint32]::Parse($manifest.enumeration.siteRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $predicateRva=[uint32]::Parse($manifest.predicate.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $predicateSiteRva=[uint32]::Parse($manifest.predicate.siteRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='CreationObserverSnapshotHex';Rva=$creationSnapshotRva;Length=$manifest.snapshotBytes},
    @{Name='CreationEnumerationCodeHex';Rva=$enumerationRva;Length=$manifest.enumeration.stubBytes},
    @{Name='CreationEnumerationEntryHex';Rva=$enumerationSiteRva;Length=13},
    @{Name='CreationPredicateCodeHex';Rva=$predicateRva;Length=$manifest.predicate.stubBytes},
    @{Name='CreationPredicateEntryHex';Rva=$predicateSiteRva;Length=11}
   )
  }
  if($manifest.version -in @('10b',11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,61,62,63,'30b')){$regions+=@(@{Name='AccountCreateCodeHex';Rva=0x68e93e5;Length=16})}
  if($manifest.version -in @(11,12,13,14,15,16,17,18,19,20,21,22)){
   $creationStubRva=[uint32]::Parse($manifest.accountCreateObserver.creationSite.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $creationSiteRva=[uint32]::Parse($manifest.accountCreateObserver.creationSite.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $initStubRva=[uint32]::Parse($manifest.accountCreateObserver.initSite.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $initSiteRva=[uint32]::Parse($manifest.accountCreateObserver.initSite.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='AccountCreateObserverCreationCodeHex';Rva=$creationStubRva;Length=$manifest.accountCreateObserver.creationSite.stubBytes},
    @{Name='AccountCreateObserverCreationEntryHex';Rva=$creationSiteRva;Length=$manifest.accountCreateObserver.creationSite.originalHex.Length/2},
    @{Name='AccountCreateObserverInitCodeHex';Rva=$initStubRva;Length=$manifest.accountCreateObserver.initSite.stubBytes},
    @{Name='AccountCreateObserverInitEntryHex';Rva=$initSiteRva;Length=$manifest.accountCreateObserver.initSite.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(12,13,14,15,16,17,18,19,20,21,22,23,33,34)){
   $contextStubRva=[uint32]::Parse($manifest.contextRole.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $contextSiteRva=[uint32]::Parse($manifest.contextRole.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='ContextRoleCodeHex';Rva=$contextStubRva;Length=$manifest.contextRole.site.stubBytes},
    @{Name='ContextRoleEntryHex';Rva=$contextSiteRva;Length=$manifest.contextRole.site.originalHex.Length/2}
   )
  }
  if($manifest.version -eq 13){
   $loginOptionsStubRva=[uint32]::Parse($manifest.loginOptionsObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $loginOptionsSiteRva=[uint32]::Parse($manifest.loginOptionsObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $loginOptionsSnapshotRva=[uint32]::Parse($manifest.loginOptionsSnapshot.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='LoginOptionsObserverCodeHex';Rva=$loginOptionsStubRva;Length=$manifest.loginOptionsObserver.site.stubBytes},
    @{Name='LoginOptionsObserverEntryHex';Rva=$loginOptionsSiteRva;Length=$manifest.loginOptionsObserver.site.originalHex.Length/2},
    @{Name='LoginOptionsSnapshotHex';Rva=$loginOptionsSnapshotRva;Length=$manifest.loginOptionsSnapshot.bytes}
   )
  }
  if($manifest.version -eq 14){
   $injectionStubRva=[uint32]::Parse($manifest.accountInjection.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $injectionSiteRva=[uint32]::Parse($manifest.accountInjection.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $injectionLiteralRva=[uint32]::Parse($manifest.accountInjection.literalRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='AccountInjectionCodeHex';Rva=$injectionStubRva;Length=$manifest.accountInjection.site.stubBytes},
    @{Name='AccountInjectionEntryHex';Rva=$injectionSiteRva;Length=$manifest.accountInjection.site.originalHex.Length/2},
    @{Name='AccountInjectionLiteralHex';Rva=$injectionLiteralRva;Length=$manifest.accountInjection.literalBytes}
   )
  }
  if($manifest.version -eq 15){
   $overrideStubRva=[uint32]::Parse($manifest.accountResultOverride.override.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $overrideSiteRva=[uint32]::Parse($manifest.accountResultOverride.override.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $cleanupStubRva=[uint32]::Parse($manifest.accountResultOverride.cleanup.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $cleanupSiteRva=[uint32]::Parse($manifest.accountResultOverride.cleanup.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $overrideLiteralRva=[uint32]::Parse($manifest.accountResultOverride.literalRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='AccountOverrideCodeHex';Rva=$overrideStubRva;Length=$manifest.accountResultOverride.override.stubBytes},
    @{Name='AccountOverrideEntryHex';Rva=$overrideSiteRva;Length=$manifest.accountResultOverride.override.originalHex.Length/2},
    @{Name='AccountCleanupCodeHex';Rva=$cleanupStubRva;Length=$manifest.accountResultOverride.cleanup.stubBytes},
    @{Name='AccountCleanupEntryHex';Rva=$cleanupSiteRva;Length=$manifest.accountResultOverride.cleanup.originalHex.Length/2},
    @{Name='AccountOverrideLiteralHex';Rva=$overrideLiteralRva;Length=$manifest.accountResultOverride.literalBytes}
   )
  }
  if($manifest.version -eq 16){
   $gatedOverrideStubRva=[uint32]::Parse($manifest.gatedAccountOverride.override.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $gatedOverrideSiteRva=[uint32]::Parse($manifest.gatedAccountOverride.override.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $gatedCleanupStubRva=[uint32]::Parse($manifest.gatedAccountOverride.cleanup.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $gatedCleanupSiteRva=[uint32]::Parse($manifest.gatedAccountOverride.cleanup.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='GatedAccountOverrideCodeHex';Rva=$gatedOverrideStubRva;Length=$manifest.gatedAccountOverride.override.stubBytes},
    @{Name='GatedAccountOverrideEntryHex';Rva=$gatedOverrideSiteRva;Length=$manifest.gatedAccountOverride.override.originalHex.Length/2},
    @{Name='GatedAccountCleanupCodeHex';Rva=$gatedCleanupStubRva;Length=$manifest.gatedAccountOverride.cleanup.stubBytes},
    @{Name='GatedAccountCleanupEntryHex';Rva=$gatedCleanupSiteRva;Length=$manifest.gatedAccountOverride.cleanup.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(17,21,22)){
   $initObserverStubRva=[uint32]::Parse($manifest.initPlayerObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $initObserverSiteRva=[uint32]::Parse($manifest.initPlayerObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $initObserverSnapshotRva=[uint32]::Parse($manifest.initPlayerObserver.snapshot.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='InitPlayerObserverCodeHex';Rva=$initObserverStubRva;Length=$manifest.initPlayerObserver.site.stubBytes},
    @{Name='InitPlayerObserverEntryHex';Rva=$initObserverSiteRva;Length=$manifest.initPlayerObserver.site.originalHex.Length/2},
    @{Name='InitPlayerSnapshotHex';Rva=$initObserverSnapshotRva;Length=$manifest.initPlayerObserver.snapshot.bytes}
   )
  }
  if($manifest.version -eq 18){
   $callerPreStubRva=[uint32]::Parse($manifest.callerOptions.preCall.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $callerPreSiteRva=[uint32]::Parse($manifest.callerOptions.preCall.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $callerPostStubRva=[uint32]::Parse($manifest.callerOptions.postCall.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $callerPostSiteRva=[uint32]::Parse($manifest.callerOptions.postCall.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='CallerOptionsPreCodeHex';Rva=$callerPreStubRva;Length=$manifest.callerOptions.preCall.stubBytes},
    @{Name='CallerOptionsPreEntryHex';Rva=$callerPreSiteRva;Length=$manifest.callerOptions.preCall.originalHex.Length/2},
    @{Name='CallerOptionsPostCodeHex';Rva=$callerPostStubRva;Length=$manifest.callerOptions.postCall.stubBytes},
    @{Name='CallerOptionsPostEntryHex';Rva=$callerPostSiteRva;Length=$manifest.callerOptions.postCall.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(19,20)){
   $runtimePreStubRva=[uint32]::Parse($manifest.runtimeOptions.preCall.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $runtimePreSiteRva=[uint32]::Parse($manifest.runtimeOptions.preCall.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $runtimePostStubRva=[uint32]::Parse($manifest.runtimeOptions.postCall.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $runtimePostSiteRva=[uint32]::Parse($manifest.runtimeOptions.postCall.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $runtimeSavedRva=[uint32]::Parse($manifest.runtimeOptions.savedR15Rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $runtimeFlagRva=[uint32]::Parse($manifest.runtimeOptions.appliedFlagRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $runtimeOptionsRva=[uint32]::Parse($manifest.runtimeOptions.optionsBufferRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $runtimeFstringRva=[uint32]::Parse($manifest.runtimeOptions.fstringRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='RuntimeOptionsPreCodeHex';Rva=$runtimePreStubRva;Length=[Math]::Min(256,$manifest.runtimeOptions.preCall.stubBytes)},
    @{Name='RuntimeOptionsPreCodeTailHex';Rva=($runtimePreStubRva+[Math]::Min(256,$manifest.runtimeOptions.preCall.stubBytes));Length=[Math]::Max(0,$manifest.runtimeOptions.preCall.stubBytes-256)},
    @{Name='RuntimeOptionsPreEntryHex';Rva=$runtimePreSiteRva;Length=$manifest.runtimeOptions.preCall.originalHex.Length/2},
    @{Name='RuntimeOptionsPostCodeHex';Rva=$runtimePostStubRva;Length=$manifest.runtimeOptions.postCall.stubBytes},
    @{Name='RuntimeOptionsPostEntryHex';Rva=$runtimePostSiteRva;Length=$manifest.runtimeOptions.postCall.originalHex.Length/2},
    @{Name='RuntimeOptionsSavedR15Hex';Rva=$runtimeSavedRva;Length=8},
    @{Name='RuntimeOptionsAppliedFlagHex';Rva=$runtimeFlagRva;Length=4},
    @{Name='RuntimeOptionsFStringHex';Rva=$runtimeFstringRva;Length=16},
    @{Name='RuntimeOptionsStringHex';Rva=$runtimeOptionsRva;Length=$manifest.runtimeOptions.optionsBufferBytes}
   )
  }
  if($manifest.version -eq 21){
   $vtableObserverStubRva=[uint32]::Parse($manifest.vtableObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $vtableObserverSiteRva=[uint32]::Parse($manifest.vtableObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $vtableObserverSnapshotRva=[uint32]::Parse($manifest.vtableObserver.snapshot.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='VtableObserverCodeHex';Rva=$vtableObserverStubRva;Length=$manifest.vtableObserver.site.stubBytes},
    @{Name='VtableObserverEntryHex';Rva=$vtableObserverSiteRva;Length=$manifest.vtableObserver.site.originalHex.Length/2},
    @{Name='VtableObserverSnapshotHex';Rva=$vtableObserverSnapshotRva;Length=$manifest.vtableObserver.snapshot.bytes}
   )
  }
  if($manifest.version -in @(23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,61,62,63,'30b')){
   $handoffEntryStubRva=[uint32]::Parse($manifest.accountHandoff.entry.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $handoffEntrySiteRva=[uint32]::Parse($manifest.accountHandoff.entry.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $handoffInjectionStubRva=[uint32]::Parse($manifest.accountHandoff.injection.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $handoffInjectionSiteRva=[uint32]::Parse($manifest.accountHandoff.injection.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $handoffCleanupStubRva=[uint32]::Parse($manifest.accountHandoff.cleanup.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $handoffCleanupSiteRva=[uint32]::Parse($manifest.accountHandoff.cleanup.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $handoffStateRva=[uint32]::Parse($manifest.accountHandoff.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $handoffLiteralRva=[uint32]::Parse($manifest.accountHandoff.literalRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='AccountHandoffEntryCodeHex';Rva=$handoffEntryStubRva;Length=$manifest.accountHandoff.entry.stubBytes},
    @{Name='AccountHandoffEntrySiteHex';Rva=$handoffEntrySiteRva;Length=$manifest.accountHandoff.entry.originalHex.Length/2},
    @{Name='AccountHandoffInjectionCodeHex';Rva=$handoffInjectionStubRva;Length=$manifest.accountHandoff.injection.stubBytes},
    @{Name='AccountHandoffInjectionSiteHex';Rva=$handoffInjectionSiteRva;Length=$manifest.accountHandoff.injection.originalHex.Length/2},
    @{Name='AccountHandoffCleanupCodeHex';Rva=$handoffCleanupStubRva;Length=$manifest.accountHandoff.cleanup.stubBytes},
    @{Name='AccountHandoffCleanupSiteHex';Rva=$handoffCleanupSiteRva;Length=$manifest.accountHandoff.cleanup.originalHex.Length/2},
    @{Name='AccountHandoffStateHex';Rva=$handoffStateRva;Length=64},
    @{Name='AccountHandoffLiteralHex';Rva=$handoffLiteralRva;Length=$manifest.accountHandoff.literalBytes}
   )
  }
  if($manifest.version -eq 25){
   $beforeServiceStubRva=[uint32]::Parse($manifest.branchDiagnostics.beforeService.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $beforeServiceSiteRva=[uint32]::Parse($manifest.branchDiagnostics.beforeService.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $fallbackStubRva=[uint32]::Parse($manifest.branchDiagnostics.fallback.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $fallbackSiteRva=[uint32]::Parse($manifest.branchDiagnostics.fallback.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $failureStubRva=[uint32]::Parse($manifest.branchDiagnostics.failure.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $failureSiteRva=[uint32]::Parse($manifest.branchDiagnostics.failure.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='AccountBranchBeforeServiceCodeHex';Rva=$beforeServiceStubRva;Length=$manifest.branchDiagnostics.beforeService.stubBytes},
    @{Name='AccountBranchBeforeServiceSiteHex';Rva=$beforeServiceSiteRva;Length=$manifest.branchDiagnostics.beforeService.originalHex.Length/2},
    @{Name='AccountBranchFallbackCodeHex';Rva=$fallbackStubRva;Length=$manifest.branchDiagnostics.fallback.stubBytes},
    @{Name='AccountBranchFallbackSiteHex';Rva=$fallbackSiteRva;Length=$manifest.branchDiagnostics.fallback.originalHex.Length/2},
    @{Name='AccountBranchFailureCodeHex';Rva=$failureStubRva;Length=$manifest.branchDiagnostics.failure.stubBytes},
    @{Name='AccountBranchFailureSiteHex';Rva=$failureSiteRva;Length=$manifest.branchDiagnostics.failure.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(26,27,34,35,36,37,38,39,40,41,42,43,44,45,46,61,62,63)){
   $serviceCallStubRva=[uint32]::Parse($manifest.serviceCallObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $serviceCallSiteRva=[uint32]::Parse($manifest.serviceCallObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='AccountServiceCallCodeHex';Rva=$serviceCallStubRva;Length=$manifest.serviceCallObserver.site.stubBytes},
    @{Name='AccountServiceCallSiteHex';Rva=$serviceCallSiteRva;Length=$manifest.serviceCallObserver.site.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(27,34,35,36,37,38,39,40,41,42,43,44,45,46,61,62,63)){
   $primaryCheckStubRva=[uint32]::Parse($manifest.primaryCheckObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $primaryCheckSiteRva=[uint32]::Parse($manifest.primaryCheckObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='AccountPrimaryCheckCodeHex';Rva=$primaryCheckStubRva;Length=$manifest.primaryCheckObserver.site.stubBytes},
    @{Name='AccountPrimaryCheckSiteHex';Rva=$primaryCheckSiteRva;Length=$manifest.primaryCheckObserver.site.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(28,29,30)){
   $listenHookStubRva=[uint32]::Parse($manifest.listenHook.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $listenHookSiteRva=[uint32]::Parse($manifest.listenHook.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='LocalListenHookCodeHex';Rva=$listenHookStubRva;Length=$manifest.listenHook.site.stubBytes},
    @{Name='LocalListenHookSiteHex';Rva=$listenHookSiteRva;Length=$manifest.listenHook.site.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(29,30)){
   $listenGuardStubRva=[uint32]::Parse($manifest.listenGuard.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $listenGuardSiteRva=[uint32]::Parse($manifest.listenGuard.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='StandaloneListenGuardCodeHex';Rva=$listenGuardStubRva;Length=$manifest.listenGuard.stubBytes},
    @{Name='StandaloneListenGuardSiteHex';Rva=$listenGuardSiteRva;Length=$manifest.listenGuard.originalHex.Length/2}
   )
  }
  if($manifest.version -eq 30){
   $worldTypeGuardStubRva=[uint32]::Parse($manifest.listenWorldTypeGuard.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $worldTypeGuardSiteRva=[uint32]::Parse($manifest.listenWorldTypeGuard.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='ListenWorldTypeGuardCodeHex';Rva=$worldTypeGuardStubRva;Length=$manifest.listenWorldTypeGuard.stubBytes},
    @{Name='ListenWorldTypeGuardSiteHex';Rva=$worldTypeGuardSiteRva;Length=$manifest.listenWorldTypeGuard.originalHex.Length/2}
   )
  }
  if($manifest.version -eq 31){
   $directListenStubRva=[uint32]::Parse($manifest.directListen.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $directListenSiteRva=[uint32]::Parse($manifest.directListen.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='DirectWorldListenCodeHex';Rva=$directListenStubRva;Length=$manifest.directListen.site.stubBytes},
    @{Name='DirectWorldListenSiteHex';Rva=$directListenSiteRva;Length=$manifest.directListen.site.originalHex.Length/2}
   )
  }
  if($manifest.version -eq '30b'){
   $worldTypeGuardSiteRva=[uint32]::Parse($manifest.listenWorldTypeGuard.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(@{Name='ListenWorldTypeGuardSiteHex';Rva=$worldTypeGuardSiteRva;Length=$manifest.listenWorldTypeGuard.originalHex.Length/2})
  }
  if($manifest.version -eq 32){
   $directListenStubRva=[uint32]::Parse($manifest.directListen.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $directListenSiteRva=[uint32]::Parse($manifest.directListen.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='DirectWorldListenCodeHex';Rva=$directListenStubRva;Length=$manifest.directListen.site.stubBytes},
    @{Name='DirectWorldListenSiteHex';Rva=$directListenSiteRva;Length=$manifest.directListen.site.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(33,34,35,36,37,38,39,40,41,42,43,44,45,46,61,62,63)){
   $earlyListenStubRva=[uint32]::Parse($manifest.earlyListenOption.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $earlyListenSiteRva=[uint32]::Parse($manifest.earlyListenOption.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='EarlyListenOptionCodeHex';Rva=$earlyListenStubRva;Length=$manifest.earlyListenOption.site.stubBytes},
    @{Name='EarlyListenOptionSiteHex';Rva=$earlyListenSiteRva;Length=$manifest.earlyListenOption.site.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(35,36,37,38,39,40,41,42,43,44,45,46,61,62,63)){
   $listenNetModeStubRva=[uint32]::Parse($manifest.listenNetModeAcceptance.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $listenNetModeSiteRva=[uint32]::Parse($manifest.listenNetModeAcceptance.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
   $regions+=@(
    @{Name='ListenNetModeCodeHex';Rva=$listenNetModeStubRva;Length=$manifest.listenNetModeAcceptance.site.stubBytes},
    @{Name='ListenNetModeSiteHex';Rva=$listenNetModeSiteRva;Length=$manifest.listenNetModeAcceptance.site.originalHex.Length/2}
   )
  }
  if($manifest.version -in @(40,41,42,43,44,45,46,61,62,63)){
    $pawnReturnStubRva=[uint32]::Parse($manifest.pawnReturnObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $pawnReturnSiteRva=[uint32]::Parse($manifest.pawnReturnObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $pawnReturnStateRva=[uint32]::Parse($manifest.pawnReturnObserver.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $regions+=@(
     @{Name='PawnReturnCodeHex';Rva=$pawnReturnStubRva;Length=$manifest.pawnReturnObserver.site.stubBytes},
     @{Name='PawnReturnSiteHex';Rva=$pawnReturnSiteRva;Length=$manifest.pawnReturnObserver.site.patchedHex.Length/2},
     @{Name='PawnReturnStateHex';Rva=$pawnReturnStateRva;Length=$manifest.pawnReturnObserver.stateBytes}
    )
   }
  if($manifest.version -in @(41,42,43,44,45,46,61,62,63)){
    $controllerBranchStubRva=[uint32]::Parse($manifest.controllerBranchObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $controllerBranchSiteRva=[uint32]::Parse($manifest.controllerBranchObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $controllerBranchStateRva=[uint32]::Parse($manifest.controllerBranchObserver.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $regions+=@(
     @{Name='ControllerBranchCodeHex';Rva=$controllerBranchStubRva;Length=$manifest.controllerBranchObserver.site.stubBytes},
     @{Name='ControllerBranchSiteHex';Rva=$controllerBranchSiteRva;Length=$manifest.controllerBranchObserver.site.patchedHex.Length/2},
     @{Name='ControllerBranchStateHex';Rva=$controllerBranchStateRva;Length=$manifest.controllerBranchObserver.stateBytes}
    )
   }
  if($manifest.version -in @(42,43,44,45,46,61,62,63)){
    $postLoginStubRva=[uint32]::Parse($manifest.postLoginObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $postLoginSiteRva=[uint32]::Parse($manifest.postLoginObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $postLoginStateRva=[uint32]::Parse($manifest.postLoginObserver.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $regions+=@(
     @{Name='PostLoginCodeHex';Rva=$postLoginStubRva;Length=$manifest.postLoginObserver.site.stubBytes},
     @{Name='PostLoginSiteHex';Rva=$postLoginSiteRva;Length=$manifest.postLoginObserver.site.patchedHex.Length/2},
     @{Name='PostLoginStateHex';Rva=$postLoginStateRva;Length=$manifest.postLoginObserver.stateBytes}
    )
   }
  if($manifest.version -in @(43,44,45,46,61,62,63)){
    $restartStubRva=[uint32]::Parse($manifest.restartBranchObserver.restartPlayer.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $restartSiteRva=[uint32]::Parse($manifest.restartBranchObserver.restartPlayer.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $restartStateRva=[uint32]::Parse($manifest.restartBranchObserver.restartPlayer.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $restartAtStartStubRva=[uint32]::Parse($manifest.restartBranchObserver.restartPlayerAtPlayerStart.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $restartAtStartSiteRva=[uint32]::Parse($manifest.restartBranchObserver.restartPlayerAtPlayerStart.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $restartAtStartStateRva=[uint32]::Parse($manifest.restartBranchObserver.restartPlayerAtPlayerStart.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $regions+=@(
     @{Name='RestartPlayerCodeHex';Rva=$restartStubRva;Length=$manifest.restartBranchObserver.restartPlayer.site.stubBytes},
     @{Name='RestartPlayerSiteHex';Rva=$restartSiteRva;Length=$manifest.restartBranchObserver.restartPlayer.site.patchedHex.Length/2},
     @{Name='RestartPlayerStateHex';Rva=$restartStateRva;Length=$manifest.restartBranchObserver.restartPlayer.stateBytes},
     @{Name='RestartPlayerAtStartCodeHex';Rva=$restartAtStartStubRva;Length=$manifest.restartBranchObserver.restartPlayerAtPlayerStart.site.stubBytes},
     @{Name='RestartPlayerAtStartSiteHex';Rva=$restartAtStartSiteRva;Length=$manifest.restartBranchObserver.restartPlayerAtPlayerStart.site.patchedHex.Length/2},
     @{Name='RestartPlayerAtStartStateHex';Rva=$restartAtStartStateRva;Length=$manifest.restartBranchObserver.restartPlayerAtPlayerStart.stateBytes}
    )
   }
   if($manifest.version -in @(44,45,46,61,62,63)){
    $handleStartingStubRva=[uint32]::Parse($manifest.handleStartingPlayerObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $handleStartingSiteRva=[uint32]::Parse($manifest.handleStartingPlayerObserver.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $handleStartingStateRva=[uint32]::Parse($manifest.handleStartingPlayerObserver.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $regions+=@(
     @{Name='HandleStartingPlayerCodeHex';Rva=$handleStartingStubRva;Length=$manifest.handleStartingPlayerObserver.site.stubBytes},
     @{Name='HandleStartingPlayerSiteHex';Rva=$handleStartingSiteRva;Length=$manifest.handleStartingPlayerObserver.site.patchedHex.Length/2},
     @{Name='HandleStartingPlayerStateHex';Rva=$handleStartingStateRva;Length=$manifest.handleStartingPlayerObserver.stateBytes}
    )
   }
   if($manifest.version -in @(45,46,61,62,63)){
    $localStartGateStubRva=[uint32]::Parse($manifest.localStartGate.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $localStartGateSiteRva=[uint32]::Parse($manifest.localStartGate.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $regions+=@(
     @{Name='LocalStartGateCodeHex';Rva=$localStartGateStubRva;Length=$manifest.localStartGate.site.stubBytes},
     @{Name='LocalStartGateSiteHex';Rva=$localStartGateSiteRva;Length=$manifest.localStartGate.site.originalHex.Length/2}
    )
   }
   if($manifest.version -eq 46){
    $spawnActorIdentityStubRva=[uint32]::Parse($manifest.spawnActorIdentity.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $spawnActorIdentitySiteRva=[uint32]::Parse($manifest.spawnActorIdentity.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $spawnActorIdentityStateRva=[uint32]::Parse($manifest.spawnActorIdentity.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $regions+=@(
     @{Name='SpawnActorIdentityCodeHex';Rva=$spawnActorIdentityStubRva;Length=$manifest.spawnActorIdentity.site.stubBytes},
     @{Name='SpawnActorIdentitySiteHex';Rva=$spawnActorIdentitySiteRva;Length=$manifest.spawnActorIdentity.site.patchedHex.Length/2},
     @{Name='SpawnActorIdentityStateHex';Rva=$spawnActorIdentityStateRva;Length=$manifest.spawnActorIdentity.stateBytes}
    )
   }
   if($manifest.version -eq 47){
    $worldContextStubRva=[uint32]::Parse($manifest.constructorPatch.stub.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $worldContextSiteRva=[uint32]::Parse($manifest.constructorPatch.site.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $worldContextStateRva=[uint32]::Parse($manifest.constructorPatch.state.rva.Substring(2),[Globalization.NumberStyles]::HexNumber)
    $regions+=@(
     @{Name='WorldContextDedicatedCodeHex';Rva=$worldContextStubRva;Length=$manifest.constructorPatch.stub.bytes},
     @{Name='WorldContextDedicatedSiteHex';Rva=$worldContextSiteRva;Length=$manifest.constructorPatch.site.originalHex.Length/2},
     @{Name='WorldContextDedicatedStateHex';Rva=$worldContextStateRva;Length=$manifest.constructorPatch.state.bytes}
    )
    if($manifest.inherited.accountHandoff){
     $handoffEntryStubRva=[uint32]::Parse($manifest.inherited.accountHandoff.entry.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
     $handoffInjectionStubRva=[uint32]::Parse($manifest.inherited.accountHandoff.injection.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
     $handoffStateRva=[uint32]::Parse($manifest.inherited.accountHandoff.stateRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
     $regions+=@(
      @{Name='AccountHandoffEntryCodeHex';Rva=$handoffEntryStubRva;Length=$manifest.inherited.accountHandoff.entry.stubBytes},
      @{Name='AccountHandoffInjectionCodeHex';Rva=$handoffInjectionStubRva;Length=$manifest.inherited.accountHandoff.injection.stubBytes},
      @{Name='AccountHandoffStateHex';Rva=$handoffStateRva;Length=64}
     )
    }
    if($manifest.inherited.serviceCallObserver){
     $serviceCallStubRva=[uint32]::Parse($manifest.inherited.serviceCallObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
     $regions+=@{Name='AccountServiceCallCodeHex';Rva=$serviceCallStubRva;Length=$manifest.inherited.serviceCallObserver.site.stubBytes}
    }
    if($manifest.inherited.primaryCheckObserver){
     $primaryCheckStubRva=[uint32]::Parse($manifest.inherited.primaryCheckObserver.site.stubRva.Substring(2),[Globalization.NumberStyles]::HexNumber)
     $regions+=@{Name='AccountPrimaryCheckCodeHex';Rva=$primaryCheckStubRva;Length=$manifest.inherited.primaryCheckObserver.site.stubBytes}
    }
   }
  $memorySamples += Read-DndMemoryEvidence -Process $process -Regions $regions -Seconds $watch.Elapsed.TotalSeconds
   if($manifest.version -eq 47){
    $latestSample=$memorySamples[-1]
    $contextStateHex=$latestSample.WorldContextDedicatedStateHex
    if(-not $latestSample.Error -and $contextStateHex -and $contextStateHex.Length -ge 16){
     $contextStateBytes=[Convert]::FromHexString($contextStateHex)
     $contextPointer=[BitConverter]::ToUInt64($contextStateBytes,0)
     $latestSample | Add-Member -NotePropertyName WorldContextPointer -NotePropertyValue ('0x{0:X}' -f $contextPointer) -Force
     $latestSample | Add-Member -NotePropertyName WorldContextConstructorCount -NotePropertyValue ([BitConverter]::ToUInt32($contextStateBytes,8)) -Force
     if($contextPointer -ne 0){
      try{$latestSample | Add-Member -NotePropertyName WorldContextDedicatedWordHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($contextPointer+0x23C),2)) -Force}
      catch{$latestSample | Add-Member -NotePropertyName WorldContextDedicatedReadError -NotePropertyValue $_.Exception.Message -Force}
     }
    }
    if($manifest.inherited.accountHandoff -and $latestSample.AccountHandoffStateHex -and $latestSample.AccountHandoffStateHex.Length -eq 128){
     $accountStateBytes=[Convert]::FromHexString($latestSample.AccountHandoffStateHex)
     $latestSample | Add-Member -NotePropertyName AccountHandoffMarker -NotePropertyValue ([Text.Encoding]::ASCII.GetString($accountStateBytes,32,4)) -Force
     $latestSample | Add-Member -NotePropertyName AccountHandoffCallCount -NotePropertyValue ([BitConverter]::ToUInt32($accountStateBytes,4)) -Force
     $latestSample | Add-Member -NotePropertyName AccountHandoffInjectionCount -NotePropertyValue ([BitConverter]::ToUInt32($accountStateBytes,40)) -Force
     if($manifest.inherited.serviceCallObserver){$latestSample | Add-Member -NotePropertyName AccountServiceResult -NotePropertyValue $accountStateBytes[$manifest.inherited.serviceCallObserver.stateOffsets.serviceResult] -Force}
     if($manifest.inherited.primaryCheckObserver){$latestSample | Add-Member -NotePropertyName AccountPrimaryCheckResult -NotePropertyValue $accountStateBytes[$manifest.inherited.primaryCheckObserver.resultOffset] -Force}
    }
   }
   if($manifest.version -in @(40,41,42,43,44,45,46,61,62,63) -and -not $pawnObjectCaptured){
    $latestSample=$memorySamples[-1]
    $pawnStateHex=$latestSample.PawnReturnStateHex
    if(-not $latestSample.Error -and $pawnStateHex -and $pawnStateHex.Length -eq 32){
     $pawnStateBytes=[Convert]::FromHexString($pawnStateHex)
     $pawnPointer=[BitConverter]::ToUInt64($pawnStateBytes,0)
     if($pawnPointer -ne 0 -and [BitConverter]::ToUInt32($pawnStateBytes,8) -gt 0){
      try{
       $pawnObjectHex=[DndMemoryObservation]::ReadHexAt($process.Id,[long]$pawnPointer,2048)
       $pawnObjectBytes=[Convert]::FromHexString($pawnObjectHex)
       $pawnClassPointer=[BitConverter]::ToUInt64($pawnObjectBytes,16)
       $pawnClassHex=[DndMemoryObservation]::ReadHexAt($process.Id,[long]$pawnClassPointer,256)
       $latestSample | Add-Member -NotePropertyName PawnObjectPointer -NotePropertyValue ('0x{0:X}' -f $pawnPointer) -Force
       $latestSample | Add-Member -NotePropertyName PawnObjectHeadHex -NotePropertyValue $pawnObjectHex -Force
       $latestSample | Add-Member -NotePropertyName PawnClassPointer -NotePropertyValue ('0x{0:X}' -f $pawnClassPointer) -Force
       $latestSample | Add-Member -NotePropertyName PawnClassHeadHex -NotePropertyValue $pawnClassHex -Force
       $pawnClassBytes=[Convert]::FromHexString($pawnClassHex)
       $pawnClassNameId=[BitConverter]::ToUInt32($pawnClassBytes,24)
       $latestSample | Add-Member -NotePropertyName PawnClassNameId -NotePropertyValue ('0x{0:X8}' -f $pawnClassNameId) -Force
       $pawnObjectCaptured=$true
      }catch{
       $latestSample | Add-Member -NotePropertyName PawnObjectCaptureError -NotePropertyValue $_.Exception.Message -Force
      }
     }
    }
   }
   if($manifest.version -in @(41,42,43,44,45,46,61,62,63)){
    $latestSample=$memorySamples[-1]
    $pawnStateHex=$latestSample.PawnReturnStateHex
    if(-not $latestSample.Error -and $pawnStateHex -and $pawnStateHex.Length -eq 32){
     $pawnStateBytes=[Convert]::FromHexString($pawnStateHex)
     $controllerPointer=[BitConverter]::ToUInt64($pawnStateBytes,0)
     if($controllerPointer -ne 0){
      try{
       $latestSample | Add-Member -NotePropertyName ControllerPawnPrivateHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($controllerPointer+0x2E8),8)) -Force
       $latestSample | Add-Member -NotePropertyName ControllerLegacyOffset320Hex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($controllerPointer+0x320),8)) -Force
       $latestSample | Add-Member -NotePropertyName ControllerAcknowledgedPawnHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($controllerPointer+0x350),8)) -Force
       $latestSample | Add-Member -NotePropertyName ControllerPlayerHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($controllerPointer+0x348),8)) -Force
       $playerInputHex=[DndMemoryObservation]::ReadHexAt($process.Id,[long]($controllerPointer+0x420),8)
       $latestSample | Add-Member -NotePropertyName ControllerPlayerInputHex -NotePropertyValue $playerInputHex -Force
       $playerInputPointer=[BitConverter]::ToUInt64([Convert]::FromHexString($playerInputHex),0)
       if($playerInputPointer -ne 0){
        $latestSample | Add-Member -NotePropertyName PlayerInputAppliedContextsHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($playerInputPointer+0x688),64)) -Force
       }
      }catch{
       $latestSample | Add-Member -NotePropertyName ControllerPossessionReadError -NotePropertyValue $_.Exception.Message -Force
      }
     }
    }
    if($manifest.version -in @(43,44,45,46,61,62,63)){
     $branchStateHex=$latestSample.ControllerBranchStateHex
     if($branchStateHex -and $branchStateHex.Length -eq 64){
      try{
       $branchBytes=[Convert]::FromHexString($branchStateHex)
       $gameModePointer=[BitConverter]::ToUInt64($branchBytes,0)
       if($gameModePointer -ne 0){
        $latestSample | Add-Member -NotePropertyName GameModeStartAsSpectatorHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($gameModePointer+0x340),4)) -Force
        $latestSample | Add-Member -NotePropertyName GameModeFlagByte328Hex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($gameModePointer+0x328),4)) -Force
        $latestSample | Add-Member -NotePropertyName GameModePlayerControllerClassHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($gameModePointer+0x2C8),8)) -Force
        $latestSample | Add-Member -NotePropertyName GameModeDefaultPawnClassHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($gameModePointer+0x2E0),8)) -Force
       }
       $controllerBytes=[Convert]::FromHexString($pawnStateHex)
       $controllerPointer=[BitConverter]::ToUInt64($controllerBytes,0)
       if($controllerPointer -ne 0){
        $playerStateHex=[DndMemoryObservation]::ReadHexAt($process.Id,[long]($controllerPointer+0x2B0),8)
        $latestSample | Add-Member -NotePropertyName ControllerPlayerStateHex -NotePropertyValue $playerStateHex -Force
        $playerStatePointer=[BitConverter]::ToUInt64([Convert]::FromHexString($playerStateHex),0)
        if($playerStatePointer -ne 0){
         $latestSample | Add-Member -NotePropertyName PlayerStateSpectatorFlagsHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($playerStatePointer+0x360),4)) -Force
        }
       }
      }catch{
       $latestSample | Add-Member -NotePropertyName SpectatorStateReadError -NotePropertyValue $_.Exception.Message -Force
      }
     }
    }
    if($manifest.version -in @(45,46,61,62,63) -and -not $acknowledgedPawnObjectCaptured){
     $ackPawnHex=$latestSample.ControllerAcknowledgedPawnHex
     if(-not $latestSample.Error -and $ackPawnHex -and $ackPawnHex.Length -eq 16){
      $ackPawnPointer=[BitConverter]::ToUInt64([Convert]::FromHexString($ackPawnHex),0)
      if($ackPawnPointer -ne 0){
       try{
        $ackPawnObjectHex=[DndMemoryObservation]::ReadHexAt($process.Id,[long]$ackPawnPointer,2048)
        $ackPawnObjectBytes=[Convert]::FromHexString($ackPawnObjectHex)
        $ackPawnClassPointer=[BitConverter]::ToUInt64($ackPawnObjectBytes,16)
        $ackPawnClassHex=[DndMemoryObservation]::ReadHexAt($process.Id,[long]$ackPawnClassPointer,256)
        $latestSample | Add-Member -NotePropertyName AcknowledgedPawnObjectPointer -NotePropertyValue ('0x{0:X}' -f $ackPawnPointer) -Force
        $latestSample | Add-Member -NotePropertyName AcknowledgedPawnObjectHeadHex -NotePropertyValue $ackPawnObjectHex -Force
        $latestSample | Add-Member -NotePropertyName AcknowledgedPawnClassPointer -NotePropertyValue ('0x{0:X}' -f $ackPawnClassPointer) -Force
        $latestSample | Add-Member -NotePropertyName AcknowledgedPawnClassHeadHex -NotePropertyValue $ackPawnClassHex -Force
        $ackPawnClassNameId=[BitConverter]::ToUInt32([Convert]::FromHexString($ackPawnClassHex),24)
        $latestSample | Add-Member -NotePropertyName AcknowledgedPawnClassNameId -NotePropertyValue ('0x{0:X8}' -f $ackPawnClassNameId) -Force
        $ackPawnRootComponentPointer=[BitConverter]::ToUInt64($ackPawnObjectBytes,0x1B8)
        if($ackPawnRootComponentPointer -ne 0){
         $latestSample | Add-Member -NotePropertyName AcknowledgedPawnRootComponentPointer -NotePropertyValue ('0x{0:X}' -f $ackPawnRootComponentPointer) -Force
         $latestSample | Add-Member -NotePropertyName AcknowledgedPawnRootRelativeLocationHex -NotePropertyValue ([DndMemoryObservation]::ReadHexAt($process.Id,[long]($ackPawnRootComponentPointer+0x148),24)) -Force
        }
        $controllerReferenceOffsets=[Collections.Generic.List[int]]::new()
        $playerStateReferenceOffsets=[Collections.Generic.List[int]]::new()
        $playerStateBytes=if($latestSample.ControllerPlayerStateHex -and $latestSample.ControllerPlayerStateHex.Length -eq 16){[Convert]::FromHexString($latestSample.ControllerPlayerStateHex)}else{$null}
        $playerStatePointer=if($playerStateBytes){[BitConverter]::ToUInt64($playerStateBytes,0)}else{0}
        for($objectOffset=0;$objectOffset -le $ackPawnObjectBytes.Length-8;$objectOffset+=8){
         $objectValue=[BitConverter]::ToUInt64($ackPawnObjectBytes,$objectOffset)
         if($controllerPointer -ne 0 -and $objectValue -eq $controllerPointer){$controllerReferenceOffsets.Add($objectOffset)}
         if($playerStatePointer -ne 0 -and $objectValue -eq $playerStatePointer){$playerStateReferenceOffsets.Add($objectOffset)}
        }
        $latestSample | Add-Member -NotePropertyName AcknowledgedPawnControllerReferenceOffsets -NotePropertyValue @($controllerReferenceOffsets) -Force
        $latestSample | Add-Member -NotePropertyName AcknowledgedPawnPlayerStateReferenceOffsets -NotePropertyValue @($playerStateReferenceOffsets) -Force
        $acknowledgedPawnObjectCaptured=$true
        if($CaptureRuntimeNames -and -not $runtimeNameScanAttempted){
         $runtimeNameScanAttempted=$true
         if(-not ('DndRuntimeNameScanner' -as [type])){Add-Type -Path (Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'RuntimeNameScanner.cs')}
         $runtimeNames=@(
          ([DndRuntimeNameScanner]::ScanAscii($process.Id,'IMC_KBM_Movement',32,1073741824)|ConvertFrom-Json),
          ([DndRuntimeNameScanner]::ScanAscii($process.Id,'BP_DCPlayerController_C',32,1073741824)|ConvertFrom-Json),
          ([DndRuntimeNameScanner]::ScanAscii($process.Id,'BP_PlayerCharacterDungeon_C',32,1073741824)|ConvertFrom-Json)
         )
         ConvertTo-Json -InputObject @($runtimeNames) -Depth 6 | Set-Content -LiteralPath (Join-Path $runDirectory 'runtime-name-scan.json') -Encoding UTF8
        }
       }catch{
        $latestSample | Add-Member -NotePropertyName AcknowledgedPawnObjectCaptureError -NotePropertyValue $_.Exception.Message -Force
       }
      }
     }
    if($CaptureInputGraph -and -not $inputGraphScanAttempted -and $latestSample.ControllerAcknowledgedPawnHex -and $latestSample.ControllerAcknowledgedPawnHex -ne '0000000000000000'){
     try{
      $localPlayerPointer=if($latestSample.ControllerPlayerHex -and $latestSample.ControllerPlayerHex.Length -eq 16){[BitConverter]::ToUInt64([Convert]::FromHexString($latestSample.ControllerPlayerHex),0)}else{0}
      if($localPlayerPointer -eq 0){throw 'Controller Player pointer is zero'}
      if($process.HasExited){throw 'Owned process exited before input graph capture'}
      if(-not ('DndRuntimeInputGraphScanner' -as [type])){Add-Type -Path (Join-Path $PSScriptRoot 'RuntimeInputGraphScanner.cs')}
      $moduleBase=$process.MainModule.BaseAddress.ToInt64()
      $moduleSize=$process.MainModule.ModuleMemorySize
      $inputGraph=[DndRuntimeInputGraphScanner]::ScanAllObjectChunks($process.Id,$moduleBase,$moduleSize,[long]$localPlayerPointer,0x1061)
      $inputGraph | Set-Content -LiteralPath (Join-Path $runDirectory 'runtime-input-graph.json') -Encoding UTF8
      $inputGraphScanAttempted=$true
     }catch{
      [ordered]@{Reason=$_.Exception.Message;Utc=[DateTime]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'runtime-input-graph-error.json') -Encoding UTF8
      $inputGraphScanAttempted=$true
     }
    }
    }
   }
  Save-DndMemoryEvidence -Samples @($memorySamples) -Path (Join-Path $runDirectory 'memory-samples.json')
  if($SimpleMenuProbe -and $manifest.version -eq 45 -and -not $simpleMenuProbeAttempted -and $watch.Elapsed.TotalSeconds -ge 8){
   $gameLogPath=Join-Path $runDirectory 'game.log'
   $latestSample=$memorySamples[-1]
   $ackPawnReady=$latestSample.ControllerAcknowledgedPawnHex -and $latestSample.ControllerAcknowledgedPawnHex -ne '0000000000000000'
   $dungeonUiReady=(Test-Path -LiteralPath $gameLogPath) -and [bool](Select-String -LiteralPath $gameLogPath -Pattern 'WB_DungeonGroupMain' -Quiet)
   if($ackPawnReady -and $dungeonUiReady){
    $simpleMenuProbeAttempted=$true
    try{
     & (Join-Path $PSScriptRoot 'ui-automation\Invoke-SimpleMenuProbe.ps1') -RunDirectory $runDirectory -Key Escape | Out-Host
    }catch{
     [ordered]@{Reason=$_.Exception.Message;Utc=[DateTime]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'simple-menu-probe-error.json') -Encoding UTF8
    }
   }
  }
  if($SimpleMovementProbe -and $manifest.version -in @(45,61,62,63) -and -not $simpleMovementProbeAttempted -and $watch.Elapsed.TotalSeconds -ge 12){
   $gameLogPath=Join-Path $runDirectory 'game.log'
   $latestSample=$memorySamples[-1]
   $ackPawnReady=$latestSample.ControllerAcknowledgedPawnHex -and $latestSample.ControllerAcknowledgedPawnHex -ne '0000000000000000'
   $dungeonUiReady=(Test-Path -LiteralPath $gameLogPath) -and [bool](Select-String -LiteralPath $gameLogPath -Pattern 'WB_DungeonGroupMain' -Quiet)
   if($ackPawnReady -and $dungeonUiReady){
    $simpleMovementProbeAttempted=$true
    try{
     & (Join-Path $PSScriptRoot 'ui-automation\Invoke-SimpleMovementProbe.ps1') -RunDirectory $runDirectory | Out-Host
    }catch{
     [ordered]@{Reason=$_.Exception.Message;Utc=[DateTime]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'simple-movement-probe-error.json') -Encoding UTF8
    }
   }
  }
  if($MemoryMovementProbe -and $manifest.version -in @(45,64,65,66,67,68) -and -not $memoryMovementProbeAttempted -and $watch.Elapsed.TotalSeconds -ge 12){
   $gameLogPath=Join-Path $runDirectory 'game.log'
   $dungeonUiReady=(Test-Path -LiteralPath $gameLogPath) -and [bool](Select-String -LiteralPath $gameLogPath -Pattern 'BP_PlayerCharacterDungeon_C|WB_DungeonGroupMain' -Quiet)
   if($dungeonUiReady){
    $memoryMovementProbeAttempted=$true
    try{
     & (Join-Path $PSScriptRoot 'ui-automation\Invoke-NormalWorldMemoryInputProbe.ps1') -RunDirectory $runDirectory -ClientPid $process.Id -ObserveOnly | Out-Host
    }catch{
     [ordered]@{Reason=$_.Exception.Message;InnerException=$_.Exception.InnerException.Message;StackTrace=$_.ScriptStackTrace;Utc=[DateTime]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'normal-world-memory-input-probe-error.json') -Encoding UTF8
    }
   }
  }
 }if(-not (Test-FirewallGuard)){$reason='Firewall validation failed during test; game stopped';break};if(-not $SelfServiceSession){$samples += [pscustomobject]@{Seconds=[math]::Round($watch.Elapsed.TotalSeconds,2);WorkingSet=$process.WorkingSet64};foreach($entry in @([DndTcpObservation]::Read($process.Id))){$connections += [pscustomobject]@{Seconds=[math]::Round($watch.Elapsed.TotalSeconds,2);State=$entry.State;LocalAddress=$entry.LocalAddress;LocalPort=$entry.LocalPort;RemoteAddress=$entry.RemoteAddress;RemotePort=$entry.RemotePort}}};Start-Sleep -Milliseconds 100;$process.Refresh()}
 if(-not $process.HasExited){$stayedAlive=($reason -eq $null);$process.Kill();$null=$process.WaitForExit(3000)};$process.Refresh();$exitCode=$process.ExitCode
}catch{$reason=$_.Exception.Message}finally{
 if($process -and -not $process.HasExited){$process.Kill();$null=$process.WaitForExit(3000)}
 $overlayCleanupError=$null
 try{Remove-DndBluePedestalOverlay -Files $bluePedestalFiles -Processes @($process)}catch{$overlayCleanupError=$_;$reason=(@($reason,('Blue pedestal cleanup: '+$_.Exception.Message)) -ne $null) -join ' / '}
 Save-DndMemoryEvidence -Samples @($memorySamples) -Path (Join-Path $runDirectory 'memory-samples.json')
 $connections | Export-Csv -LiteralPath (Join-Path $runDirectory 'tcp-samples.csv') -NoTypeInformation -Encoding UTF8
 $samples | Export-Csv -LiteralPath (Join-Path $runDirectory 'process-samples.csv') -NoTypeInformation -Encoding UTF8
 if($launched -and (Test-Path -LiteralPath $serverLog)){$stream=[IO.File]::Open($serverLog,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite);try{$null=$stream.Seek($offset,[IO.SeekOrigin]::Begin);$reader=New-Object IO.StreamReader($stream);$text=$reader.ReadToEnd();$reader.Dispose()}finally{$stream.Dispose()};$text | Set-Content -LiteralPath (Join-Path $runDirectory 'backend-events.jsonl') -Encoding UTF8}
 $after=@(Get-ChildItem -LiteralPath $source -Recurse -File | Select-Object FullName,Length,LastWriteTimeUtc);$diff=@(Compare-Object $before $after -Property FullName,Length,LastWriteTimeUtc)
 $result=[ordered]@{GameLaunched=$launched;Pid=if($process){$process.Id}else{$null};StayedAliveToDeadline=$stayedAlive;ExitCode=$exitCode;Reason=$reason;SourceMetadataDifferences=$diff.Count;LocalConnectionObserved=@($connections | Where-Object {$_.RemoteAddress -eq '127.0.0.1' -and $_.RemotePort -in @(18080,18081)}).Count -gt 0;InteractiveUI=[bool]$InteractiveUI;MemorySampleCount=$memorySamples.Count;MemoryEvidencePresent=(Test-Path -LiteralPath (Join-Path $runDirectory 'memory-samples.json'));ObjectiveComplete=$false;SelfServiceSession=[bool]$SelfServiceSession;RunDirectory=$runDirectory}
 $result | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'result.json') -Encoding UTF8
 State 'finished_game_stopped_firewall_remains_active' $result
 Write-Host 'TEST FINISHED: game stopped. Firewall remains active; network was kept connected.' -ForegroundColor Green
 'The owned test process has stopped. Scoped DND firewall rules remain active.' | Set-Content -LiteralPath (Join-Path $runDirectory 'completed.txt') -Encoding UTF8
}
$result | ConvertTo-Json
if($overlayCleanupError){throw $overlayCleanupError}


































