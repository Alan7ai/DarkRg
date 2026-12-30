$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$script=Join-Path $root 'runtime/Start-TwoModuleObservation3744.ps1'
$tokens=$null;$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($script,[ref]$tokens,[ref]$errors)
if($errors.Count){throw 'Private launcher parse failure'}
$job=$ast.Find({param($n) $n -is [System.Management.Automation.Language.CommandAst] -and $n.GetCommandName() -eq 'Start-Job'},$true)
$block=$job.CommandElements|Where-Object {$_ -is [System.Management.Automation.Language.ScriptBlockExpressionAst]}|Select-Object -First 1
if($block.ScriptBlock.ParamBlock.Parameters[-1].Name.VariablePath.UserPath -ne 'highRollerEntry' -or
   -not $job.Extent.Text.Contains('$env:DND_LOCAL_HIGHROLLER_ENTRY_3713=$highRollerEntry') -or
   -not $job.Extent.Text.EndsWith('$env:DND_LOCAL_HIGHROLLER_ENTRY_3713')){
 throw 'High Roller start flag does not reach the private job'
}
$tested=@()
foreach($variant in 3715,3724){
 $watcher=Join-Path $root ('framework/server/candidate-controller-3744/Watch-TwoModuleObservation3744-'+$variant+'.ps1')
 $tokens=$null;$errors=$null
 $ast=[System.Management.Automation.Language.Parser]::ParseFile($watcher,[ref]$tokens,[ref]$errors)
 if($errors.Count){throw 'Private watcher parse failure'}
 $gate=$ast.Find({param($n) $n -is [System.Management.Automation.Language.IfStatementAst] -and $n.Extent.Text -eq 'if($FollowSelection -and $RepeatRounds -and $env:DND_LOCAL_HIGHROLLER_ENTRY_3713 -ceq ''1''){$cfg.startOnClick=$true}'},$true)
 if(-not $gate){throw 'Click gate missing in watcher'}
 $previous=$env:DND_LOCAL_HIGHROLLER_ENTRY_3713
 try{
  $FollowSelection=$true;$RepeatRounds=$true;$env:DND_LOCAL_HIGHROLLER_ENTRY_3713='1';$cfg=@{}
  . ([scriptblock]::Create($gate.Extent.Text))
  if($cfg.startOnClick -ne $true){throw 'Click gate did not enable the followed repeated HR path'}
  $FollowSelection=$false;$cfg=@{}
  . ([scriptblock]::Create($gate.Extent.Text))
  if($cfg.startOnClick){throw 'Click gate incorrectly enabled legacy selection'}
  $tested+=$variant
 }finally{$env:DND_LOCAL_HIGHROLLER_ENTRY_3713=$previous}
}
[ordered]@{Passed=$true;Watchers=$tested;GameLaunched=$false;JobStarted=$false}|ConvertTo-Json
