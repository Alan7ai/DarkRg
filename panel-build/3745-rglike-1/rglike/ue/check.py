"""Read back saved assets and execute the authored graphs in the editor world."""
from pathlib import Path
import base64
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode=True
Q=Path(__file__).resolve().parents[1]
D=Q.parent
U=D/'research/lower-floor-3744'
W=U/'Saved/Package3744'
sys.path[:0]=[str(Q),str(Q/'ue_input'),str(Q/'ue_ui'),str(D/'framework/ue')]
from check_input import verify as verify_input
from check_ui import verify_widget
from range_check import set_field as set_native_field
from ue_traits.traits_ue_check import verify_traits
from ue.presentation import thumbnail_index,bonus_steps

L=u.BlueprintEditorLibrary
root='/Game/DNDLocal/LowerFloor/'
manager=u.load_asset(root+'BP_DNDRglRun3745')
ordinary=u.load_asset(root+'BP_DNDTransit3723')
hold=u.load_asset(root+'BP_DNDRglHold3745')
widget=u.load_asset(root+'WBP_DNDRglikeChoices')
market_widget=u.load_asset(root+'WBP_DNDRglMarket')
single_map=u.load_asset(root+'WBP_DNDRglRoomMap')
for asset in [manager,ordinary,hold,widget,market_widget,single_map]:
    assert asset and L.compile_blueprint(asset),asset
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
project_saved=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
assert project_saved.is_relative_to(U.resolve()),project_saved
slots=project_saved/'SaveGames'
slots.mkdir(parents=True,exist_ok=True)
assert slots.resolve()==slots and not slots.is_symlink()
fixtures=json.loads((W/'rgl-fixtures.json').read_text(encoding='utf8'))
report={"scripts":[],"decks":[],"widgets":[],"errors":[]}
main_file=slots/'DNDRoundPlan3744.sav'
rgl_file=slots/'DNDRglPlan3745.sav'
exit_file=slots/'DNDRglExitAck3745.sav'
journal_files=[slots/('DNDRglHistory3745_'+f['identity']['matchKey']+'.sav') for f in fixtures]
test_files=[main_file,rgl_file,exit_file,*journal_files]
assert all(not f.exists() for f in test_files),test_files

def fill(sample,target,tag):
    raw=base64.b64decode(sample[tag],validate=True)
    assert raw[:4]==b'GVAS'
    target.write_bytes(raw)

def actor(asset=manager):
    result=actors.spawn_actor_from_class(L.generated_class(asset),u.Vector(0,0,0),transient=True)
    assert result,asset
    return result

def method(obj,name,*arguments):
    return obj.call_method(name,arguments)

def set_field(obj,key,value):
    if isinstance(value,float):
        system=u.get_default_object(u.load_class(None,'/Script/Engine.KismetSystemLibrary'))
        method(system,'SetDoublePropertyByName',obj,key,value)
        assert obj.get_editor_property(key)==value,key
        return
    if not isinstance(value,str):
        return set_native_field(obj,key,value)
    system=u.get_default_object(u.load_class(None,'/Script/Engine.KismetSystemLibrary'))
    method(system,'SetStringPropertyByName',obj,key,value)
    assert str(obj.get_editor_property(key))==value,key

