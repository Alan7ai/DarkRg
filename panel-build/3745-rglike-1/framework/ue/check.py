"""Reopen the generated asset in a separate commandlet and inspect its actual pins."""
import unreal as u
L=u.BlueprintEditorLibrary
manager=u.load_asset('/Game/DNDLocal/LowerFloor/BP_DNDTransit3723')
assert manager and L.compile_blueprint(manager)
def read(name):
    g=u.BlueprintGraphEditor.get_graph_editor_by_name(manager,name)
    assert g and not g.list_nodes_with_errors(),name
    return [{str(p.get_pin_name()):p for p in L.list_input_pins(n)} for n in g.list_all_nodes()]
def literals(nodes,pin):
    return [str(n[pin].get_pin_value()) for n in nodes if pin in n]
def connected(nodes,pin):
    return any(n[pin].list_connected_pins() for n in nodes if pin in n)

start=read('StartCryptTransitCourier')
end=read('TickCryptTransitCourier')
journal=read('RecordCourierJournal')
assert 'room-arrive' in literals(start,'Stage')
assert 'room-expired' in literals(end,'Stage')
assert connected(journal,'SlotName')
assert 'DNDCourierJournal3744Visit2' in literals(start,'RoomJournalSlot')
assert '16' in literals(end,'Phase')
captions=literals(end,'Caption')
u.log('3744 visit status labels '+ascii(captions))
assert all(any(label in text for text in captions) for label in ('正在封单','封单未确认','已封单')),ascii(captions)
next_floor=literals(read('ShowNextFloor3745'),'Caption')
assert all(any(label in text for text in next_floor) for label in ('正在进入第二层','正在进入第三层')),ascii(next_floor)
u.log('3745 shared next-floor captions '+ascii(next_floor))
panel=read('FindNativeCourierPanel')
assert 'room-open' not in literals(read('OpenOrdinaryCourierLoot'),'Stage')
assert literals(panel,'Stage').count('room-open')==1 and connected(panel,'OpenedCourier')
assert 'recording-open' in literals(panel,'VisitPanelStage3744')
u.log('3745 verified F attempt is separate from receiver-bound open and durable journal')
assert 'VisitReceiverProbe3744' in literals(panel,'PropertyName')
assert {'prior-visit-inventory','reopen-inventory-changed','inventory-not-mounted'} <= set(literals(panel,'VisitPanelStage3744'))
assert not any('CryptCourierProbeReceiver' in str(s) for s in literals(panel,'PropertyName'))
assert literals(panel,'VisitPanelStage3744').count('activating-page')==1
lifecycle=read('CompleteCourierInteraction3745')
assert connected(lifecycle,'AbilitySpecHandle') and connected(lifecycle,'ClosingCourierAbility3745')
assert 'true' in [v.lower() for v in literals(lifecycle,'ClosingCourierAmbiguous3745')]
assert connected(lifecycle,'EffectContext') and connected(lifecycle,'Hit')
u.log('3745 verified visit activation guard, ability selection and context hit checks')
assert 'shield_l' in literals(read('ObserveNearbyGear3744'),'InSocketName')
assert 'shield_l' in literals(read('CheckOwnedGear3744'),'InSocketName')
restore=read('TryRestoreOwnedGear3744')
assert 'shield_l' in literals(restore,'SocketName')
assert connected(restore,'Parent') and not literals(restore,'SpawnTransform')
equipped=read('InspectEquippedGear3744')
assert 'shield_l' in literals(read('RefreshActiveGear3745'),'B')
assert connected(equipped,'ActiveUse') and connected(equipped,'VisibleBody') and connected(equipped,'VisibleMesh')
assert any('BP_SkeletonGuardmanShield' in text for text in literals(equipped,'B'))
reveal=read('RevealEquippedGear3744')
assert [v.lower() for v in literals(reveal,'bNewHidden')]==['false']
spawn_check=read('CheckSpawnGuardShield3745')
spawn_queue=read('QueueSpawnGuardShield3745')
spawn_poll=read('PollSpawnGuardShields3745')
assert 'shield_l' in literals(spawn_check,'InSocketName') and connected(spawn_check,'Item')
assert [x.lower() for x in literals(spawn_check,'SpawnWindow')]==['true']
assert connected(read('CheckOwnedGear3744'),'SpawnWindow')
assert [x.lower() for x in literals(spawn_check,'NewHidden')]==['false']
assert [x.lower() for x in literals(spawn_check,'bNewVisibility')]==['true']
assert connected(spawn_queue,'Subject') and connected(spawn_poll,'Subject')
for graph in (spawn_queue,spawn_poll):
    assert literals(graph,'FunctionName').count('PollSpawnGuardShields3745')==1
    assert [v.lower() for v in literals(graph,'bLooping')]==['false']
