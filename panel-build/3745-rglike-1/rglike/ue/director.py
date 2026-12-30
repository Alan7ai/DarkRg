"""The actual runtime graph. All transitions execute on the game thread.

Combat and inventory observations are external inputs, never inferred from
a button. The manager alone consumes a menu result and advances the stage.
"""
def build_rgl_director():
    global g
    math='KismetMathLibrary'
    string='KismetStringLibrary'
    array='KismetArrayLibrary'
    sysapi='KismetSystemLibrary'
    play='GameplayStatics'
    ui_api=rgl_view_class.get_path_name()
    manager=L.generated_class(bp).get_path_name()
    SETUP,SELECT,STREAM,FIGHT,REWARD,CLAIM,RETIRE,EXTRACT,FAULT=map(str,range(1,10))
    REST,VICTORY='10','11'
    ZERO='0'
    header=rgl_format['header']
    stage=rgl_format['stage']
    room=rgl_format['room']
    reward=rgl_format['reward']
    row_size=len(stage)+3*(len(room)+rgl_format['rewardBanks']*len(reward))
    total_size=len(header)+rgl_format['stages']*row_size
    assert rgl_format['slots']==3 and rgl_format['stages']==15 and len(header)==6
    assert rgl_format['version']==3 and row_size==148 and total_size==2226

    def key(name):
        return 'Rgl'+name+'3745'

    def graph(proc):
        global g
        g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,key(proc))
        assert g,proc
        return entry()

    def inp(name):
        return entry()[0],name

    def field(name):
        return get(key(name))

    def put(flow,name,data):
        return store(flow,key(name),data)

    def invoke(flow,proc,**args):
        return after(flow,call(manager,proc,**args))

    def run(flow,proc,**args):
        return invoke(flow,key(proc),**args)

    def stage_phase(flow,state,tag):
        return run(flow,'SetPhase',Next=state,Step=tag)

    def fault(flow,reason):
        return run(flow,'Fail',Reason=reason)

    def eq(left,right):
        return value(string,'EqualEqual_StrStr',A=left,B=right)

    def calc(op,**args):
        return value(math,op,**args)

    def same(left,right):
        return calc('EqualEqual_IntInt',A=left,B=right)

    def state_is(state):
        return same(field('Phase'),state)

    def plus(left,right):
        if isinstance(left,str) and isinstance(right,tuple):
            left,right=right,left
        return calc('Add_IntInt',A=left,B=str(right) if isinstance(right,int) else right)

    def minus(left,right):
        return calc('Subtract_IntInt',A=left,B=str(right) if isinstance(right,int) else right)

    def times(left,right):
        return calc('Multiply_IntInt',A=left,B=str(right))

    def scalar(data):
        return value(string,'Conv_StringToDouble',InString=data)

    def integer(data):
        return value(string,'Conv_IntToString',InInt=data)

    def text(data):
        return value('KismetTextLibrary','Conv_StringToText',InString=data)

    def concat(*parts):
        result=parts[0]
        for p in parts[1:]:
            result=value(string,'Concat_StrStr',A=result,B=p)
        return result

    def choose(test,yes,no):
        return calc('SelectString',A=yes,B=no,bPickA=test)

    def gt(left,right):
        return calc('Greater_IntInt',A=left,B=right)

    def read(i):
        return call(array,'Array_Get',TargetArray=field('DeckRows'),Index=str(i) if isinstance(i,int) else i),'Item'

    def column(name):
        return read(plus(field('Base'),stage.index(name)))

    def picked_cell(schema,name):
        return read(plus(field('PickBase'),schema.index(name)))

    def room_cell(name):
        return picked_cell(room,name)

    def reward_cell(name):
        return picked_cell(reward,name)

    def card(schema,index,name):
        base=len(stage)+schema.index(name)+(3*len(room) if schema==reward else 0)
        offset=index*len(schema) if isinstance(index,int) else times(index,len(schema))
        # Blueprint addition resolves its wildcard pin from a typed input.
        # A statically positioned room card needs no second add node.
        return read(plus(field('Base'),base+offset if isinstance(offset,int) else plus(str(base),offset)))

    def refresh_count(index):
        return field('RefreshUsed'+str(index+1))

    def refresh_left(index):
        return minus(field('RefreshBudget'),refresh_count(index))

    def item(index,name):
        return card(reward,plus(times(refresh_count(index),3),index),name)

    def display(flow,method,**args):
        return after(flow,call(ui_api,method,self=field('View'),**args))

    def hold_curtain(flow,visible):
        view,missing=branch(flow,valid(field('View')))
        return join(display(view,'SetHoldCurtain',Visible=visible),missing)

    def progress(flow,msg):
        return run(flow,'Report',Message=msg)

    def can_choose(flow):
        # Only the final boss room starts automatically.
        regular=calc('BooleanAND',A=state_is(SELECT),B=calc('EqualEqual_BoolBool',A=field('Final'),B='false'))
        return branch(flow,calc('BooleanOR',A=regular,B=state_is(REWARD)))[0]

    def require_room(flow):
        for test in [get('RglRoomReady'),same(get('RglRoomState'),'6'),
                     eq(get('RglRoomToken'),field('Nonce')),eq(get('RglCombatToken'),field('Nonce'))]:
            flow,_=branch(flow,test)
        return flow

    def ensure(flow,condition,why):
        yes,no=branch(flow,condition)
        fault(no,why)
        return yes

    def local(flow,lost=None):
        for condition in [get('PlanReady'),field('Active'),valid(get('HealthTask3744')),
                          calc('EqualEqual_BoolBool',A=field('HealthChanging'),B='false'),
                          valid(get('RoundController3744')),valid(get('RoundPawn3744')),
                          equal(get('RoundController3744'),value(play,'GetPlayerController',PlayerIndex='0')),
                          equal(get('RoundPawn3744'),value('Controller','K2_GetPawn',self=get('RoundController3744')))]:
            flow,missing=branch(flow,condition)
            if lost is not None:
                lost.append(missing)
        _,flow=branch(flow,get('EndingRound3744'))
        return flow

    def reached(flow,delay):
        deadline=calc('Add_DoubleDouble',A=field('BeganAt'),B=str(delay))
        return branch(flow,calc('GreaterEqual_DoubleDouble',A=now(),B=deadline))

    def valid_stage(flow):
        return ensure(flow,plan_between(field('Stage'),'1','15'),'invalid-stage')

    # Signed-off header and 15 immutable rows. The ordinary map remains
    # responsible for the native round identity, death and lobby callbacks.
    flow=graph('ReadDeck')
    flow,_=branch(flow,get('PlanReady'))
    _,flow=branch(flow,field('Active'))
    flow=reset_ref(flow,key('DeckRecord'))
    opened=call(play,'LoadGameFromSlot',SlotName=rgl_format['name'],UserIndex='0')
    flow,_=branch(after(flow,opened),valid((opened,'ReturnValue')))
    flow=after(flow,call(sysapi,'SetObjectPropertyByName',Object=current_manager(),
                         PropertyName=key('DeckRecord'),Value=(opened,'ReturnValue')))
    flow,_=branch(flow,valid(field('DeckRecord')))
    data=g.add_get_member_variable_node('Events',record_class.get_path_name())
    wire(data,'self',field('DeckRecord'))
    flow=put(flow,'DeckRows',(data,'Events'))
    flow,_=branch(flow,size_is(field('DeckRows'),total_size))
    for index,expected in [(0,rgl_format['magic']),(1,get('PlanMatch')),(2,get('PlanGeneration')),
                           (3,get('PlanDigest')),(5,'15')]:
        flow,_=branch(flow,eq(read(index),expected))
    flow,_=branch(flow,same(value(string,'Len',S=read(4)),'64'))
    flow=put(flow,'DeckDigest',read(4))
    flow=put(flow,'Stage','1')
    flow=put(flow,'RefreshBudget','1')
    flow=put(flow,'LastBossRewardStage','0')
    flow=put(flow,'Base',str(len(header)))
    flow=put(flow,'StageTitle',column('title'))
    flow=put(flow,'Nonce',column('nonce'))
    put(flow,'Active','true')

    flow=graph('Boot')
    _,flow=branch(flow,field('Active'))
    _,flow=branch(flow,field('Faulted'))
    _,flow=branch(flow,get('EndingRound3744'))
    _,flow=branch(flow,get('AbandonStairAccepted3745'))
    flow,_=branch(flow,value('Actor','HasAuthority'))
    flow=put(flow,'BootTries',plus(field('BootTries'),1))
    flow=run(flow,'ReadDeck')
    flow,missing=branch(flow,field('Active'))
    # Health subscription already retries the round gate. Retry the matching
    # deck as well, without accepting any alternate generation as a fallback.
    expired,waiting=branch(missing,gt(field('BootTries'),'16'))
    first,_=branch(waiting,same(field('BootTries'),'1'))
    after(first,call(sysapi,'K2_SetTimer',FunctionName=key('Boot'),Time='0.5',
                     bLooping='true',bMaxOncePerFrame='true'))
    expired=after(expired,call(sysapi,'K2_ClearTimer',FunctionName=key('Boot')))
    expired=put(expired,'StageTitle','地牢准备')
    fault(expired,'round-or-deck-unbound')
    flow=after(flow,call(sysapi,'K2_ClearTimer',FunctionName=key('Boot')))
    flow=stage_phase(flow,SETUP,'boot')
    resumed,regular=branch(flow,gt(field('BootTries'),'1'))
    flow=join(run(resumed,'Record',Step='bound-after-retry'),regular)
    after(flow,call(sysapi,'K2_SetTimer',FunctionName=key('Dispatch'),Time='0.10',
                    bLooping='true',bMaxOncePerFrame='true'))

    # Transition journal is local and bounded. No character information is
    # written to this slot. Use a match-specific name to diagnose second games.
    flow=graph('Record')
    flow,_=branch(flow,get('PlanReady'))
    full,flow=branch(flow,gt(length(field('History')),'506'))
    full=after(full,call(array,'Array_Remove',TargetArray=field('History'),IndexToRemove='0'))
    flow=join(full,flow)
    row=concat(integer(field('Stage')),'|',integer(field('Phase')),'|',inp('Step'),'|',field('RoomId'),'|',
               integer(get('RglCombatDead')),'/',integer(get('RglCombatObserved')),'|',field('Nonce'),'|',
               integer(calc('FTrunc',A=now())))
    flow=append(flow,key('History'),row)
    present,create=branch(flow,valid(field('LogRecord')))
    log=call(play,'CreateSaveGameObject',SaveGameClass=record_class.get_path_name())
    create=after(after(create,log),call(sysapi,'SetObjectPropertyByName',Object=current_manager(),
                                       PropertyName=key('LogRecord'),Value=(log,'ReturnValue')))
    create,_=branch(create,valid(field('LogRecord')))
    values=g.add_get_member_variable_node('Events',record_class.get_path_name())
    wire(values,'self',field('LogRecord'))
    flow=after(join(present,create),call(array,'Array_Clear',TargetArray=(values,'Events')))
    flow=after(flow,call(array,'Array_Append',TargetArray=(values,'Events'),SourceArray=field('History')))
    after(flow,call(play,'SaveGameToSlot',SaveGameObject=field('LogRecord'),
                    SlotName=concat('DNDRglHistory3745_',get('PlanMatch')),UserIndex='0'))

    flow=graph('SetPhase')
    flow=put(flow,'Phase',inp('Next'))
    flow=put(flow,'BeganAt',now())
    run(flow,'Record',Step=inp('Step'))

    flow=graph('BindView')
    _,flow=branch(flow,valid(field('View')))
    pc=value(play,'GetPlayerController',PlayerIndex='0')
    flow,_=branch(flow,valid(pc))
    widget=call('/Script/UMG.WidgetBlueprintLibrary','Create',WidgetType=ui_api,OwningPlayer=pc)
    flow=after(after(flow,widget),call(sysapi,'SetObjectPropertyByName',Object=current_manager(),
                                      PropertyName=key('View'),Value=(widget,'ReturnValue')))
    flow,_=branch(flow,valid(field('View')))
    flow=after(flow,call('/Script/UMG.Widget','SetVisibility',self=field('View'),InVisibility='SelfHitTestInvisible'))
    flow=hold_curtain(flow,'true')
    after(flow,call('/Script/UMG.UserWidget','AddToViewport',self=field('View'),ZOrder='45'))

    flow=graph('Report')
    flow,_=branch(flow,valid(field('View')))
    _,flow=branch(flow,eq(inp('Message'),field('LastProgress')))
    flow=put(flow,'LastProgress',inp('Message'))
    display(flow,'ShowProgress',StageText=text(field('StageTitle')),ObjectiveText=text(inp('Message')))

    flow=graph('Dispatch')
    flow,_=branch(flow,field('Active'))
    _,flow=branch(flow,get('EndingRound3744'))
    _,flow=branch(flow,get('AbandonStairAccepted3745'))
    _,flow=branch(flow,field('Faulted'))
    _,flow=branch(flow,field('HealthReviewBusy'))
    flow=run(flow,'ReviewHealth')
    flow=invoke(flow,'RglSyncFatal3745')
    flow,_=branch(flow,field('Active'))
    _,flow=branch(flow,get('EndingRound3744'))
    setting,flow=branch(flow,state_is(SETUP))
    run(setting,'Join')
    # The transfer graph must be allowed to catch a lost or replaced pawn.
    loading,flow=branch(flow,state_is(STREAM))
    run(loading,'Loading')
    removing,flow=branch(flow,state_is(RETIRE))
    run(removing,'Draining')
    resting,flow=branch(flow,state_is(REST))
    run(resting,'VisitRest')
    exiting,flow=branch(flow,state_is(EXTRACT))
    run(exiting,'AwaitExit')
    lost=[]
    flow=local(flow,lost)
    # Check the active room after landing as well. During selection the
    # player is intentionally on the staging floor with no dungeon loaded.
    choosing,in_room=branch(flow,state_is(SELECT))
    in_room=invoke(in_room,'RglInspectReadyRoom')
    for condition in [get('RglRoomStillLive'),same(get('RglRoomState'),'6'),
                      eq(get('RglRoomToken'),field('Nonce')),eq(get('RglCombatToken'),field('Nonce'))]:
        in_room,missing=branch(in_room,condition)
        lost.append(missing)
    frozen,interrupted=branch(join(*lost),field('AwaitRebind'))
    interrupted=put(interrupted,'AwaitRebind','true')
    interrupted=put(interrupted,'LostUntil',calc('Add_DoubleDouble',A=now(),B='6.0'))
    interrupted=put(interrupted,'HeldStatus',field('LastProgress'))
    interrupted=run(interrupted,'Record',Step='binding-lost')
    progress(run(interrupted,'Dismiss'),'正在恢复关卡')
    expired,_=branch(frozen,calc('GreaterEqual_DoubleDouble',A=now(),B=field('LostUntil')))
    fault(expired,'player-or-room-lost')
    resumed,flow=branch(join(choosing,in_room),field('AwaitRebind'))
    resumed=put(resumed,'AwaitRebind','false')
    resumed=run(resumed,'Record',Step='binding-restored')
    resumed=progress(resumed,field('HeldStatus'))
    victory,resumed=branch(resumed,state_is(VICTORY))
    run(victory,'Victory')
    run(resumed,'Prompt')
    ready,flow=branch(flow,state_is(SELECT))
    direct,menu=branch(ready,field('Final'))
    run(direct,'Route')
    run(menu,'Choose')
    for phase_number,proc in [(FIGHT,'Battle'),(REWARD,'Choose'),(CLAIM,'Payout'),(VICTORY,'AwaitLoot')]:
        active,flow=branch(flow,state_is(phase_number))
        run(active,proc)

    flow=graph('Join')
    expired,flow=reached(flow,90)
    fault(expired,'join-timeout')
    flow=local(flow)
    flow=run(flow,'BindView')
    flow,_=branch(flow,valid(field('View')))
    flow=progress(flow,'正在准备地牢')
    flow=invoke(flow,'RglCaptureInitialRoom',Pawn=get('RoundPawn3744'))
    flow,waiting=branch(flow,get('RglRoomAdoptedInitial'))
    _,bad=branch(waiting,eq(get('RglRoomCaptureFailure'),''))
    fault(bad,get('RglRoomCaptureFailure'))
    flow=invoke(flow,'RglPrepareHold3745',Pawn=get('RoundPawn3744'))
    # The lodge is dark outside a trading stop. Cover the transfer before
    # the first teleport and throughout selection and streaming.
    flow=hold_curtain(flow,'true')
    flow=invoke(flow,'RglEnterHold3745',Pawn=get('RoundPawn3744'),Controller=get('RoundController3744'))
    ready,move=branch(flow,get('RglOnHold3745'))
    overdue,_=reached(move,60)
    fault(overdue,'waiting-floor-not-confirmed')
    run(ready,'BeginStage')

    # Menu identity and the options are fixed before input is armed. Never
    # consume an input while leaving a map or while another claim is pending.
    flow=graph('BeginStage')
    flow=valid_stage(flow)
    flow=hold_curtain(flow,'true')
    flow=put(flow,'Base',plus(str(len(header)),times(minus(field('Stage'),1),row_size)))
    flow=ensure(flow,eq(column('index'),integer(field('Stage'))),'wrong-stage')
    flow=put(flow,'Nonce',column('nonce'))
    flow=ensure(flow,same(value(string,'Len',S=field('Nonce')),'32'),'no-stage-key')
    flow=put(flow,'Final',same(field('Stage'),'15'))
    flow=put(flow,'ChoiceStage',calc('BooleanOR',A=same(field('Stage'),'5'),B=same(field('Stage'),'10')))
    expected_kind=choose(field('Final'),'boss',choose(field('ChoiceStage'),'choice','normal'))
    flow=ensure(flow,eq(column('kind'),expected_kind),'incorrect-stage-kind')
    flow=put(flow,'Boss',field('Final'))
    flow=put(flow,'StageTitle',column('title'))
    for k in ('RoomId','SelectedRoom','LastProgress','LastClaim'):
        flow=put(flow,k,'')
    flow=put(flow,'Recovering','false')
    flow=put(flow,'Compact','false')
    for n in (1,2,3):
        flow=put(flow,'RefreshUsed'+str(n),'0')
        flow=put(flow,'Refreshed'+str(n),'false')
    flow=put(flow,'Choice','0')
    flow=put(flow,'PickBase','0')
    flow=put(flow,'LastKills','-1')
    flow=put(flow,'LastTarget','-1')
    flow=put(flow,'LastPending','-1')
    flow=put(flow,'LastReturned','0')
    flow=put(flow,'NavReported','false')
    flow=invoke(flow,'ResetRglNav3745')
    flow=put(flow,'LastSeen','-1')
    flow=put(flow,'ChoiceLocked','false')
    boss,flow=branch(flow,field('Final'))
    boss=put(boss,'Choice','1')
    boss=put(boss,'PickBase',plus(field('Base'),len(stage)))
    boss=put(boss,'ChoiceLocked','true')
    boss=put(boss,'RoomId',room_cell('id'))
    boss=put(boss,'SelectedRoom',room_cell('label'))
    boss=stage_phase(boss,SELECT,'boss-room')
    progress(boss,concat('即将进入 ',field('SelectedRoom')))
    flow=stage_phase(flow,SELECT,'select')
    flow=progress(flow,'选择区块 · 强化持续到本局结束')
    run(flow,'Prompt')

    flow=graph('Prompt')
    flow,_=branch(flow,valid(field('View')))
    flow=can_choose(flow)
    _,flow=branch(flow,field('CardsOpen'))
    flow=put(flow,'ExitPrompt','false')
    flow=run(flow,'Draw')
    collapsed,open_view=branch(flow,field('Compact'))
    flow=join(display(collapsed,'SetChoicesCompact',Compact='true'),open_view)
    reduced,full=branch(flow,field('Recovering'))
    flow=join(store(reduced,'RglInputOptionCount','1'),store(full,'RglInputOptionCount','3'))
    flow=store(flow,'RglInputStartCompact',field('Compact'))
    flow=invoke(flow,'RglInputOpen',AllowExit=state_is(REWARD))
    flow=put(flow,'CardsOpen','true')
    full,_=branch(flow,state_is(REWARD))
    _,full=branch(full,field('Compact'))
    invoke(full,'RglInputCardsShown')

    # Count only awarded native effects. Reopening a menu grants nothing.
    flow=graph('Summary')
    flow,_=branch(flow,valid(field('View')))
    flow,_=branch(flow,gt(length(get('RglTraitIds3745')),'0'))
    for variable,label,ids in rgl_builds:
        flow=put(flow,variable,'0')
    tally=foreach(flow,get('RglTraitIds3745'))
    check=(tally,'LoopBody')
    for variable,label,ids in rgl_builds:
        matches=[]
        for identifier in ids:
            found,check=branch(check,eq((tally,'Array Element'),identifier))
            matches.append(found)
        put(join(*matches),variable,plus(field(variable),1))

    # Preview only a previously chosen stat. The first line already gives
    # the exact first-pick value. Never include equipment, buffs or offered
    # but unclaimed cards in the cumulative bonus.
    flow=graph('PreviewTrait')
    flow=put(flow,'PreviewBonus','')
    flow=put(flow,'PreviewCount','0')
    history=foreach(flow,get('RglTraitIds3745'))
    matched,_=branch((history,'LoopBody'),eq((history,'Array Element'),inp('TraitId')))
    put(matched,'PreviewCount',plus(field('PreviewCount'),1))
    more,_=branch((history,'Completed'),gt(field('PreviewCount'),'0'))
    for trait_id,(points,unit,limit) in rgl_bonus_steps.items():
        if limit<2:
            continue
        found,more=branch(more,eq(inp('TraitId'),trait_id))
        _,found=branch(found,gt(field('PreviewCount'),str(limit-1)))
        total=integer(times(plus(field('PreviewCount'),1),points))
        put(found,'PreviewBonus',concat('\n选后累计 +',total,unit))

    flow=graph('ResolveThumb')
    for identifier,thumbnail in rgl_previews.items():
        match,flow=branch(flow,eq(inp('Room'),identifier))
        put(match,'Thumb',thumbnail)
    put(flow,'Thumb','')

    flow=graph('PaintRooms')
    flow,_=branch(flow,state_is(SELECT))
    _,flow=branch(flow,field('Final'))
    for n in range(3):
        flow=run(flow,'ResolveThumb',Room=card(room,n,'id'))
        flow=put(flow,'Thumb'+str(n+1),field('Thumb'))
    flow,_=branch(flow,valid(get('RoundController3744')))
    flow=display(flow,'ShowRoomPreviews',Path1=field('Thumb1'),Path2=field('Thumb2'),Path3=field('Thumb3'))
    display(flow,'ShowBoonArt',**{'Trait'+str(n+1):card(room,n,'boon') for n in range(3)})

    flow=graph('Draw')
    flow,_=branch(flow,valid(field('View')))
    flow=can_choose(flow)
    reduced,flow=branch(flow,field('Recovering'))
    args={f'{label}{n}':text('') for n in [2,3] for label in ('Title','Subtitle','Detail')}
    display(reduced,'ShowChoices',Reward='true',CanExtract='true',Title1=text('继续下一关'),
            Subtitle1=text('物品发放未确认'),Detail1=text('保留背包现状，本关不再补发。'),**args)
    equipment,locations=branch(flow,state_is(REWARD))
    for is_reward,source in [(False,locations),(True,equipment)]:
        args={}
        for n in range(3):
            if is_reward:
                title=item(n,'label')
                gear=eq(item(n,'kind'),'gear')
                details=item(n,'detail')
                split=call(string,'Split',SourceString=details,InStr='　')
                category=choose(gear,'装备','消耗品')
                subtitle=choose((split,'ReturnValue'),(split,'LeftS'),category)
                # UI separates the caption, innate stats and optional bonus lines.
                # Retain the caption for rarity and the full record for layout.
                detail=details
            else:
                title=card(room,n,'label')
                subtitle=card(room,n,'boonLabel')
                source=run(source,'PreviewTrait',TraitId=card(room,n,'boon'))
                cache='Bonus'+str(n+1)
                source=put(source,cache,field('PreviewBonus'))
                detail=concat(card(room,n,'boonText'),field(cache))
                if n==2:
                    title=choose(field('ChoiceStage'),concat('首领 · ',title),title)
                    detail=choose(field('ChoiceStage'),concat(detail,'\n击败后每格刷新 +2'),detail)
            args.update({f'Title{n+1}':text(title),f'Subtitle{n+1}':text(subtitle),f'Detail{n+1}':text(detail)})
        visibility='true' if is_reward else 'false'
        source=display(source,'ShowChoices',Reward=visibility,CanExtract=visibility,**args)
        source=run(source,'Summary')
        if is_reward:
            source=display(source,'ShowGearArt',Id1=item(0,'id'),Id2=item(1,'id'),Id3=item(2,'id'))
            display(source,'SetRerolls',Visible='true',**{
                'Left'+str(n+1):refresh_left(n) for n in range(3)})
        else:
            run(source,'PaintRooms')

    # A refresh changes just this position. The immutable replacement bank
    # survives hiding the UI, a full backpack and a transient lost controller.
    flow=graph('Refresh')
    flow,_=branch(flow,state_is(REWARD))
    flow=require_room(flow)
    flow,_=branch(flow,get('RglCombatCleared'))
    flow,_=branch(flow,field('CardsOpen'))
    flow,_=branch(flow,eq(field('Nonce'),column('nonce')))
    for blocked in ('Recovering','Compact','ExitPrompt','ChoiceLocked'):
        _,flow=branch(flow,field(blocked))
    paths=[]
    for n in range(3):
        match,flow=branch(flow,same(get('RglInputChoice'),str(7+n)))
        available,exhausted=branch(match,gt(refresh_left(n),'0'))
        invoke(exhausted,'RglInputConsumeRefresh')
        match=put(available,'RefreshUsed'+str(n+1),plus(refresh_count(n),1))
        match=put(match,'Refreshed'+str(n+1),same(refresh_left(n),'0'))
        paths.append(run(match,'Record',Step='reroll:'+str(n+1)))
    refreshed=run(invoke(join(*paths),'RglInputConsumeRefresh'),'Draw')
    invoke(refreshed,'RglInputCardsShown')

    flow=graph('Dismiss')
    flow=put(flow,'CardsOpen','false')
    flow=invoke(flow,'RglInputClose')
    flow,_=branch(flow,valid(field('View')))
    display(flow,'HideChoices')

    flow=graph('Choose')
    flow=can_choose(flow)
    flow,_=branch(flow,field('CardsOpen'))
    flow,_=branch(flow,valid(field('View')))
    _,flow=branch(flow,field('ChoiceLocked'))
    # Avoid reformatting the entire widget on idle ticks.
    rewards,locations=branch(flow,state_is(REWARD))
    rewards=require_room(rewards)
    rewards,_=branch(rewards,get('RglCombatCleared'))
    # The input actor clears its armed flag as it delivers a confirmed exit.
    # Consume that final result before interpreting the flag as cancellation.
    confirmed,rewards=branch(rewards,same(get('RglInputChoice'),'4'))
    arm,unchanged=branch(rewards,calc('NotEqual_BoolBool',A=field('ExitPrompt'),B=get('RglExitArmed')))
    arm=put(arm,'ExitPrompt',get('RglExitArmed'))
    confirm,cancel=branch(arm,field('ExitPrompt'))
    shown=display(confirm,'ShowExtractConfirmation')
    shown=invoke(shown,'RglPointerSync')
    showing,ready=branch(unchanged,field('ExitPrompt'))
    invoke(join(shown,showing),'RglInputConfirmShown')
    compact,ready=branch(ready,calc('NotEqual_BoolBool',A=field('Compact'),B=get('RglInputCompact')))
    compact=put(join(compact,cancel),'Compact',get('RglInputCompact'))
    repainted=display(compact,'SetChoicesCompact',Compact=field('Compact'))
    repainted=invoke(repainted,'RglPointerSync')
    _,expanded=branch(repainted,field('Compact'))
    _,ready=branch(ready,field('Compact'))
    idle,ready=branch(ready,same(get('RglInputChoice'),'0'))
    # Input polls more frequently than the director. Authorize item decisions
    # only once the previous prompt or confirmation has actually been hidden.
    invoke(join(expanded,idle),'RglInputCardsShown')
    refresh,ready=branch(ready,plan_between(get('RglInputChoice'),'7','9'))
    run(refresh,'Refresh')
    flow=join(confirmed,ready,locations)
    flow,_=branch(flow,plan_between(get('RglInputChoice'),'1','4'))
    flow=put(flow,'Choice',get('RglInputChoice'))
    flow=put(flow,'ChoiceLocked','true')
    flow=run(flow,'Dismiss')
    resolved,location=branch(flow,state_is(REWARD))
    leave,select=branch(resolved,same(field('Choice'),'4'))
    run(leave,'Leave')
    resume,select=branch(select,field('Recovering'))
    resume=ensure(resume,same(field('Choice'),'1'),'invalid-recovery-pick')
    run(run(resume,'Record',Step='continued-with-bag'),'Retire')
    picks=[]
    for n in range(3):
        picked,select=branch(select,same(field('Choice'),str(n+1)))
        picks.append(put(picked,'Choice',plus(field('Choice'),times(refresh_count(n),3))))
    select=join(*picks)
    select=put(select,'PickBase',plus(field('Base'),plus(str(len(stage)+3*len(room)),
                    times(minus(field('Choice'),1),len(reward)))))
    run(select,'Claim')
    location=ensure(location,plan_between(field('Choice'),'1','3'),'not-a-room')
    location=put(location,'PickBase',plus(field('Base'),plus(str(len(stage)),
                     times(minus(field('Choice'),1),len(room)))))
    run(location,'Route')

    flow=graph('Route')
    flow=ensure(flow,state_is(SELECT),'stale-room-pick')
    flow=ensure(flow,eq(column('nonce'),field('Nonce')),'stale-room-plan')
    boss,normal=branch(flow,field('Final'))
    boss=ensure(boss,same(field('Choice'),'1'),'wrong-boss-index')
    boss=ensure(boss,same(field('PickBase'),plus(field('Base'),len(stage))),'wrong-boss-column')
    boss=ensure(boss,eq(field('RoomId'),room_cell('id')),'wrong-boss-room')
    flow=join(normal,boss)
    flow=ensure(flow,gt(value(string,'Len',S=room_cell('id')),'0'),'empty-room')
    flow=put(flow,'RoomId',room_cell('id'))
    flow=put(flow,'SelectedRoom',room_cell('label'))
    automatic,chosen=branch(flow,field('Final'))
    chosen=ensure(chosen,gt(value(string,'Len',S=room_cell('boon')),'0'),'missing-map-trait')
    chosen=invoke(chosen,'ApplyRglTrait3745',TraitId=room_cell('boon'),ClaimId=concat(field('Nonce'),'|map'))
    applied,failed=branch(chosen,get('RglTraitApplied3745'))
    failed=run(failed,'Record',Step=concat('map-trait-failed:',room_cell('boon')))
    failed=put(failed,'ChoiceLocked','false')
    run(progress(failed,'强化未生效 · 可重新选择区块'),'Prompt')
    applied=run(applied,'Record',Step=concat('map-trait:',room_cell('boon')))
    applied=put(applied,'Boss',calc('BooleanAND',A=field('ChoiceStage'),B=same(field('Choice'),'3')))
    run(join(automatic,applied),'StartRoom')

    # Deliver the selected card to the offline floor selector before A/D/S
    # streams become visible. Bind both the plan and the room. The fixed
    # creatures, props and random tables remain native.
    flow=graph('BindBand')
    flow=put(flow,'Band','')
    flow,_=branch(flow,state_is(STREAM))
    flow,_=branch(flow,eq(field('Nonce'),column('nonce')))
    flow,_=branch(flow,eq(field('RoomId'),room_cell('id')))
    request=call(play,'CreateSaveGameObject',SaveGameClass=record_class.get_path_name())
    message=request,'ReturnValue'
    flow,_=branch(after(flow,request),valid(message))
    payload=g.add_get_member_variable_node('Events',record_class.get_path_name())
    wire(payload,'self',message)
    scope=[get('PlanMatch'),get('PlanGeneration'),get('PlanDigest'),integer(field('Stage')),
           field('Nonce'),integer(field('Choice')),field('RoomId'),field('DeckDigest')]
    for item in ('DND3745.RglFloor.Request.1',*scope):
        flow=after(flow,call(array,'Array_Add',TargetArray=(payload,'Events'),NewItem=item))
    send=call(play,'SaveGameToSlot',SaveGameObject=message,UserIndex='0',
              SlotName=concat('DNDRglFloorReq3745_',get('PlanMatch')))
    flow,_=branch(after(flow,send),(send,'ReturnValue'))
    answer=concat('DNDRglFloorAck3745_',get('PlanMatch'))
    exists=call(play,'DoesSaveGameExist',SlotName=answer,UserIndex='0')
    flow,_=branch(after(flow,exists),(exists,'ReturnValue'))
    flow=reset_ref(flow,key('BandReceipt'))
    load=call(play,'LoadGameFromSlot',SlotName=answer,UserIndex='0')
    flow,_=branch(after(flow,load),valid((load,'ReturnValue')))
    flow=after(flow,call(sysapi,'SetObjectPropertyByName',Object=current_manager(),
                         PropertyName=key('BandReceipt'),Value=(load,'ReturnValue')))
    flow,_=branch(flow,valid(field('BandReceipt')))
    receipt=g.add_get_member_variable_node('Events',record_class.get_path_name())
    wire(receipt,'self',field('BandReceipt'))
    rows=receipt,'Events'
    flow,_=branch(flow,size_is(rows,10))
    for i,item in enumerate(('DND3745.RglFloor.Receipt.1',*scope)):
        flow,_=branch(flow,eq(rgl_gear_event(rows,i),item))
    def per_floor(ruins,crypt,inferno):
        return choose(gt(field('Stage'),'10'),inferno,choose(gt(field('Stage'),'5'),crypt,ruins))

    def ordinary_band():
        return eq(column('floor'),per_floor('ruins','crypt','inferno'))

    # The native selector validates every qualified floor, including T3's
    # nightmare override. Both higher tiers use high-roller loot bands.
    code=choose(ordinary_band(),per_floor('2021','2022','2023'),per_floor('3021','3022','3023'))
    flow,_=branch(flow,eq(rgl_gear_event(rows,9),code))
    put(flow,'Band',code)

    # The native result is normally synchronous. Retrying a missed request in
    # the very same frame cannot recover a transiently absent player source.
    # Hold the room at the initial movement step until one verified receipt
    # or the bounded retry limit. Never repeat the map choice or its bonus.
    flow=graph('SyncBand')
    flow,_=branch(flow,state_is(STREAM))
    _,flow=branch(flow,field('BandChecked'))
    flow=put(flow,'BandTries',plus(field('BandTries'),1))
    flow=run(flow,'BindBand')
    missed,bound=branch(flow,eq(field('Band'),''))
    ordinary,strict=branch(missed,ordinary_band())
    exhausted,_=branch(ordinary,gt(field('BandTries'),'3'))
    # Never start a high-tier room with a missing or ordinary receipt.
    # Loading holds TickRoom until this succeeds. Fail releases the curtain.
    expired,_=reached(strict,5)
    expired=run(expired,'Record',Step='band:unconfirmed')
    fault(expired,'tier-band-unconfirmed')
    done=put(join(exhausted,bound),'BandChecked','true')
    run(done,'Record',Step=concat('band:',choose(eq(field('Band'),''),'unconfirmed',field('Band'))))

    flow=graph('StartRoom')
    flow=valid_stage(flow)
    pawn=get('RoundPawn3744')
    player_state=g.add_get_member_variable_node('PlayerState','/Script/Engine.Pawn')
    wire(player_state,'self',pawn)
    actor_state=player_state,'PlayerState'
    flow=ensure(flow,valid(actor_state),'unbound-player-state')
    flow=stage_phase(flow,STREAM,'room-request')
    flow=hold_curtain(flow,'true')
    flow=put(flow,'ArrivalSeen','false')
    flow=progress(flow,concat('正在进入 ',field('SelectedRoom')))
    flow=put(flow,'BandTries','0')
    flow=put(flow,'BandChecked','false')
    flow=run(flow,'SyncBand')
    origin=calc('MakeVector',X=scalar(column('originX')),Y=scalar(column('originY')),Z='0')
    default_rotation='(Pitch=0,Yaw=0,Roll=0)'
    spawn=calc('MakeVector',X=scalar(room_cell('x')),Y=scalar(room_cell('y')),Z=scalar(room_cell('z')))
    paths={name:room_cell('p'+name[1:]) for name in ['PathA','PathD','PathS','PathNav']}
    names={'SpawnNames'+layer:value(string,'ParseIntoArray',SourceString=room_cell('names'+layer),
                                     Delimiter='|',CullEmptyStrings='true') for layer in ('A','D','S')}
    flow=invoke(flow,'RglRequestRoom',Token=field('Nonce'),Pawn=pawn,Controller=get('RoundController3744'),
                PlayerState=actor_state,HoldFloor=field('HoldFloor'),HoldLocation=field('HoldLocation'),
                HoldRotation=field('HoldRotation'),Origin=origin,Rotation=default_rotation,
                HasSpawnPose=eq(room_cell('usePoint'),'1'),SpawnLocalLocation=spawn,
                SpawnLocalRotation=default_rotation,BossStage=field('Boss'),**paths,**names)
    ensure(flow,eq(get('RglRoomToken'),field('Nonce')),'load-request-rejected')

    flow=graph('Loading')
    flow,retry=branch(flow,field('BandChecked'))
    run(retry,'SyncBand')
    flow=invoke(flow,'RglTickRoom')
    failed,check=branch(flow,same(get('RglRoomState'),'7'))
    fault(failed,concat('room:',get('RglRoomFailure')))
    ready,waiting=branch(check,get('RglRoomReady'))
    timeout,_=reached(waiting,90)
    fault(timeout,'room-ready-timeout')
    ready=ensure(ready,eq(get('RglRoomToken'),field('Nonce')),'old-room-arrived')
    ready=ensure(ready,eq(get('RglCombatToken'),field('Nonce')),'combat-binding')
    # Wait for a second dispatch with the actual pawn and all three matching,
    # visible level objects. This spans a viewport update after teleportation.
    ready=invoke(ready,'RglInspectReadyRoom')
    ready,gap=branch(ready,get('RglRoomStillLive'))
    gap=put(gap,'ArrivalSeen','false')
    expired,_=reached(gap,90)
    fault(expired,'arrival-not-visible')
    ready,initial_frame=branch(ready,field('ArrivalSeen'))
    put(initial_frame,'ArrivalSeen','true')
    captured,ready=branch(ready,get('RglRoomUsedEarlyStart'))
    ready=join(run(captured,'Record',Step='start-captured'),ready)
    backup,native=branch(ready,get('RglRoomUsedStartBackup'))
    ready=join(run(backup,'Record',Step='start-backup'),native)
    ready=invoke(ready,'AuditRglTraits3745')
    verified,uncertain=branch(ready,get('RglTraitAuditPassed3745'))
    uncertain=run(uncertain,'Record',Step='traits-unconfirmed')
    ready=join(verified,uncertain)
    ready=stage_phase(ready,FIGHT,'landed')
    ready=put(ready,'ChoiceLocked','false')
    ready=hold_curtain(ready,'false')
    progress(ready,choose(field('Boss'),'击败本关首领','正在清点怪物'))

    flow=graph('Battle')
    flow=require_room(flow)
    flow,failed=branch(flow,eq(get('RglCombatFault'),''))
    fault(failed,concat('combat:',get('RglCombatFault')))
    count_returned=get('RglCombatRecovered')
    recovered,unchanged=branch(flow,gt(count_returned,field('LastReturned')))
    recovered=put(recovered,'LastReturned',count_returned)
    recovered=run(recovered,'Record',Step=concat('enemy-return:',integer(count_returned)))
    flow=join(recovered,unchanged)
    cleared,check=branch(flow,get('RglCombatCleared'))
    # Re-sample at the transition. The player can then compare the cards
    # or search for loot without a late summon retracting an earned choice.
    cleared=invoke(cleared,'SealRGLCombat',Token=field('Nonce'))
    cleared,_=branch(cleared,get('RglCombatSealed'))
    won,pick=branch(cleared,field('Final'))
    won,_=branch(won,get('RglCombatBossDead'))
    won=stage_phase(won,VICTORY,'victory-loot')
    run(won,'Victory')
    run(pick,'Unlock')
    recorded,pending_nav=branch(check,field('NavReported'))
    sample,early=reached(pending_nav,4)
    sample=invoke(sample,'SampleRglNav3745')
    retry,report=branch(sample,eq(get('RglNavResult3745'),''))
    report=put(report,'NavReported','true')
    report=run(report,'Record',Step=get('RglNavResult3745'))
    check=join(recorded,early,retry,report)
    observed=get('RglCombatObserved')
    dead=get('RglCombatDead')
    target=get('RglCombatRequired')
    pending=get('RglCombatPending')
    # An ordinary jump or a short boss animation never replaces the objective.
    lost=calc('BooleanOR',A=eq(get('RglCombatFaultCandidate'),'ordinary-outside-room'),
              B=eq(get('RglCombatFaultCandidate'),'boss-outside-room'))
    blocked,normal_play=branch(check,lost)
    alert,brief=branch(blocked,calc('GreaterEqual_DoubleDouble',A=now(),
                                  B=calc('Add_DoubleDouble',A=get('RglCombatFaultSince'),B='8.0')))
    progress(put(alert,'LastSeen','-1'),'目标离开区块 · 正在确认返回位置')
    check=join(normal_play,brief)
    boss,normal=branch(check,field('Boss'))
    ready,not_found=branch(boss,get('RglCombatBossBound'))
    progress(ready,'击败本关首领')
    late,_=reached(not_found,25)
    warn,_=branch(late,calc('NotEqual_IntInt',A=field('LastSeen'),B=observed))
    warn=put(warn,'LastSeen',observed)
    warn=run(warn,'Record',Step='boss-not-observed')
    progress(warn,'正在确认首领')
    changed=[]
    for k,sample in [('LastKills',dead),('LastSeen',observed),('LastTarget',target),('LastPending',pending)]:
        change,normal=branch(normal,calc('NotEqual_IntInt',A=field(k),B=sample))
        changed.append(change)
    refresh=join(*changed)
    for k,sample in [('LastKills',dead),('LastSeen',observed),('LastTarget',target),('LastPending',pending)]:
        refresh=put(refresh,k,sample)
    refresh=run(refresh,'Record',Step=concat('count:',integer(target),':',integer(pending)))
    known,unknown=branch(refresh,gt(target,'0'))
    progress(known,concat('清剿 ',integer(dead),' / ',integer(target),'  ·  共 ',integer(observed)))
    progress(unknown,'正在清点怪物')

    flow=graph('Unlock')
    flow=require_room(flow)
    flow,_=branch(flow,state_is(FIGHT))
    flow,_=branch(flow,get('RglCombatCleared'))
    flow,_=branch(flow,get('RglCombatSealed'))
    _,flow=branch(flow,field('Final'))
    boss,normal=branch(flow,field('Boss'))
    boss,_=branch(boss,get('RglCombatBossDead'))
    award,awarded=branch(boss,gt(field('Stage'),field('LastBossRewardStage')))
    award=put(award,'LastBossRewardStage',field('Stage'))
    award=put(award,'RefreshBudget',plus(field('RefreshBudget'),2))
    flow=join(award,awarded,normal)
    flow=stage_phase(flow,REWARD,'earned')
    flow=put(flow,'Compact','true')
    flow=progress(flow,'已达成目标 · 可继续清怪和搜刮')
    run(flow,'Prompt')

    # External gear confirmation is asynchronous. A missing reply must not
    # produce a second grant or advance the level. Each stage has one reward.
    flow=graph('Claim')
    flow=ensure(flow,state_is(REWARD),'stale-reward')
    flow=ensure(flow,get('RglCombatCleared'),'uncleared-reward')
    flow=ensure(flow,eq(field('Nonce'),column('nonce')),'old-reward-plan')
    flow=put(flow,'LastClaim',reward_cell('id'))
    gear=ensure(flow,calc('BooleanOR',A=eq(reward_cell('kind'),'gear'),
                          B=eq(reward_cell('kind'),'consumable')),'unknown-item')
    gear=stage_phase(gear,CLAIM,concat('gear:',field('LastClaim')))
    gear=progress(gear,concat('正在放入背包 · ',reward_cell('label')))
    gear=run(gear,'RequestGear',Stage=field('Stage'),StageNonce=field('Nonce'),Option=field('Choice'),ItemId=field('LastClaim'))
    run(gear,'Payout')

    flow=graph('Payout')
    flow,_=branch(flow,state_is(CLAIM))
    final_read,regular=reached(flow,35)
    flow=join(invoke(final_read,'RglReadGearReceipt3745'),regular)
    success,waiting=branch(flow,same(field('GearStatus'),'2'))
    success=run(success,'Record',Step=concat('in-bag:',field('LastClaim')))
    success=invoke(success,'RglStopGear3745')
    run(success,'Retire')
    retry,waiting=branch(waiting,same(field('GearStatus'),'3'))
    idle,waiting=branch(waiting,same(field('GearStatus'),'0'))
    retry=invoke(join(retry,idle),'RglStopGear3745')
    retry=put(retry,'ChoiceLocked','false')
    retry=stage_phase(retry,REWARD,'retry-reward')
    run(progress(retry,'未入包 · 腾出空间或重选'),'Prompt')
    # Once the sender can no longer provide proof, retain whatever is in the
    # real inventory. Never create a new grant or claim this gear was awarded.
    overtime,waiting=reached(waiting,35)
    overtime=invoke(overtime,'RglStopGear3745')
    overtime=put(overtime,'ChoiceLocked','false')
    overtime=put(overtime,'Recovering','true')
    overtime=stage_phase(overtime,REWARD,'gear-unverified')
    run(progress(overtime,'未确认入包 · 可继续或撤离'),'Prompt')
    uncertain,_=branch(waiting,same(field('GearStatus'),'4'))
    progress(uncertain,'正在核对背包 · 请稍候')

    flow=graph('Retire')
    flow,_=branch(flow,calc('BooleanOR',A=state_is(REWARD),B=state_is(CLAIM)))
    flow=require_room(flow)
    flow=ensure(flow,get('RglCombatCleared'),'retire-before-clear')
    flow=ensure(flow,plan_between(field('Stage'),'1','14'),'retire-final')
    flow=stage_phase(flow,RETIRE,'retire')
    flow=invoke(flow,'RglClearFatal3745')
    flow=hold_curtain(flow,'true')
    flow=progress(flow,choose(field('Recovering'),'正在前往下一关',concat('已获得 ',reward_cell('label'))))
    invoke(flow,'RglCloseRoom',Token=field('Nonce'))

    flow=graph('Draining')
    flow=invoke(flow,'RglTickRoom')
    bad,flow=branch(flow,same(get('RglRoomState'),'7'))
    fault(bad,concat('retire:',get('RglRoomFailure')))
    idle,waiting=branch(flow,same(get('RglRoomState'),'0'))
    timeout,_=reached(waiting,90)
    fault(timeout,'old-stream-still-registered')
    idle=ensure(idle,eq(get('RglRoomToken'),field('Nonce')),'drained-another-room')
    stops=[]
    for number in ('3','6','9','12'):
        shop,idle=branch(idle,same(field('Stage'),number))
        stops.append(shop)
    # Only an empty, fully unloaded encounter can host a trading stop.
    # Its NPC is a persistent-level guest, never a combat spawn.
    shop=stage_phase(join(*stops),REST,'rest')
    shop=invoke(shop,'RglResetShopObservation3745')
    shop=invoke(shop,'RglShowLodge3745')
    shop=invoke(shop,'RglBindShelf3745')
    shop=hold_curtain(shop,'false')
    shop=progress(shop,'安全休息区 · 长按 F1 前进')
    run(shop,'VisitRest')
    idle=put(idle,'Stage',plus(field('Stage'),1))
    run(idle,'BeginStage')

    flow=graph('VisitRest')
    flow,_=branch(flow,state_is(REST))
    flow,_=branch(flow,same(get('RglRoomState'),'0'))
    flow,_=branch(flow,valid(get('RoundController3744')))
    flow=invoke(flow,'RglRestInput3745')
    skip,flow=branch(flow,get('RglRestContinue3745'))
    run(skip,'FinishRest')
    flow,no_shelf=branch(flow,get('RglShopBound3745'))
    progress(no_shelf,'货架暂不可用 · 长按 F1 前进')
    ready,waiting=branch(flow,get('RglSmugglerReady3745'))
    waiting=invoke(waiting,'RglOpenSmuggler3745')
    appeared,waiting=branch(waiting,get('RglSmugglerReady3745'))
    present=invoke(join(appeared,ready),'RglObserveShop3745')
    progress(present,'F 与走私商交易 · 长按 F1 前进')
    absent,_=reached(waiting,6)
    progress(absent,'商人暂未到达 · 长按 F1 前进')

    flow=graph('FinishRest')
    flow,_=branch(flow,state_is(REST))
    flow,_=branch(flow,same(get('RglRoomState'),'0'))
    flow,_=branch(flow,eq(field('Nonce'),column('nonce')))
    flow=hold_curtain(flow,'true')
    flow=invoke(flow,'RglCloseSmuggler3745')
    flow=invoke(flow,'RglRestoreShelf3745')
    flow=invoke(flow,'RglHideLodge3745')
    flow=invoke(flow,'RglResetShopObservation3745')
    flow=run(flow,'Record',Step='rest-finished')
    flow=put(flow,'Stage',plus(field('Stage'),1))
    run(flow,'BeginStage')

    # A cleared boss leaves the native corpse and its loot in the room.
    # Arm the existing F2 confirmation without opening an item hand.
    flow=graph('Victory')
    flow,_=branch(flow,state_is(VICTORY))
    flow=require_room(flow)
    flow,_=branch(flow,get('RglCombatBossDead'))
    flow=run(flow,'BindView')
    flow,_=branch(flow,valid(field('View')))
    flow=progress(flow,'已通关 · 可自由搜刮')
    flow=put(flow,'ExitPrompt','false')
    flow=put(flow,'Compact','true')
    flow=display(flow,'ShowVictory')
    flow=store(flow,'RglInputOptionCount','1')
    flow=store(flow,'RglInputStartCompact','true')
    flow=invoke(flow,'RglInputOpen',AllowExit='true')
    put(flow,'CardsOpen','true')

    flow=graph('AwaitLoot')
    flow,_=branch(flow,state_is(VICTORY))
    flow=require_room(flow)
    flow,_=branch(flow,get('RglCombatBossDead'))
    rebind,flow=branch(flow,calc('EqualEqual_BoolBool',A=field('CardsOpen'),B='false'))
    run(rebind,'Victory')
    finish,flow=branch(flow,same(get('RglInputChoice'),'4'))
    run(put(finish,'Choice','4'),'Leave')
    changed,stable=branch(flow,calc('NotEqual_BoolBool',A=field('ExitPrompt'),B=get('RglExitArmed')))
    changed=put(changed,'ExitPrompt',get('RglExitArmed'))
    opening,cancel=branch(changed,field('ExitPrompt'))
    opening=display(opening,'ShowExtractConfirmation')
    opening=invoke(opening,'RglPointerSync')
    open_now,free=branch(stable,field('ExitPrompt'))
    invoke(join(opening,open_now),'RglInputConfirmShown')
    cancel=display(cancel,'ShowVictory')
    invoke(cancel,'RglPointerSync')
    # F1 has no reward hand to expand in the final room. Keep F2 live.
    _,restore=branch(free,get('RglInputCompact'))
    run(restore,'Victory')

    # Both withdrawal and victory need explicit confirmation. Keep live
    # geometry and the native loot actors until escape has been accepted.
    flow=graph('Leave')
    flow=require_room(flow)
    flow,_=branch(flow,get('RglCombatCleared'))
    final,early=branch(flow,field('Final'))
    final,_=branch(final,state_is(VICTORY))
    final,_=branch(final,same(field('Choice'),'4'))
    final,_=branch(final,get('RglCombatBossDead'))
    final=put(final,'WinType','cleared')
    early,_=branch(early,state_is(REWARD))
    early,_=branch(early,same(field('Choice'),'4'))
    early=put(early,'WinType','withdrawn')
    flow=put(join(final,early),'ExitCompletion',choose(field('Boss'),'boss','kills'))
    flow=invoke(flow,'ResetRglDevFatal3745')
    flow=run(flow,'Dismiss')
    flow=stage_phase(flow,EXTRACT,field('WinType'))
    flow=progress(flow,choose(field('Final'),'通关 · 正在返回大厅','撤离 · 正在返回大厅'))
    run(flow,'TryExit')

    flow=graph('TryExit')
    flow,_=branch(flow,state_is(EXTRACT))
    flow,_=branch(flow,eq(field('Nonce'),column('nonce')))
    flow=put(flow,'ExitTries',plus(field('ExitTries'),1))
    flow=put(flow,'NextExitTry',calc('Add_DoubleDouble',A=now(),B='2.0'))
    invoke(flow,'RequestRglExit3745',Stage=field('Stage'),StageNonce=field('Nonce'),
           Outcome=field('WinType'),Completion=field('ExitCompletion'))

    flow=graph('AwaitExit')
    # Only SetPhase sets BeganAt. A retry or continuing movement lock
    # cannot restart this delay. A late receipt always wins the last read.
    expired,flow=reached(flow,45)
    expired=invoke(expired,'ResolveRglExitTimeout3745')
    _,expired=branch(expired,get('AbandonStairAccepted3745'))
    fault(expired,'exit-unconfirmed')
    slow,fast=reached(flow,10)
    pending,slow=branch(slow,plan_between(field('ExitStatus'),'2','3'))
    flow=join(progress(pending,'正在核对撤离结果 · 请稍候'),slow,fast)
    retry,_=branch(flow,calc('BooleanOR',A=same(field('ExitStatus'),'4'),B=same(field('ExitStatus'),'0')))
    retry,_=branch(retry,calc('GreaterEqual_DoubleDouble',A=now(),B=field('NextExitTry')))
    retry,_=branch(retry,valid(get('HealthTask3744')))
    # Never create a new outcome. If an overlap fails, retry the same frozen
    # intention with a cooldown. No gear is committed by this timer.
    later,immediate=branch(retry,gt(field('ExitTries'),'2'))
    later=progress(later,'请在平地停留 · 正在重试')
    later=run(later,'TryExit')
    put(later,'NextExitTry',calc('Add_DoubleDouble',A=now(),B='8.0'))
    run(immediate,'TryExit')

    flow=graph('Fail')
    _,flow=branch(flow,field('Faulted'))
    flow=put(flow,'Faulted','true')
    flow=put(flow,'PhaseBeforeError',field('Phase'))
    flow=put(flow,'Fault',inp('Reason'))
    flow=stage_phase(flow,FAULT,concat('fault:',field('Fault')))
    flow=invoke(flow,'ResetRglDevFatal3745')
    flow=invoke(flow,'RglCloseSmuggler3745')
    flow=invoke(flow,'RglRestoreShelf3745')
    flow=invoke(flow,'RglHideLodge3745')
    flow=run(flow,'BindView')
    flow=run(flow,'Dismiss')
    flow=hold_curtain(flow,'false')
    flow=invoke(flow,'RglStopGear3745')
    flow=invoke(flow,'RglReleaseRoomMovement')
    flow=after(flow,call(sysapi,'K2_ClearTimer',FunctionName=key('Dispatch')))
    progress(flow,choose(eq(field('Fault'),'exit-unconfirmed'),
                         '未收到撤离确认 · 请用 Esc 返回大厅','关卡异常 · 请用 Esc 返回大厅'))

    flow=graph('Stop')
    flow=after(flow,call(sysapi,'K2_ClearTimer',FunctionName=key('Boot')))
    flow=invoke(flow,'ResetRglDevFatal3745')
    flow=invoke(flow,'RglCloseSmuggler3745')
    flow=invoke(flow,'RglRestoreShelf3745')
    flow=invoke(flow,'RglHideLodge3745')
    flow,inactive=branch(flow,field('Active'))
    retry,inactive=branch(inactive,field('TraitRemovalPending'))
    inactive=join(inactive,invoke(retry,'ClearRglTraits3745'))
    flow=run(flow,'Record',Step='released')
    flow=after(flow,call(sysapi,'K2_ClearTimer',FunctionName=key('Dispatch')))
    flow=after(flow,call(sysapi,'K2_ClearTimer',FunctionName='PollRglExit3745'))
    abort,keep=branch(flow,plan_between(field('ExitStatus'),'1','3'))
    flow=join(invoke(abort,'FailRglExit3745'),keep)
    flow=run(flow,'Dismiss')
    flow=invoke(flow,'RglReleaseRoomMovement')
    flow=invoke(flow,'RglStopGear3745')
    flow=invoke(flow,'ClearRglTraits3745')
    flow=invoke(flow,'EndRGLCombat',RemovePersistent='false')
    flow=put(flow,'Active','false')
    visible,hidden=branch(join(flow,inactive),valid(field('View')))
    visible=after(visible,call('/Script/UMG.Widget','RemoveFromParent',self=field('View')))
    reset_ref(join(visible,hidden),key('View'))

build_rgl_director()