def verify_exit_receipts(sample):
    # The watcher and this fixture call the same encoder. Only the isolated
    # editor project's SaveGames directory is visible to this commandlet.
    identity=sample['identity']
    cases=sample['exitReceipts']
    assert len(cases)==len(sample['deck']['stages'])==15
    t=actor()
    passed=0
    rejected=0
    try:
        for stage,case in zip(sample['deck']['stages'],cases):
            for name,value in [('Match',identity['matchKey']),('Generation',str(identity['generation'])),
                               ('Digest',identity['planDigest']),('Stage',stage['index']),('StageNonce',stage['nonce']),
                               ('Outcome','cleared' if stage['index']==15 else 'withdrawn'),
                               ('BoundCompletion','boss' if stage['kind']=='boss' else 'kills')]:
                set_field(t,'RglExit'+name+'3745',value)
            assert len(case['invalid'])==10
            for encoded,written,valid in [(case['valid'],False,False),
                    *((invalid,True,False) for invalid in case['invalid']), (case['valid'],True,True)]:
                fill({'raw':encoded},exit_file,'raw')
                set_field(t,'RglExitMarkerWritten3745',written)
                set_field(t,'RglExitNativeAccepted3745',False)
                set_field(t,'RglExitNextAck3745',0.0)
                method(t,'ReadRglExitAcceptance3745')
                assert bool(t.get_editor_property('RglExitNativeAccepted3745'))==valid,(stage['index'],written,valid)
                if valid:
                    assert not t.get_editor_property('RglExitAckRecord3745')
                    passed+=1
                else:
                    rejected+=1
        assert passed==15 and rejected==165
        report.setdefault('exitReceipts',[]).append({'generation':identity['generation'],
                                                   'accepted':passed,'rejected':rejected})
    finally:
        actors.destroy_actor(t)


def verify_signatures():
    for fn in ['RglReadDeck3745','RglSetPhase3745','RglChoose3745','RglStartRoom3745',
               'RglRestoreNativeRoomLinks','RglPollNativeRoomLinks','RglRepairNativeSequenceBindings',
               'RglRegisterGuardShield3745','RglRetrySpawnGuardShields3745','CheckSpawnGuardShield3745',
               'RglPrepareVaultGate','RglRetireVaultGate','RglStartFinalVaultScene',
               'RglScanShopComponents3745','RglStopShopEvents3745',
               'RglBindBooth3745','RglUnbindBooth3745','RglFindShopPage3745','RglOpenShopPage3745',
               'RglPollShopPage3745','RglCloseShopPage3745','RglResetShopPage3745',
               'RglBindBand3745','RglSyncBand3745','RglMapPulse3745','RglMapLookup3745','RglMapPose3745','RglMapSuspend3745',
               'RglMapRelease3745','RglMapSuppressMini3745',
               'RglLoading3745','RglBattle3745','RglUnlock3745','RglPayout3745','RglAwaitExit3745',
               'RglFinishRest3745','RglShowLodge3745','RglHideLodge3745','RglRestInput3745',
               'RglOpenSmuggler3745','RglCloseSmuggler3745','ResetRglDevFatal3745',
               'RglDraining3745','RglStop3745','RglCaptureInitialRoom','RglRequestRoom',
               'RglPrepareRoomSafety','RglTickRoom','RglCloseRoom','BeginRGLCombat','PollRGLCombat',
               'EndRGLCombat','SealRGLCombat','PrepareRglCryptBoss','RglRequestGear3745','ApplyRglTrait3745',
               'RglPreviewTrait3745','RglRoomTryKnownStart','ReadRglExitAcceptance3745','AuditRglTraits3745',
               'ResolveRglExitTimeout3745','RglReadGearReceipt3745','RglComposeGearRequest3745',
               'RglCombatObserveCell','RglCombatReturnNeeded','RglCombatReturnTarget',
               'FilterInfernoGroups3745','ChooseInfernoGroup3745','RglRefresh3745','RglInputConsumeRefresh',
               'RglInputOpen','RglInputConfirmShown','RglInputCardsShown','RglReviewHealth3745',
               'RglPointerSync','RglPointerRelease','RglReadPanelCommand',
               'EnsureRglTraitOwner3745','RestoreRglTraitClaims3745',
               'RequestRglExit3745','PollRglExit3745','RecordPlayerDeath3744',
               'RglResolveThumb3745','RglPaintRooms3745','RglInspectReadyRoom',
               'RglArmBossLoot','RglPollBossLoot','RglCheckBossRewardDoor','RglWatchBossHoard',
               'WatchWhirlwind3745','RglPrepareHold3745','RglEnterHold3745','RglRecord3745']:
        graph=u.BlueprintGraphEditor.get_graph_editor_by_name(manager,fn)
        assert graph and not graph.list_nodes_with_errors(),fn
        assert len(graph.list_all_nodes())>1,fn
    for fn in ('SetHoldCurtain','ShowGearArt','ShowBoonArt','ShowVictory'):
        graph=u.BlueprintGraphEditor.get_graph_editor_by_name(widget,fn)
        assert graph and not graph.list_nodes_with_errors(),fn
        assert len(graph.list_all_nodes())>1,fn
    # No shared mutable class or menu event survives the alternate mode.
    assert L.generated_class(manager)!=L.generated_class(ordinary)
    def literals(asset,proc,pin):
        ed=u.BlueprintGraphEditor.get_graph_editor_by_name(asset,proc)
        assert ed
        return {str(p.get_pin_value()) for n in ed.list_all_nodes() for p in L.list_input_pins(n)
                    if str(p.get_pin_name())==pin}
    for obj,expected,rejected in [(manager,'DND3744.RGL1','DND3744.3'),(ordinary,'DND3744.3','DND3744.RGL1')]:
        tags=literals(obj,'ReadRoundPlan3744','B')
        assert expected in tags and rejected not in tags,(tags,obj)
    verify_traits(manager)
    report['scripts'].append('saved-functions-and-original-mode-isolation')