assert any(float(v)==3 for v in literals(spawn_queue,'B') if v.replace('.','').isdigit())
u.log('3744 verified shared inventory receiver, visit isolation, closing status and equipment socket')
assert not literals(end,'LevelName')
assert any(float(v)==30 for v in literals(start,'B') if v.replace('.','').isdigit())
assert '/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Inferno_DownRooms' in literals(read('EnterCryptTransit'),'LevelName')
for name in ('CheckCryptTransitLanding','UpdateCryptPortals','UpdateCryptStairs','RefreshNativeCourierPanel',
             'CloseNativeCourierPanel','ReleaseCryptNeighbors','ShowRoomTime','UpdateCryptMaps'):
    assert read(name),name
u.log('3744 timed room graph validation passed')

import base64
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from map_check import verify_maps
from range_check import verify_range
from dev_gas_check import verify_immunity
from dev_widget_check import verify_widget
from dev_key_check import verify_keys
from inferno_door_check import verify_floor_connectors
from crypt_stair_check import verify_crypt_stairs
from boss_reward_check import verify_boss_rewards
from inferno_reward_scene import verify_inferno_scene
from treasure_exit import verify_treasure_exit
from treasure_hoard import verify_treasure_hoard
from whirlwind import verify_whirlwind
from crypt_boss_check import verify_crypt_boss
project=Path(__file__).resolve().parents[2]/'research/lower-floor-3744'
scratch=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
assert project.resolve() in scratch.parents, scratch
slot=scratch/'SaveGames/DNDRoundPlan3744.sav'
assert not slot.exists(),slot
slot.parent.mkdir(parents=True,exist_ok=True)
data=json.loads((project/'Saved/Package3744/plan-fixtures.json').read_text(encoding='utf-8'))
fixtures=data['fixtures']
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
probe=actors.spawn_actor_from_class(manager.generated_class(),u.Vector(0,0,0),transient=True)
assert probe
def prop(name):
    return probe.get_editor_property('Plan'+name)
