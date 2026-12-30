$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))

function Test-Publication([scriptblock]$Snippet,[string]$Case) {
    $startOnClick=$Case -ne 'legacy'
    $ResumeBeforePrepare=$Case -eq 'resume-before'
    $ResumeBackendPublished=$Case -eq 'resume-published'
    $prepared=@{accountId='A';characterId='C'}
    $cfg=@{binding=@{runId='R';clientPid=42}}
    $owned=@{ProcessId=42}
    $hash='ab'*32
    $trace=[Collections.Generic.List[string]]::new()
    function Save-Once($name,$data) {
        $trace.Add($name)
        if($Case -eq 'save-failure'){throw 'save failed'}
        if($Case -eq 'legacy'){
            if($data.ContainsKey('TimingMs')){throw 'Unexpected timings'}
        }else{
            if(($data.TimingMs.Keys -join ',') -cne 'Selection,Arm,Payload,Publish'){throw 'Missing timings'}
            foreach($ms in $data.TimingMs.Values){
                if($ms -isnot [long] -or $ms -lt 0){throw 'Invalid duration'}
            }
        }
    }
    function Post($op,$body) {
        $trace.Add($op)
        if($body.Count -ne 5 -or $body.accountId -cne 'A' -or $body.characterId -cne 'C' -or
           $body.runId -cne 'R' -or $body.clientPid -ne 42 -or $body.roleRecordSHA256 -cne $hash){
            throw 'Unexpected acknowledgement request'
        }
        switch($Case){
            {$_ -in 'success','resume-before'} {return @{ready=$true}}
            'denied' {return @{ready=$false}}
            'missing' {return @{}}
            'string' {return @{ready='true'}}
            'timeout' {throw 'timeout'}
            default {throw 'Unexpected route-ready'}
        }
    }
    $failure=''
    try { . $Snippet } catch { $failure=$_.Exception.Message }
    $expectedFailure=switch($Case){
        'save-failure' {'save failed'}
        'timeout' {'timeout'}
        {$_ -in 'denied','missing','string'} {'Lobby route publication was not acknowledged'}
        default {''}
    }
    $expectedTrace=switch($Case){
        'resume-published' {''}
        {$_ -in 'legacy','save-failure'} {'publication.json'}
        default {'publication.json,route-ready'}
    }
    if($failure -cne $expectedFailure -or ($trace -join ',') -cne $expectedTrace){
        throw "Case $Case failed ($trace) $failure"
    }
}

foreach($variant in 3715,3724){
    $name="candidate-controller-3744/Watch-TwoModuleObservation3744-$variant.ps1"
    $source=Join-Path $root "framework/server/$name"
    if((Get-FileHash $source).Hash -ne (Get-FileHash (Join-Path $root "runtime/$name")).Hash){throw "Stale mirror $variant"}
    $errors=$null
    $tree=[Management.Automation.Language.Parser]::ParseFile($source,[ref]$null,[ref]$errors)
    if($errors.Count){throw $errors[0]}
    $gate=$tree.Find({param($n) $n -is [Management.Automation.Language.AssignmentStatementAst] -and
        $n.Left.Extent.Text -eq '$initialClickPublication'},$true)
    $steps=$tree.FindAll({param($n) $n -is [Management.Automation.Language.IfStatementAst] -and
        $n.Clauses[0].Item1.Extent.Text -eq '$initialClickPublication'},$true)
    $save=$tree.Find({param($n) $n -is [Management.Automation.Language.CommandAst] -and
        $n.Extent.Text.StartsWith("Save-Once 'publication.json'")},$true)
    $acks=$tree.FindAll({param($n) $n -is [Management.Automation.Language.CommandAst] -and
        $n.Extent.Text.StartsWith("Post 'route-ready'")},$true)
    $ready=$tree.Extent.Text.IndexOf("Save-State 'lobby_ready'")
    if(!$gate -or $steps.Count -ne 6 -or !$save -or $acks.Count -ne 1 -or
       $save.Extent.EndOffset -ge $acks[0].Extent.StartOffset -or $acks[0].Extent.EndOffset -ge $ready){
        throw "Unexpected publication order in $variant"
    }
    # Extract only the gate, stopwatch statements and the publication record branch.
    $branch=$save.Parent.Parent
    if($branch.Parent.ElseClause -ne $branch -or $branch.Parent.Clauses[0].Item1.Extent.Text -ne '$ResumeBackendPublished'){
        throw "Unexpected resume gate in $variant"
    }
    $parts=@($gate.Extent.Text)+@($steps[0..3] | ForEach-Object {$_.Extent.Text})+@('if(-not $ResumeBackendPublished)'+$branch.Extent.Text)
    $snippet=[scriptblock]::Create(($parts -join [Environment]::NewLine))
    foreach($caseName in 'success','denied','missing','string','timeout','save-failure','legacy','resume-before','resume-published'){
        Test-Publication $snippet $caseName
    }
    "PASS $variant lobby publication (9 isolated cases)"
}