def verify_hold():
    from shop import lodge
    from ue_boundary.rgl_ruins_gate import BLOCK_HALF_EXTENT
    test=actor(hold)
    try:
        components=test.get_components_by_class(u.BoxComponent)
        assert len(components)==5,len(components)
        for part in components:
            assert str(part.get_collision_profile_name())=='BlockAll',part.get_collision_profile_name()
            assert part.get_unscaled_box_extent().z>0
            assert not part.get_editor_property('generate_overlap_events')
        scenery=test.get_components_by_class(u.StaticMeshComponent)
        decorations=list(lodge.dressing())
        assert len(scenery)==len(decorations),len(scenery)
        assert all(str(p.get_collision_profile_name())=='NoCollision' and not p.is_visible() for p in scenery)
        assert sorted(str(t) for p in scenery for t in p.get_editor_property('component_tags'))==sorted(
            spec.tag for spec in decorations)
        for cls, expected in ((u.PointLightComponent,lodge.LIGHTS),(u.ParticleSystemComponent,lodge.FLAMES)):
            effects=test.get_components_by_class(cls)
            assert len(effects)==len(expected) and all(not p.is_visible() for p in effects),cls
    finally:
        actors.destroy_actor(test)
    test=actor()
    try:
        walls=test.get_components_by_class(u.BoxComponent)
        gate=test.get_editor_property('RglVaultGateBody')
        assert gate in walls and len([part for part in walls if part!=gate])==4,len(walls)
        assert gate.get_unscaled_box_extent()==u.Vector(*BLOCK_HALF_EXTENT)
        stone=test.get_editor_property('RglVaultGateMesh')
        assert isinstance(stone,u.SkeletalMeshComponent) and not stone.is_visible()
        assert str(stone.get_collision_profile_name())=='NoCollision'
        assert all(str(box.get_collision_profile_name())=='NoCollision' for box in walls)
    finally:
        actors.destroy_actor(test)
    report['scripts'].append('four-inert-walls-closed-vault-gate-and-lodge-platform')