try:
    assert set(literals(read('PollDevTools3745'),'Key')) == {'Home'}
    assert 'PollDevTools3745' in literals(read('StopDevTools3745'),'FunctionName')
    assert read('RefreshDevTools3745') and read('SetDevImmunity3745')
    verify_widget(probe)
    verify_immunity(probe,actors)
    verify_keys(probe,actors)
    verify_floor_connectors(probe,actors,read,literals)
    verify_crypt_stairs(probe,actors,read,literals)
    verify_boss_rewards(probe,actors,read,literals)
    verify_inferno_scene(probe,actors,read,literals)
    verify_treasure_exit(read,literals,connected)
    u.log('3745 verified the Inferno reward portal scope, native overlap and shared extraction lock')
    verify_treasure_hoard(probe,actors,read,literals)
    verify_whirlwind(read,literals,connected)
    verify_crypt_boss(probe,actors,read,literals)
    # Exercise the authored hidden flag on separate, transient engine actors.
    # This directly catches a getter bound to self instead of the supplied item.
    pieces=[]
    try:
        for index in range(3):
            piece=actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(index*50,0,0),transient=True)
            pieces.append(piece)
            piece.get_editor_property("static_mesh_component").set_mobility(u.ComponentMobility.MOVABLE)
        subject,item,other=pieces
        def attach(parent,socket):
            rule=u.AttachmentRule.KEEP_WORLD
            item.attach_to_actor(parent,socket,rule,rule,rule,False)
            assert item.get_attach_parent_actor()==parent and str(item.get_attach_parent_socket_name())==socket
        def display(active=True,body=True,mesh=True):
            probe.call_method("RevealEquippedGear3744",(subject,item,active,body,mesh))
            return not item.get_editor_property("hidden")
        item.set_owner(subject)
        item.set_actor_hidden_in_game(True)
        assert not display()
        attach(other,"shield_l")
        assert not display()
        attach(subject,"hand_r")
        assert not display()
        attach(subject,"shield_l")
        item.set_owner(other)
        assert not display()
        item.set_owner(subject)
        subject.set_actor_hidden_in_game(True)
        assert not display()
        subject.set_actor_hidden_in_game(False)
        assert not display(active=False) and not display(body=False) and not display(mesh=False)
        assert display() and display()
        assert not subject.get_editor_property("hidden") and not other.get_editor_property("hidden")
        u.log('3744 UE checked mounted item actor visibility and rejected all eight invalid cases')
    finally:
        for obj in reversed(pieces):
            actors.destroy_actor(obj)
    count=0
    for fixture in fixtures:
        contents=fixture['events']
        slot.write_bytes(base64.b64decode(fixture['base64'],validate=True))
        probe.call_method('ReadRoundPlan3744',())
        assert prop('Ready'),slot
        assert [prop(key) for key in ('Match','Generation','Digest')]==contents[1:4]
        verify_range(actors,probe,contents)
        assert not prop('Hallway3744')
        spawn=prop('SpawnCell')
        assert 25<=spawn<=49 and contents[spawn+4].split('|')[15]!='-'
        reds=list(prop('RedNames'))
        for i,row in enumerate(contents[4:54]):
            probe.call_method('SelectPlanCell3744',(i,))
            assert prop('CellValid'),i
            actual=[str(prop(key)) for key in ('Instance','A','D','S','X','Y','Z','Yaw','Map','Color',
                    'Marker','MarkerLayer','Boss','Monster','Chest','Spawn','Down','Index','MarkerClass','SpawnLayer','Nav','Neighbors')]
            assert '|'.join(actual)==row,(actual,row)
            if i>=25:
                assert reds[prop('Index')]==(prop('Instance') if prop('Color')=='red' else '')
                loc=u.Vector(((i-25)%5-2)*3200,((i-25)//5-2)*3200,0)
                probe.call_method('ChooseCryptModules',(loc,))
                assert list(probe.get_editor_property('NearbyCryptModules'))==actual[21].split(',')
        for i in (-1,50):
            probe.call_method('SelectPlanCell3744',(i,))
            assert not prop('CellValid')
        assert prop('DoorCount')==int(contents[54])==len(contents)-55
        for i,row in enumerate(contents[55:]):
            probe.call_method('SelectPlanDoor3744',(i,))
            assert prop('DoorValid')
            actual=[str(prop(k)) for k in ('First','Second','FirstMarker','SecondMarker','DoorX','DoorY','DoorZ')]
            assert '|'.join(actual)==row,(actual,row)
            count+=1
        for i in (-1,len(contents)-55):
            probe.call_method('SelectPlanDoor3744',(i,))
            assert not prop('DoorValid')
        slot.unlink()
    assert sorted(x['yaw'] for x in data['hallwayFixtures'])==[0,90,180,270]
    for h in data['hallwayFixtures']:
        slot.write_bytes(base64.b64decode(h['base64'],validate=True))
        probe.call_method('ReadRoundPlan3744',())
        assert prop('Ready') and prop('Hallway3744')
        actual=prop('HallwayCenter3744')
        assert all(abs(v-w)<0.1 for v,w in zip((actual.x,actual.y,actual.z),h['center'])),(actual,h)
        slot.unlink()
    u.log('3744 UE verified all four rotations of the Hallways probe against streamed navigation endpoints')
    probe.call_method('ReadRoundPlan3744',())
    assert not prop('Hallway3744')
    assert not prop('Ready') and not prop('CellValid') and not prop('DoorValid') and prop('DoorCount')==0
    assert not list(prop('RoomOwners3744'))
    u.log('3744 UE verified room-aware 16m and 8m range decisions on both floors and reset')
    assert connected(read('RefreshPlanDoors3744'),'FirstMarker')
    assert connected(read('RefreshPlanDoors3744'),'PairUsesTwoConnectors')
    probes=[node for node in read('RefreshCryptNavigation') if 'FirstSample' in node]
    assert len(probes)==2
    for node in probes:
        assert all(node[pin].list_connected_pins() for pin in
                   ('DoorIndex','DoorLocation','FirstSample','SecondSample'))
    door_graph=read('OpenCryptDoorway')
    assert literals(door_graph,'InPrefix').count('WallFrame')==3
    assert literals(door_graph,'InPrefix').count('DoorFrame')==1
    assert 'CryptDoorAperturePending=' in literals(door_graph,'Prefix')
    collision_updates=[node for node in door_graph if 'NewType' in node]
    assert len(collision_updates)==1
    assert all('NoCollision' in str(node['NewType'].get_pin_value()) for node in collision_updates)
    ruins=read('RepairRuinsKeepSeam')
    assert connected(ruins,'First') and connected(ruins,'Second')
    assert connected(read('RepairRuinsSlot3744'),'RuinsRepairIndex')
    observer=read('ObserveActorIdentity3744')
    assert 'DNDActorIdentity3744' in literals(observer,'SlotName')
    assert set(literals(observer,'PathString'))=={'/Script/DungeonCrawler.'+name for name in
        ('DCTutorialDummyCharacterBase','DCTutorialDummyAIController')}
    assert 'ObserveActorIdentity3744' in literals(read('EventGraph'),'FunctionName')
    u.log('3744 verified independent Ruins slots, Crypt door frame checks and tutorial identity observer')
    # Exercise the actual slot graph after the outer scan's level checks.
    # Two doorways are within one scan. Alternate their order and miss one
    # observation, then add a third marker to simulate ambiguous geometry.
    seam_slot=slot.with_name('DNDRuinsKeepSeam3743.sav')
    assert not seam_slot.exists()
    markers=[]
    try:
        system=u.get_default_object(u.load_class(None,"/Script/Engine.KismetSystemLibrary"))
        for y in (-800,-800,800,800,-800):
            marker=actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(1600,y,0),transient=True)
            assert marker
            markers.append(marker)
        nearby=probe.get_editor_property('RuinsNearMarkers')
        for marker in markers[:4]:
            nearby.append(marker)
        assert len(probe.get_editor_property('RuinsNearMarkers'))==4
        for tick,pairs,counts in (
                (1,[(0,1),(2,3)],[1,1]),
                (2,[(3,2),(1,0)],[2,2]),
                (3,[(2,3)],[2,3]),
                (4,[(0,1)],[1,3]),
                (5,[(0,1),(3,2)],[1,1])):
            system.call_method('SetIntPropertyByName',(probe,'RuinsRepairScan',tick))
            if tick==5:
                nearby.append(markers[4])
            for a,b in pairs:
                probe.call_method('RepairRuinsSlot3744',(markers[a],markers[b]))
            actual=list(probe.get_editor_property('RuinsMissingConnectorScans'))
            assert actual==counts,(tick,actual,counts)
        assert len(probe.get_editor_property('RuinsRepairFirst'))==2
        assert list(probe.get_editor_property('RuinsRepairLastScan'))==[4,5]
        assert seam_slot.read_bytes()[:4]==b'GVAS'
        u.log('3744 UE exercised two Ruins doors with reversed order, interrupted waits and an ambiguous third marker')
    finally:
        for marker in markers:
            actors.destroy_actor(marker)
        if seam_slot.exists():seam_slot.unlink()
    u.log(f'3744 UE verified {count} paired doors across two Crypt plans')
    u.log('3744 verified 2 GVAS round plans with 100 cells, 2200 values and stale plan clearing')
    verify_maps(manager,probe,fixtures,data['infernoFixtures'])
    # The third floor uses the existing lower-floor indices, with the second
    # view bound to the same character's match, generation and plan digest.
    third=slot.with_name('DNDInfernoPlan3745.sav')
    assert not third.exists()
    from range_check import set_field
    try:
        for i,fixture in enumerate(data['infernoFixtures']):
            slot.write_bytes(base64.b64decode(fixture['crypt'],validate=True))
            probe.call_method('ReadRoundPlan3744',())
            assert prop('Ready') and prop('Digest')==fixture['events'][3]
            set_field(probe,'InfernoActive3745',True)
            third.write_bytes(base64.b64decode(data['infernoFixtures'][1-i]['base64'],validate=True))
            probe.call_method('ReadRoundPlan3744',())
            assert not prop('Ready') and prop('Digest')==fixture['events'][3]
            third.write_bytes(base64.b64decode(fixture['base64'],validate=True))
            probe.call_method('ReadRoundPlan3744',())
            assert prop('Ready') and not any(prop('RedNames'))
            assert 25<=prop('SpawnCell')<50
            for k,row in enumerate(fixture['events'][29:54],25):
                probe.call_method('SelectPlanCell3744',(k,))
                assert prop('CellValid') and prop('Instance')==row.split('|')[0]
                assert '/Inferno/' in prop('A') and prop('Monster')==3023 and prop('Chest')==3023
            for k,row in enumerate(fixture['events'][55:]):
                probe.call_method('SelectPlanDoor3744',(k,))
                assert prop('DoorValid') and prop('FirstMarker')==row.split('|')[2]
            set_field(probe,'InfernoActive3745',False)
        u.log('3745 UE verified two Inferno views, current match binding, 50 cells and every paired doorway')
    finally:
        set_field(probe,'InfernoActive3745',False)
        if third.exists():third.unlink()
        if slot.exists():slot.unlink()
    # Exercise the exact shipped record writer without a client or a death.
    event_graph=read('EventGraph')
    assert 'DCAttributeSet.Health' in literals(event_graph,'B')
    assert connected(event_graph,'HealthBefore') and connected(event_graph,'HealthAfter')
    lobby='/Game/DungeonCrawler/Maps/Lobby_P'
    assert lobby not in literals(event_graph,'LevelName')
    assert literals(event_graph,'FunctionName').count('WatchDeathFall3744')==2
    watch=read('WatchDeathFall3744')
    assert literals(watch,'LevelName')==[lobby]
    assert all(connected(watch,p) for p in ('Seconds','QuietSeconds','Playing','HasMoved','Replaced'))
    assert 'head' in literals(watch,'InSocketName')
    assert len(literals(watch,'bHoldWhenFinished'))==1
    assert 'DNDDeathView3744' in literals(read('RecordDeathView3744'),'SlotName')
    assert 'DNDDeath3744' in literals(read('RecordPlayerDeath3744'),'SlotName')
    # Invoke the shipping decision graph, without traveling or driving a player.
    for age,quiet,playing,moved,replaced,expected in (
        (0.,0.,False,False,False,'waiting'),
        (1.1,0.6,False,True,False,'waiting'),
        (1.6,0.1,False,True,False,'waiting'),
        (1.6,0.5,False,True,False,'settled'),
        (2.1,0.8,True,True,False,'waiting'),
        (2.3,0.8,False,True,False,'settled'),
        (1.8,1.0,False,False,False,'waiting'),
        (2.,1.0,False,False,False,'native-window'),
        (3.3,0.,True,True,False,'limit'),
        (0.4,0.,True,False,True,'respawn'),
    ):
        probe.call_method('SelectDeathExit3744',(age,quiet,playing,moved,replaced))
        reason=probe.get_editor_property('FallReason3744')
        assert reason==expected,(age,quiet,playing,moved,replaced,expected,reason)
    u.log('3744 UE tested 10 native death playback, settle, fade and travel decisions')
    death_slot=slot.with_name('DNDDeath3744.sav')
    view_slot=slot.with_name('DNDDeathView3744.sav')
    assert not death_slot.exists() and not view_slot.exists()
    try:
        for index,fixture in enumerate(fixtures):
            slot.write_bytes(base64.b64decode(fixture['base64']))
            probe.call_method('ReadRoundPlan3744',())
            for old,new in ((0.,0.),(10.,1.),(0.,30.)):
                probe.call_method('RecordPlayerDeath3744',(old,new))
                assert not death_slot.exists()
            probe.call_method('RecordPlayerDeath3744',(12.5,0.))
            payload=death_slot.read_bytes()
            assert payload.startswith(b'GVAS') and b'DND3744.Death.1' in payload
            for expected in fixture['events'][1:4]:
                assert expected.encode('ascii')+b'\0' in payload
            (project/f'Saved/Package3744/editor-death-{index}.sav').write_bytes(payload)
            probe.call_method('SelectDeathExit3744',(1.6,0.4,False,True,False))
            probe.call_method('RecordDeathView3744',())
            assert death_slot.read_bytes()==payload
            view=view_slot.read_bytes()
            assert b'DND3744.DeathView.1' in view and b'settled' in view
            (project/f'Saved/Package3744/editor-death-view-{index}.sav').write_bytes(view)
            view_slot.unlink()
            death_slot.unlink()
        u.log('3744 UE validated round-bound player death records and rejected nonlethal changes')
    finally:
        if death_slot.exists():death_slot.unlink()
        if view_slot.exists():view_slot.unlink()
        if slot.exists():slot.unlink()
    probe_slot=slot.with_name('DNDEditorSeal3744.sav')
    assert not probe_slot.exists()
    try:
        slot.write_bytes(base64.b64decode(fixtures[0]['base64']))
        probe.call_method('ReadRoundPlan3744',())
        system=u.get_default_object(u.load_class(None,"/Script/Engine.KismetSystemLibrary"))
        system.call_method("SetStringPropertyByName",(probe,'PlanVisitSeal',probe_slot.stem))
        assert prop('VisitSeal')==probe_slot.stem
        for expected in (1,2):
            system.call_method("SetStringPropertyByName",(probe,'PlanVisit',str(expected)))
            marker=slot.with_name(f"DNDOpen3744_{prop('Match')}_{expected}.sav")
            assert not marker.exists()
            try:
                probe.call_method("OpenVisit3744",())
                assert prop('VisitOpen')==marker.stem
                assert marker.read_bytes()[:4]==b'GVAS' and 4<=marker.stat().st_size<=1048576
                probe.call_method("CloseVisit3744",())
                assert not marker.exists() and slot.exists()
                u.log(f"3744 verified opening and closing visit {expected} in the editor")
            finally:
                if marker.exists():marker.unlink()
            for plan,visit in ((0,expected),(1,expected),(0,3-expected)):
                probe_slot.write_bytes(base64.b64decode(data['seals'][plan][visit-1]))
                probe.call_method('ReadRoomSeal3744',())
                assert prop('VisitSealed')==(not plan and visit==expected)
        probe_slot.unlink()
        probe.call_method('ReadRoomSeal3744',())
        assert not prop('VisitSealed')
        u.log('3744 UE accepted both matching visit receipts and rejected stale, absent and wrong-room receipts')
    finally:
        if probe_slot.exists():probe_slot.unlink()
    # Exercise the actual UE streaming function against the local nav level.
    # No shipped map geometry or AI is present in this authoring project.
    slot.write_bytes(base64.b64decode(data['stream'],validate=True))
    probe.call_method('ReadRoundPlan3744',())
    probe.call_method('BeginPlanStreaming3744',())
    assert prop('Streaming')
    for k in ('CryptOpenDoorways','CryptDoorKeepers','CryptDoorLevels','CryptDoorPeers','CryptDoorPathStatus'):
        assert len(probe.get_editor_property(k))==prop('DoorCount')
    def streams():
        array=probe.get_editor_property('CryptLayerHandles')
        return [stream for stream in array if stream is not None]
    probe.call_method('StreamPlanCell3744',(0,))
    assert not streams()
    probe.call_method('StreamPlanCell3744',(25,))
    first=streams()
    assert len(first)==3,first
    probe.call_method('StreamPlanCell3744',(26,))
    assert streams()==first
    digest=prop('Digest')
    probe.call_method('StreamPlanCell3744',(49,))
    both=streams()
    assert len(both)==6 and all(h in both for h in first)
    # A later plan on disk cannot replace a still open world. Revisit cells
    # in reverse order and confirm that UE reuses every handle by identity.
    slot.write_bytes(base64.b64decode(data['fixtures'][1]['base64'],validate=True))
    probe.call_method('ReadRoundPlan3744',())
    assert prop('Digest')==digest
    for cell in (49,26,25,49,25):
        probe.call_method('StreamPlanCell3744',(cell,))
        assert streams()==both
    probe.call_method('EndPlanStreaming3744',())
    assert not prop('Streaming') and not streams()
    assert not len(probe.get_editor_property('CryptOpenDoorways'))
    probe.call_method('StreamPlanCell3744',(25,))
    assert not streams()
    probe.call_method('ReadRoundPlan3744',())
    assert prop('Ready') and prop('Digest')!=digest
    u.log('3744 UE retained both rooms across revisits and deferred the next plan until release')
    u.log('3744 UE stream handles verified for A/D/S, multi-cell reuse and release request')
finally:
    actors.destroy_actor(probe)
    if slot.exists():slot.unlink()
