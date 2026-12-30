'use strict';

const fs = require('node:fs');
const path = require('node:path');

const runtime = path.resolve(__dirname, '../../runtime');
const defaultOutput = path.join(__dirname, 'candidate-controller-3744');
const variants = ['3724', '3715'];

function replaceChecked(source, before, after, expected = 1) {
  const count = source.split(before).length - 1;
  if (count !== expected) throw new Error('Unexpected 3743 controller anchor: ' + before);
  return source.replaceAll(before, () => after);
}

function readBaseline(name) {
  return fs.readFileSync(path.join(runtime, name), 'utf8').replaceAll('\r\n', '\n');
}

function generateWatcher(variant, runtimeFromOutput, watcherFromOutput) {
  let source = readBaseline('Watch-TwoModuleObservation3743-' + variant + '.ps1');
  const lines = source.split('\n');
  if (!lines[0].startsWith('param(') || !lines[0].endsWith(')')) throw new Error('Unsupported 3743 controller signature');
  lines[0] = lines[0].slice(0, -1) + ',[Parameter(Mandatory)][ValidateRange(1,65535)][int]$CourierBackendPort)';
  source = lines.join('\n')
    .replace('if($featureManifest.layoutReplay){$cfg.layoutReplay=$featureManifest.layoutReplay}', '# Use the current match key for both floor plans.')
    .replaceAll('Get-LootClientManifest3740.ps1','Get-LootClientManifest3744.ps1')
    .replaceAll('TwoModuleSelectedRole3740.cs','TwoModuleSelectedRole3744.cs')
    .replaceAll('Build-TutorialInventoryEnvelope3743.cjs','Build-TutorialInventoryEnvelope3744.cjs')
    .replaceAll('CryptMonsterRegistry3743','CryptMonsterRegistry3744')
    .replaceAll('CryptMonsterRegistryWatch3743','CryptMonsterRegistryWatch3744');
  source = source.replaceAll('$PSScriptRoot', '$dndRuntime3744');
  source = replaceChecked(source, "$ErrorActionPreference='Stop'",
    "$ErrorActionPreference='Stop'\n$dndRuntime3744 = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '" + runtimeFromOutput + "'))");
  source = replaceChecked(source, ". (Join-Path $dndRuntime3744 'Watch-CourierJournal3743.ps1')",
    ". (Join-Path $PSScriptRoot '" + watcherFromOutput + "')\nif (-not $ResumeCapturedEntry) { Initialize-DndCourierJournal3744 }");
  source = replaceChecked(source, ". (Join-Path $dndRuntime3744 'Save-Floor3743TransitEvidence.ps1')",
    ". (Join-Path $PSScriptRoot 'Save-Floor3744TransitEvidence.ps1')");
  source = replaceChecked(source, 'Save-Floor3743TransitEvidence $roundDirectory $request',
    'Save-Floor3744TransitEvidence $roundDirectory $request');
  source = replaceChecked(source, 'tools/Read-TutorialBackendPublication3743.cjs',
    'framework/launch/Read-TutorialBackendPublication3744.cjs');
  source = replaceChecked(source, " if($source.status -ne 100 -or $source.generation -ne $consumed.SourceGeneration){throw 'Resume consumed-source mismatch'}",
    " if($source.status -ne 100 -or $source.generation -ne $consumed.SourceGeneration){throw 'Resume consumed-source mismatch'}\n" +
    ' if($cfg.layoutInputEnabled){Assert-DndConsumedLayout3744 $node $session $source.generation}');
  source = replaceChecked(source, "    if($source.status -ne 100 -or $source.generation -ne $generation){throw 'Native current-source consumption mismatch'}",
    "    if($source.status -ne 100 -or $source.generation -ne $generation){throw 'Native current-source consumption mismatch'}\n" +
    '    if($cfg.layoutInputEnabled){Assert-DndConsumedLayout3744 $node $session $generation}');
  source = replaceChecked(source, "function Post($op,$body){$response=Invoke-WebRequest -Method Post -Uri ('http://127.0.0.1:18080/__local/tutorial-inventory/'+$op) -Headers $headers -ContentType 'application/json' -Body ($body|ConvertTo-Json -Depth 45 -Compress);$response.Content|ConvertFrom-Json -DateKind String}",
    'function Post($op,$body){Invoke-DndInventoryController3744 $CourierBackendPort $headers $op $body}', 2);
  source = replaceChecked(source, '  if($entryDone){Update-DndCourierJournal3740 -BeforeExtraction:$snapshot.complete}',
    '  if($entryDone -and -not (Update-DndCourierJournal3744 -BeforeExtraction:$snapshot.complete)){\n' +
    '   Start-Sleep -Milliseconds 500\n   continue\n  }');
  source = replaceChecked(source, 'if (-not $ResumeCapturedEntry) { Initialize-DndCourierJournal3744 }',
    ". (Join-Path $PSScriptRoot '" + watcherFromOutput.replace('Watch-CourierJournal3744.ps1','Watch-Death3744.ps1') + "')\n" +
    'if (-not $ResumeCapturedEntry) { Initialize-DndCourierJournal3744 }');
  // Death and native extraction share only the verified next-round transition.
  // Skip all live inventory reads once the dead pawn starts leaving the world.
  const snapshot = '  $snapshot=[TutorialSnapshotReader3035]::ReadSnapshot(';
  source = replaceChecked(source, snapshot,
    '  $playerDeath3744=$null\n' +
    '  if($entryDone -and $sourceAdopted){$playerDeath3744=Read-DndPlayerDeath3744 $node $session $prepared $courierSaveDirectory3744}\n' +
    '  if($playerDeath3744){\n   $receipt=Complete-DndPlayerDeath3744 $playerDeath3744\n  }else{\n' + snapshot);
  const post = "Save-Once ($name+'-receipt.json') $receipt";
  source = replaceChecked(source, post, post +
    '\n  }\n  }\n  if($playerDeath3744 -or $snapshot.complete){');
  if (variant === '3724') {
    // A client can exit between the loop guard and either read. Only collapse
    // a missing PID into the existing uncommitted exit, never a failed write.
    const helper = [
      'function Test-DndExitedRead3744([Exception]$failure,[int]$clientId) {',
      ' if ($failure.GetBaseException() -isnot [ArgumentException]) { return $false }',
      ' try { $active = [Diagnostics.Process]::GetProcessById($clientId) }',
      ' catch [ArgumentException] { return $true }',
      ' $active.Dispose()',
      ' return $false',
      '}'
    ].join('\n');
    source = replaceChecked(source, 'function Save-State(', helper + '\nfunction Save-State(');
    const onExit = 'if(Test-DndExitedRead3744 $_.Exception $owned.ProcessId){break};';
    const input = 'try{$inputTrace=[SelectedRoleRecord748]::ReadTutorialTrace3032($owned.ProcessId,$ticks)}catch{';
    source = replaceChecked(source, input, input + onExit);
    const read = snapshot + '$owned.ProcessId,$ticks,$nativeNonce,$entryDone)';
    source = replaceChecked(source, read, '  try{' + read.trim() + '}catch{' + onExit + 'throw}');
  }
  return replaceChecked(source, "    Save-State 'final_committed_client_UI_unverified' $receipt",
    "    if($playerDeath3744){Save-State 'death_preserved_entry_inventory' $receipt}\n" +
    "    else{Save-State 'final_committed_client_UI_unverified' $receipt}");
}