def verify_gate(sample):
    for tag in ('wrongGeneration','wrongRound','wrongMap','truncated','rgl'):
        t=actor()
        try:
            fill(sample,main_file,'main')
            fill(sample,rgl_file,tag)
            method(t,'ReadRoundPlan3744')
            assert t.get_editor_property('PlanReady'),tag
            method(t,'RglReadDeck3745')
            active=t.get_editor_property('RglActive3745')
            assert bool(active)==(tag=='rgl'),(tag,active)
            if active:
                assert t.get_editor_property('RglStage3745')==1
                assert t.get_editor_property('RglDeckDigest3745')==sample['deck']['deckDigest']
                assert len(t.get_editor_property('RglDeckRows3745'))==2226
        finally:
            actors.destroy_actor(t)
    t=actor()
    regular=actor(ordinary)
    try:
        fill(sample,main_file,'ordinary')
        method(t,'ReadRoundPlan3744')
        method(t,'RglReadDeck3745')
        assert not t.get_editor_property('RglActive3745')
        method(regular,'ReadRoundPlan3744')
        assert regular.get_editor_property('PlanReady')
    finally:
        actors.destroy_actor(regular)
        actors.destroy_actor(t)
    report['decks'].append({'generation':sample['identity']['generation'],'accepted':1,'rejected':5})

