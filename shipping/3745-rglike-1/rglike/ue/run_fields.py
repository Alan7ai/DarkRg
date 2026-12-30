"""Fields and functions for the branch-specific 15 stage director."""
_rgl_string=L.get_basic_type_by_name('string')
_rgl_event_list=L.get_array_type(_rgl_string)
_rgl_numeric={
    'int':('Phase','Stage','Base','Choice','PickBase','LastKills','LastTarget','ExitTries','BandTries',
           'RefreshBudget','LastBossRewardStage','RefreshUsed1','RefreshUsed2','RefreshUsed3',
           'LastSeen','LastPending','LastReturned','PhaseBeforeError','BootTries','PreviewCount',*(row[0] for row in rgl_builds)),
    'real':('BeganAt','NextExitTry','LostUntil'),
    'bool':('Active','Boss','ChoiceStage','Compact','ExitPrompt','CardsOpen','Final','ChoiceLocked','Faulted',
            'Recovering','AwaitRebind','Refreshed1','Refreshed2','Refreshed3','NavReported',
            'HealthBound','HealthChanging','HealthReviewBusy','BandChecked','ArrivalSeen'),
    'string':('Nonce','StageTitle','SelectedRoom','LastProgress','DeckDigest',
              'Fault','WinType','ExitCompletion','RoomId','LastClaim','HeldStatus',
              'Thumb','Thumb1','Thumb2','Thumb3','Band','PreviewBonus','Bonus1','Bonus2','Bonus3'),
}
for _kind,_members in _rgl_numeric.items():
    for _member in _members:
        assert L.add_member_variable(bp,'Rgl'+_member+'3745',L.get_basic_type_by_name(_kind)),_member
for _name,_type in {
    'RglDeckRows3745':_rgl_event_list,'RglHistory3745':_rgl_event_list,
    'RglDeckRecord3745':L.get_object_reference_type(record_class),
    'RglLogRecord3745':L.get_object_reference_type(record_class),
    'RglBandReceipt3745':L.get_object_reference_type(record_class),
    'RglView3745':L.get_object_reference_type(rgl_view_class)
}.items():
    assert L.add_member_variable(bp,_name,_type),_name
for _proc,_inputs in {
    'Boot':{},'ReadDeck':{},'Stop':{},'Dispatch':{},'Join':{},'BindView':{},
    'BeginStage':{},'Prompt':{},'Draw':{},'Choose':{},'Dismiss':{},'Route':{},
    'Summary':{},'ResolveThumb':{'Room':'string'},'PreviewTrait':{'TraitId':'string'},'PaintRooms':{},'Refresh':{},
    'StartRoom':{},'BindBand':{},'SyncBand':{},'Loading':{},'Battle':{},'Unlock':{},'Claim':{},'Payout':{},
    'Retire':{},'Draining':{},'Leave':{},'AwaitExit':{},'TryExit':{},
    'VisitRest':{},'FinishRest':{},'Victory':{},'AwaitLoot':{},
    'Fail':{'Reason':'string'},'Record':{'Step':'string'},
    'Report':{'Message':'string'},'SetPhase':{'Next':'int','Step':'string'}
}.items():
    _name='Rgl'+_proc+'3745'
    L.add_function_graph(bp,_name)
    _fn=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,_name)
    for _arg,_type in _inputs.items():
        _fn.add_graph_input_parameter(_arg,L.get_basic_type_by_name(_type))
