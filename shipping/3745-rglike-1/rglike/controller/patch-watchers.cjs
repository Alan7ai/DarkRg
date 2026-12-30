'use strict';
const {patchReleaseWatcher}=require('../server/complete-offline-round.cjs');

const marker = 'rglike/controller/Watch-RglikeSettlement3745.ps1';
const settlementV2 = [
    '   $request=$json|ConvertFrom-Json -DateKind String',
    '   if($entryDone -and $rglikeRound3745){',
    '    $dispatch3745=Complete-DndRglikeFinal3745 $node $session $preparedPath $prepared $roundDirectory $courierSaveDirectory3744 $request',
    '    $playerDeath3744=$dispatch3745.death',
    '    $receipt=$dispatch3745.receipt',
    '   }else{',
    "    Save-Once ($name+'-request.json') $request",
    '    if($entryDone){Save-Floor3744TransitEvidence $roundDirectory $request}',
    "    $op=if($entryDone){'extract'}else{'entry'};$receipt=Post $op $request;Save-Once ($name+'-receipt.json') $receipt",
    '   }'
].join('\n');

const statusBefore = String.raw`function Save-State($phase,$detail){[ordered]@{Utc=[datetime]::UtcNow.ToString('o');Phase=$phase;Detail=$detail;AutomaticInput=$false}|ConvertTo-Json -Depth 20|Set-Content -LiteralPath $statusPath -Encoding utf8}`;
const statusAtomic = String.raw`function Save-State($phase,$detail){
 $status=[ordered]@{Utc=[datetime]::UtcNow.ToString('o');Phase=$phase;Detail=$detail;AutomaticInput=$false}
 $json=($status|ConvertTo-Json -Depth 20)+[Environment]::NewLine
 $bytes=[Text.UTF8Encoding]::new($false).GetBytes($json)
 $temp=Join-Path ([IO.Path]::GetDirectoryName($statusPath)) ('.inventory-status-pending-'+[guid]::NewGuid().ToString('N'))
 $stream=[IO.File]::Open($temp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try {
  try{$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
  for($attempt=0;;$attempt++){
   try{[IO.File]::Move($temp,$statusPath,$true);break}
   catch {
    $failure=$_.Exception.GetBaseException()
    # Move can return access denied (5) while a reader denies FileShare.Delete.
    if($attempt -ge 20 -or $failure.HResult -notin (0x80070005,0x80070020,0x80070021)){throw}
    Start-Sleep -Milliseconds 50
   }
  }
 }finally{if([IO.File]::Exists($temp)){[IO.File]::Delete($temp)}}
}`;
const reportBefore = "}catch{Save-State 'stopped_no_further_writes' @{Error=($_|Out-String)};throw}";
const reportStopped = String.raw`}catch{
 try{Save-State 'stopped_no_further_writes' @{Error=($_|Out-String)}}
 catch{Write-Warning ('Could not publish stopped controller status: '+$_.Exception.GetBaseException().Message) -WarningAction Continue}
 throw
}`;

const edits = [
    [". (Join-Path $PSScriptRoot '../Watch-Death3744.ps1')",
        ". (Join-Path $PSScriptRoot '../Watch-Death3744.ps1')\n. (Join-Path $project '" + marker + "')"],
    ['  $playerDeath3744=$null',
        "  $rglikeRound3745=$prepared.roundMode -ceq 'rglike'\n  $playerDeath3744=$null"],
    ['  if($entryDone -and -not (Update-DndCourierJournal3744 -BeforeExtraction:$snapshot.complete)){',
        '  if($entryDone -and -not $rglikeRound3745 -and -not (Update-DndCourierJournal3744 -BeforeExtraction:$snapshot.complete)){'],
    ['  if($snapshot.complete){', [
        '  if($snapshot.complete){',
        "   if($entryDone -and $rglikeRound3745 -and $snapshot.escapeObservation.status -ceq 'edge_in_progress'){",
        '    Start-Sleep -Milliseconds 125',
        '    continue',
        '   }'
    ].join('\n')],
    ["   $request=$json|ConvertFrom-Json -DateKind String;Save-Once ($name+'-request.json') $request\n   if($entryDone){Save-Floor3744TransitEvidence $roundDirectory $request}\n\n   $op=if($entryDone){'extract'}else{'entry'};$receipt=Post $op $request;Save-Once ($name+'-receipt.json') $receipt", [
        '   $request=$json|ConvertFrom-Json -DateKind String',
        "   $op=if($entryDone){'extract'}else{'entry'}",
        '   if($entryDone -and $rglikeRound3745){',
        '    $settlement3745=Wait-DndRglikeSettlement3745 $node $preparedPath $roundDirectory $courierSaveDirectory3744',
        '    Set-DndRglikeSettlement3745 $request $settlement3745',
        "    Save-Once 'rglike-terminal.json' $settlement3745.terminal",
        '    $op=$settlement3745.operation',
        '   }',
        "   Save-Once ($name+'-request.json') $request",
        '   if($entryDone -and -not $rglikeRound3745){Save-Floor3744TransitEvidence $roundDirectory $request}',
        '   $receipt=Post $op $request',
        '   if($entryDone -and $rglikeRound3745){Assert-DndRglikeReceipt3745 $receipt $request}',
        "   Save-Once ($name+'-receipt.json') $receipt"
    ].join('\n')]
];

function replaceAnchor(source, before, after, applied) {
    const anchor = applied ? after : before;
    if (source.split(anchor).length !== 2) throw new Error('Unexpected watcher anchor: ' + anchor);
    return applied ? source : source.replace(before, () => after);
}

function patchWatcher(source) {
    const crlf = source.includes('\r\n');
    let output = source.replaceAll('\r\n', '\n');
    const applied = output.includes(marker);
    for (const [before, after] of edits.slice(0, -1)) output = replaceAnchor(output, before, after, applied);
    const [baseline, settlementV1] = edits.at(-1);
    const upgraded = applied && output.includes('    $dispatch3745=Complete-DndRglikeFinal3745 ');
    output = replaceAnchor(output, applied ? settlementV1 : baseline, settlementV2, upgraded);
    for (const [before, after] of [[statusBefore, statusAtomic], [reportBefore, reportStopped]]) {
        output = replaceAnchor(output, before, after, output.includes(after));
    }
    const observe = 'Watch-CryptMonsterRegistry3744 $roundDirectory $owned.ProcessId $ticks $cryptRegistryWatch';
    if (output.includes(observe)) {
        const bound = observe+' $prepared';
        output = replaceAnchor(output,observe,bound,output.includes(bound));
    }
    return patchReleaseWatcher(crlf ? output.replaceAll('\n', '\r\n') : output);
}

module.exports = {patchWatcher};