def verify_all_cards(sample):
    t=actor()
    thumbnails=thumbnail_index()
    bonuses=bonus_steps()
    acquired=[]
    budget=1
    view=None
    try:
        fill(sample,main_file,'main')
        fill(sample,rgl_file,'rgl')
        method(t,'ReadRoundPlan3744')
        method(t,'RglReadDeck3745')
        assert t.get_editor_property('RglActive3745')
        library=u.get_default_object(u.load_class(None,'/Script/UMG.WidgetBlueprintLibrary'))
        view=method(library,'Create',t,L.generated_class(widget),None)
        assert view
        assert view.get_editor_property('RglHoldCurtain') is False
        method(view,'SetHoldCurtain',True)
        assert view.get_editor_property('RglHoldCurtain') is True
        assert not view.get_editor_property('RglModalOpen')
        method(view,'HideChoices')
        assert view.get_editor_property('RglHoldCurtain') is True
        assert not view.get_editor_property('RglModalOpen')
        method(view,'SetHoldCurtain',False)
        assert view.get_editor_property('RglHoldCurtain') is False
        def shown(name):
            return str(view.get_editor_property(name).get_text())
        def visible(name):
            return view.get_editor_property(name).get_visibility()!=u.SlateVisibility.COLLAPSED
        def check_items(stage,used):
            for slot in (1,2,3):
                count=used[slot-1]
                card=stage['rerolls'][3*(count-1)+slot-1] if count else stage['rewards'][slot-1]
                assert shown(f'Title{slot}')==card['label'],(stage['index'],slot,count,shown(f'Title{slot}'))
                sections=card['detail'].split('　')
                assert len(sections) in (2,3),card
                quality,primary=sections[:2]
                secondary=sections[2] if len(sections)==3 else ''
                assert shown(f'Subtitle{slot}')==quality,(card,shown(f'Subtitle{slot}'))
                assert not visible(f'Detail{slot}'),(card,'duplicate caption')
                for key,expected,maximum in (('RewardBase',primary,6),('RewardAffixes',secondary,5)):
                    control=f'{key}{slot}'
                    assert shown(control)==expected,(card,control,shown(control),expected)
                    assert visible(control)==bool(expected),(card,control,visible(control))
                    assert len(expected.splitlines())<=maximum,(card,control)
                assert t.get_editor_property(f'RglRefreshUsed{slot}3745')==count
                assert visible(f'RerollPanel{slot}')
                assert visible(f'RerollReady{slot}')==(count<budget)
                assert visible(f'RerollUsed{slot}')==(count==budget)
        def add_claim(name):
            ids=t.get_editor_property('RglTraitIds3745')
            ids.append(name)
            acquired.append(name)
            assert list(t.get_editor_property('RglTraitIds3745'))==acquired
        method(t,'RglResolveThumb3745','foreign-room')
        assert not t.get_editor_property('RglThumb3745')
        for index,stage in enumerate(sample['deck']['stages'],1):
            # StartStage deliberately sees no controller in this editor world.
            # Exercise Draw separately with a real transient UMG instance.
            set_field(t,'RglStage3745',index)
            set_field(t,'RglView3745',None)
            method(t,'RglBeginStage3745')
            assert t.get_editor_property('RglPhase3745')==2,index
            assert t.get_editor_property('RglNonce3745')==stage['nonce']
            assert t.get_editor_property('RglStageTitle3745')==stage['title']
            assert bool(t.get_editor_property('RglBoss3745'))==(index==15)
            assert bool(t.get_editor_property('RglChoiceStage3745'))==(index in (5,10))
            assert t.get_editor_property('RglRefreshBudget3745')==budget
            set_field(t,'RglView3745',view)
            boss=False
            if index==15:
                assert len(stage['rooms'])==1 and t.get_editor_property('RglChoice3745')==1
                assert t.get_editor_property('RglRoomId3745')==stage['rooms'][0]['id']
                assert t.get_editor_property('RglChoiceLocked3745')
                prior=[shown(f'Title{slot}') for slot in (1,2,3)]
                method(t,'RglPrompt3745')
                method(t,'RglDraw3745')
                assert not t.get_editor_property('RglCardsOpen3745')
                assert not t.get_editor_property('RglInputActive')
                assert prior==[shown(f'Title{slot}') for slot in (1,2,3)]
                method(view,'ShowVictory')
                assert visible('VictoryPanel') and not visible('ChoicesPanel')
                assert not view.get_editor_property('RglModalOpen')
                assert view.get_editor_property('ExtractAllowed')
                assert not any(visible(f'Pick{slot}') for slot in (1,2,3))
                method(view,'ShowExtractConfirmation')
                assert visible('ConfirmPanel') and not visible('VictoryPanel')
                assert view.get_editor_property('RglModalOpen')
                method(view,'ShowVictory')
                assert visible('VictoryPanel') and not visible('ConfirmPanel')
                assert not view.get_editor_property('RglModalOpen')
                method(view,'HideChoices')
            else:
                method(t,'RglDraw3745')
                assert len(stage['rooms'])==3
                for slot,card in enumerate(stage['rooms'],1):
                    boss_card=stage['kind']=='choice' and slot==3
                    expected_title=('首领 · ' if boss_card else '')+card['label']
                    assert shown(f'Title{slot}')==expected_title,(index,slot,shown(f'Title{slot}'))
                    count=acquired.count(card['boon'])
                    points,unit,cap=bonuses[card['boon']]
                    assert count<cap
                    detail=card['boonText']+(f'\n选后累计 +{points*(count+1)}{unit}' if count else '')
                    if boss_card:
                        detail+='\n击败后每格刷新 +2'
                    assert shown(f'Detail{slot}')==detail,(card,detail,shown(f'Detail{slot}'))
                    for key in ('RewardBase','RewardAffixes'):
                        assert not visible(f'{key}{slot}') and not shown(f'{key}{slot}'),(card,key)
                    assert shown(f'Subtitle{slot}')==card['boonLabel']
                    assert not visible(f'RerollPanel{slot}')
                    assert t.get_editor_property(f'RglThumb{slot}3745')==thumbnails[card['id']]
                boss=stage['kind']=='choice' and (index==10 or not sample['identity']['generation']%2)
                chosen=stage['rooms'][2 if boss else (index-1)%3]
                add_claim(chosen['boon'])
                set_field(t,'RglRoomId3745',chosen['id'])
            if index<15:
                # Inject just the combat result, with no live game or input.
                # Run the saved Unlock / Choose / Refresh functions themselves.
                for field,data in [('RglPhase3745',4),('RglRoomState',6),('RglRoomReady',True),
                                   ('RglRoomToken',stage['nonce']),('RglCombatToken',stage['nonce']),
                                   ('RglBoss3745',boss),('RglCombatBossDead',boss),
                                   ('RglChoiceLocked3745',False),('RglCombatCleared',True),('RglCombatSealed',True)]:
                    set_field(t,field,data)
                if boss:
                    budget+=2
                method(t,'RglUnlock3745')
                assert t.get_editor_property('RglPhase3745')==5
                assert t.get_editor_property('RglRefreshBudget3745')==budget
                assert visible('CompactPanel') and not visible('ChoicesPanel')
                assert t.get_editor_property('RglInputCompact')
                set_field(t,'RglInputCompact',False)
                method(t,'RglChoose3745')
                assert not visible('CompactPanel') and visible('ChoicesPanel')
                used=[0,0,0]
                check_items(stage,used)
                for slot in (1,3,*([1]*budget),2):
                    set_field(t,'RglInputChoice',6+slot)
                    method(t,'RglChoose3745')
                    assert not t.get_editor_property('RglInputChoice')
                    used[slot-1]=min(used[slot-1]+1,budget)
                    check_items(stage,used)
                    assert t.get_editor_property('RglPhase3745')==5
                method(t,'RglDismiss3745')
                assert not t.get_editor_property('RglInputActive')
            report['widgets'].append({'generation':sample['identity']['generation'],'index':index,
                'rooms':len(stage['rooms']),'roomChoices':0 if index==15 else 3,
                'rewards':len(stage['rewards']),'rerolls':len(stage['rerolls']),'acquiredTraits':len(acquired),
                'refreshBudget':budget,'nativePreviewPaths':0 if index==15 else 3})
        t.get_editor_property('RglTraitIds3745').clear()
        assert not list(t.get_editor_property('RglTraitIds3745'))
        method(t,'RglStop3745')
        assert not t.get_editor_property('RglActive3745')
        assert not t.get_editor_property('RglView3745')
        assert not t.get_editor_property('RglInputActive')
        fn=slots/('DNDRglHistory3745_'+sample['identity']['matchKey']+'.sav')
        assert fn.read_bytes()[:4]==b'GVAS'
        (W/('rgl-stage-history-'+str(sample['identity']['generation'])+'.sav')).write_bytes(fn.read_bytes())
    finally:
        if view:
            view.remove_from_parent()
        actors.destroy_actor(t)