function installController(output = defaultOutput) {
  output = path.resolve(output);
  const relative = path.relative(__dirname, output);
  if (!relative || relative.startsWith('..') || path.isAbsolute(relative))
    throw new Error('Controller output must remain in framework/server');
  for (let current = output; path.relative(__dirname, current); current = path.dirname(current)) {
    if (fs.existsSync(current) && fs.lstatSync(current).isSymbolicLink())
      throw new Error('Controller output path traverses a link');
  }
  const psRelative = file => path.relative(output, file).split(path.sep).join('/').replaceAll("'", "''");
  const sources = variants.map(variant => [
    'Watch-TwoModuleObservation3744-' + variant + '.ps1',
    generateWatcher(variant, psRelative(runtime), psRelative(path.join(__dirname, 'Watch-CourierJournal3744.ps1'))),
  ]);
  const transit = readBaseline('Save-Floor3743TransitEvidence.ps1')
    .replaceAll('Save-Floor3743TransitEvidence', 'Save-Floor3744TransitEvidence')
    .replaceAll('lower-floor-3743', 'lower-floor-3744')
    .replaceAll('$PSScriptRoot', '$dndRuntime3744')
    .replaceAll('crypt-transit-3743', 'crypt-transit-3744')
    .replaceAll('3743 transit archive failed', '3744 transit archive failed');
  sources.push(['Save-Floor3744TransitEvidence.ps1', transit]);
  fs.mkdirSync(output, {recursive: true});
  for (const [name, body] of sources) {
    const file = path.join(output, name);
    if (fs.existsSync(file) && fs.lstatSync(file).isSymbolicLink())
      throw new Error('Cannot replace a linked controller file');
    if (fs.existsSync(file) && fs.readFileSync(file, 'utf8') === body) continue;
    if (output === defaultOutput && fs.existsSync(file)) {
      const tmp = file + '.new';
      fs.writeFileSync(tmp,body,{flag:'wx'});
      fs.renameSync(tmp,file);
    } else fs.writeFileSync(file, body, {flag: 'wx'});
  }
  return sources.map(([name]) => path.join(output, name));
}

if (require.main === module) {
  if (process.argv.length > 3) throw new Error('Usage: node install-courier-controller.cjs [framework-output-directory]');
  console.log(installController(process.argv[2]).join('\n'));
}

module.exports = {installController};
