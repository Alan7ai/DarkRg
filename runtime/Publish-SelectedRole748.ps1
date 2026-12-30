param([switch]$Publish,[Parameter(Mandatory)][string]$Configuration,[Parameter(Mandatory)][string]$Payload)
$ErrorActionPreference='Stop'
if(-not $Publish){throw 'Explicit controlled publication switch required'}
$project=Split-Path $PSScriptRoot -Parent
$prefix=[IO.Path]::GetFullPath((Join-Path $project 'runtime/runs'))+[IO.Path]::DirectorySeparatorChar
$configPath=[IO.Path]::GetFullPath($Configuration);$payloadPath=[IO.Path]::GetFullPath($Payload)
if(-not $configPath.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -or (Split-Path $configPath -Parent) -ne (Split-Path $payloadPath -Parent)){throw 'Role files must belong to the same controlled project run'}
$runDirectory=Split-Path $configPath -Parent
$cfg=Get-Content -LiteralPath $configPath -Raw|ConvertFrom-Json
$data=Get-Content -LiteralPath $payloadPath -Raw|ConvertFrom-Json
$expected=$cfg.expectedHost
if($cfg.version -ne 748 -or $cfg.enabled -ne $true -or $expected.runName -ne (Split-Path $runDirectory -Leaf)){throw 'Explicit controlled role configuration required'}
$receiptPath=[IO.Path]::GetFullPath([string]$cfg.receiptPath)
if((Split-Path $receiptPath -Parent) -ne $runDirectory){throw 'Host receipt outside controlled run'}
$receipt=Get-Content -LiteralPath $receiptPath -Raw|ConvertFrom-Json
foreach($field in @('runName','runNonce','pid','startUtc','executablePath','sha256','expiresAt')){
 if([string]$expected.$field -ne [string]$receipt.$field -or [string]$expected.$field -ne [string]$data.host.$field){throw "Role host binding mismatch: $field"}
}
if(([DateTimeOffset]$expected.expiresAt) -le [DateTimeOffset]::UtcNow -or [string]$data.worldSessionId -notmatch '^psess-' -or -not $data.selectionToken){throw 'Role assignment unavailable or expired'}
$manifestPath=[IO.Path]::GetFullPath([string]$cfg.candidateManifest)
if(-not $manifestPath.StartsWith([IO.Path]::GetFullPath((Join-Path $project 'runtime/patches'))+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Candidate manifest outside project patches'}
$manifest=Get-Content -LiteralPath $manifestPath -Raw|ConvertFrom-Json
if($manifest.candidateSHA256 -ne $expected.sha256 -or (Get-FileHash -LiteralPath $manifest.candidate -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected.sha256){throw 'Controlled candidate hash mismatch'}
& (Join-Path $PSScriptRoot 'Test-FirewallCopy.ps1') -HostLifecycleV72Check | Out-Null
Add-Type -Path (Join-Path $PSScriptRoot 'SelectedRoleRecord748.cs')
$nonce=[UInt64]::Parse([string]$cfg.diagnosticNonceValue,[Globalization.CultureInfo]::InvariantCulture)
$ticks=([DateTimeOffset]$expected.startUtc).UtcDateTime.Ticks
if(-not $manifest.selectedLoadoutInput -or -not $cfg.selectedLoadoutEnabled -or $data.selectedLoadout.version -ne 1031){throw 'Complete selected loadout candidate/configuration/input required'}
$wire=[Convert]::FromHexString([string]$data.selectedLoadout.wire44Hex)
$wireHash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($wire)).ToLowerInvariant()
if($wireHash -ne $data.selectedLoadout.wire44SHA256){throw 'Selected44 snapshot hash mismatch'}
$slots=@($data.selectedLoadout.slots|Sort-Object index)
if($slots.Count -ne 6){throw 'Exact six selected slots required'}
for($i=0;$i -lt 6;$i++){if($slots[$i].index -ne $i+1 -or $slots[$i].type -ne $(if($i -lt 4){1}else{2})){throw 'Selected native slot/type mismatch'}}
$loadout=[SelectedRoleRecord748]::LoadoutPayload($nonce,[uint32]$data.selectedLoadout.gender,$wire,[int]$data.selectedLoadout.itemCount,[int[]]@($slots|ForEach-Object {$_.index}),[string[]]@($slots|ForEach-Object {$_.equipId}))
$recordHash=[SelectedRoleRecord748]::PublishFull([int]$expected.pid,$ticks,[string]$expected.sha256,$nonce,[uint32]$data.level,[string[]]@($data.accountId,$data.nickname,$data.characterId,$data.classId),$loadout)
# ACK is publication/readback only. Native consumption and real Pawn acceptance
# are deliberately not inferred here; those come from the same-run observations.
@{roleRecordPublished=$true;loadoutRecordPublished=$true;loadoutRecordSHA256=[SelectedRoleRecord748]::LoadoutRecordSHA256;payloadSHA256=(Get-FileHash -LiteralPath $payloadPath -Algorithm SHA256).Hash.ToLowerInvariant();hostRunNonce=$expected.runNonce;worldSessionId=$data.worldSessionId;selectionToken=$data.selectionToken;recordSHA256=$recordHash;nativeConsumed='unknown';queryEventsBeforePublication=[SelectedRoleRecord748]::QueryEventsBeforePublication;priorQueryAccountMatchesPublished=[SelectedRoleRecord748]::PriorQueryAccountMatchesPublished}|ConvertTo-Json -Compress