def check(label,task):
    try:
        task()
        report['scripts'].append(label)
        u.log('RGL verification passed '+label)
    except Exception:
        report['errors'].append({'task':label,'error':traceback.format_exc()})
        u.log_error('RGL verification failed '+label+'\n'+traceback.format_exc())

def verify_market():
    """Real, transient UMG instance and manager bytecode. No connected inventory."""
    context=actor()
    try:
        library=u.get_default_object(u.load_class(None,'/Script/UMG.WidgetBlueprintLibrary'))
        ledger=method(library,'Create',context,L.generated_class(market_widget),None)
        assert ledger and not ledger.get_editor_property('is_focusable')
        set_field(context,'RglMarketWidget3745',ledger)
        # Skip the lobby decoration loads in the isolated editor project.
        set_field(ledger,'RglMarketArtReady',True)
        icon='/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture'
        assert u.load_asset(icon),icon
        keys=('Uids','Deals','Prices','Tiles','Left','Top','Right','Bottom')
        def column(key):
            return context.get_editor_property('RglSale'+key+'3745')
        def seed(rectangles):
            rows=[]
            for i,(cell,w,h,qty) in enumerate(rectangles):
                x,y=cell%10,cell//10
                price=10+i
                uid=str(18446744073709551431+i)
                line=f'{price} 金币    护手 {i} ×{qty}'
                tile=f'{cell}|{w}|{h}|{1+i%8}|{icon}|{qty}|{line}'
                row=(uid,'invalid-'+uid,price,tile,x,y,x+w,y+h)
                rows.append(row)
                for key,value in zip(keys,row):
                    column(key).append(value)
            return rows
        def action(code):
            set_field(context,'RglMarketAction3745',code)
            method(context,'RglMarketHandle3745')
        def label(name):
            return str(ledger.get_editor_property('Market'+name).get_text())
        def sell_visible(yes):
            sheet=ledger.get_editor_property('SellSheet')
            assert sheet.get_visibility()==(u.SlateVisibility.SELF_HIT_TEST_INVISIBLE if yes else u.SlateVisibility.COLLAPSED)
            assert ledger.get_editor_property('RglMarketSelling')==yes
            for name,active in [('SellTabActive',yes),('BuyTabActive',not yes)]:
                expected=u.SlateVisibility.HIT_TEST_INVISIBLE if active else u.SlateVisibility.COLLAPSED
                assert ledger.get_editor_property(name).get_visibility()==expected,name
        def verify_rows(rows):
            for i,key in enumerate(keys):
                assert list(column(key))==[row[i] for row in rows],key
            assert list(ledger.get_editor_property('RglMarketTiles'))==[row[3] for row in rows]
            total=sum(row[2] for row in rows)
            assert context.get_editor_property('RglSaleTotal3745')==total,total
            if not ledger.get_editor_property('RglMarketSelling'):
                return
            assert label('Total')==f'{total} 金币',label('Total')
            for i in range(60):
                tile=ledger.get_editor_property(f'SaleTile{i}')
                if i>=len(rows):
                    assert tile.get_visibility()==u.SlateVisibility.COLLAPSED,i
                    continue
                assert tile.get_visibility()==u.SlateVisibility.SELF_HIT_TEST_INVISIBLE,i
                _,_,_,data,x,y,right,bottom=rows[i]
                pos,size=tile.slot.get_position(),tile.slot.get_size()
                assert (pos.x,pos.y)==(60*x+1,60*y+1),(i,pos)
                assert (size.x,size.y)==(60*(right-x)-2,60*(bottom-y)-2),(i,size)
                qty,line=data.split('|')[-2:]
                count=ledger.get_editor_property(f'SaleCount{i}')
                assert str(count.get_text())==('' if qty=='1' else qty),(i,count.get_text())
                assert ledger.get_editor_property(f'SaleIcon{i}').get_visibility()==u.SlateVisibility.HIT_TEST_INVISIBLE,i
                button=ledger.get_editor_property(f'Remove{i+1}')
                assert str(button.get_editor_property('tool_tip_text'))==line,(i,line)
        action(1)
        sell_visible(False)
        action(2)
        sell_visible(True)
        grid=ledger.get_editor_property('SaleGrid').slot.get_size()
        assert (grid.x,grid.y)==(600,360),grid
        verify_rows([])
        action(3)
        assert '重新拖入' in label('Hint'),label('Hint')
        action(4)
        assert '请先' in label('Hint'),label('Hint')
        # An empty origin refreshes the seeded quotes without inventory I/O.
        rows=seed([(0,2,3,1),(8,2,2,4),(37,3,3,12)])
        action(3)
        verify_rows(rows)
        action(12)
        verify_rows([rows[0],rows[2]])
        action(5)
        verify_rows([])
        rows=seed((i,1,1,1) for i in range(60))
        action(3)
        assert '连续空间' in label('Hint'),label('Hint')
        verify_rows(rows)
        action(70)
        verify_rows(rows[:-1])
        action(1)
        sell_visible(False)
        verify_rows([])
        action(2)
        sell_visible(True)
        verify_rows([])
        action(0)
        sell_visible(False)
    finally:
        actors.destroy_actor(context)

def ui_only():
    context=actor()
    try:
        verify_widget(context,widget)
        from arena import tier_widget
        report['difficulty']=tier_widget.verify(context)
    finally:
        actors.destroy_actor(context)

def verify_room_map():
    from ue_minimap.asset import ROOM_SIDE, OVERVIEW_TILE_FRACTION
    from ue_minimap.adapter import thumbnail_index as room_index
    assert ROOM_SIDE==json.loads((D/'framework/core/grid.json').read_text(encoding='utf8'))['cellCm']
    assert len(room_index())==40
    context=actor()
    view=None
    try:
        library=u.get_default_object(u.load_class(None,'/Script/UMG.WidgetBlueprintLibrary'))
        view=method(library,'Create',context,L.generated_class(single_map),None)
        assert view
        tile=view.get_editor_property('RoomTile')
        pointer=view.get_editor_property('PlayerPointer')
        assert tile and pointer
        origin=u.Vector(6400,-9600,0)
        stock=u.load_asset('/Engine/EngineResources/DefaultTexture.DefaultTexture')
        assert stock
        hidden=u.SlateVisibility.COLLAPSED
        def close(a,b):
            assert abs(a-b)<0.01,(a,b)
        def translation(control,x,y):
            xy=control.get_editor_property('RenderTransform').translation
            close(xy.x,x)
            close(xy.y,y)
        projections=0
        samples=((0,0,True),(800,-400,True),(-1600,-1600,True),
                 (1599,-1599,True),(1599,1599,True),(-1599,1599,True),
                 (1600,0,False),(0,1601,False))
        for mini,extent in ((True,(446,446)),(True,(384,512)),(False,(384,512))):
            method(view,'ConfigureRglRoomMap',stock,origin,'room test',mini)
            assert view.get_editor_property('AtlasReady')
            assert view.get_editor_property('IsMiniMap')==mini
            # Editor textures stand in for content supplied only by the game.
            set_field(view,'PointerReady',True)
            width,height=extent if mini else (min(extent)*OVERVIEW_TILE_FRACTION,)*2
            for dx,dy,inside in samples:
                method(view,'SetCryptMapLocation',u.Vector(origin.x+dx,origin.y+dy,15),u.Vector2D(*extent))
                close(tile.slot.get_size().x,width)
                close(tile.slot.get_size().y,height)
                assert tile.get_visibility()!=hidden
                assert (pointer.get_visibility()!=hidden)==inside,(dx,dy,pointer.get_visibility())
                translation(tile,0,0)
                translation(pointer,dy*width/ROOM_SIDE,-dx*height/ROOM_SIDE)
                xy=pointer.get_editor_property('RenderTransform').translation
                close(origin.x-xy.y*ROOM_SIDE/height,origin.x+dx)
                close(origin.y+xy.x*ROOM_SIDE/width,origin.y+dy)
                projections+=1
            method(view,'SetCryptMapHeading',47.5)
            close(pointer.get_editor_property('RenderTransform').angle,47.5)
            method(view,'SetCryptMapLocation',origin,u.Vector2D(0,50))
            assert tile.get_visibility()==hidden and pointer.get_visibility()==hidden
            method(view,'ConfigureRglRoomMap',None,origin,'missing',mini)
            assert not view.get_editor_property('AtlasReady')
            assert tile.get_visibility()==hidden and pointer.get_visibility()==hidden
        report['map']={'images':len(room_index()),'projections':projections,'editorStandInTexture':True}
    finally:
        if view:
            view.remove_from_parent()
        actors.destroy_actor(context)

try:
    check('signatures',verify_signatures)
    check('platform',verify_hold)
    check('input',lambda:verify_input(actors))
    check('widget',ui_only)
    check('merchant-ledger',verify_market)
    check('single-room-map',verify_room_map)
    for sample in fixtures:
        check('gate-'+str(sample['identity']['generation']),lambda:verify_gate(sample))
        check('cards-'+str(sample['identity']['generation']),lambda:verify_all_cards(sample))
        check('exit-receipts-'+str(sample['identity']['generation']),lambda:verify_exit_receipts(sample))
finally:
    for f in test_files:
        if f.is_file():
            f.unlink()
    (W/'rgl-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
assert not report['errors'],[row['task'] for row in report['errors']]
assert len(report['widgets'])==30
assert sum(r['roomChoices']+r['rewards']+r['rerolls'] for r in report['widgets'])==2*14*(3+18)
u.log('RGL read back 30 stage states, four optional boss offers, two final rooms and plan identity gates')
