"""Connect the authored Dominion portal to the shared local escape consumer."""
from inferno_reward_scene import ROOM

ACTOR = "/Game/DungeonCrawler/Props/Common/EndlessPortal/BP_EndlessPortalEscape.BP_EndlessPortalEscape_C"


def install(source):
    def before(anchor, block):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, block + "\n" + anchor)

    before('    "BossSubject3745":L.get_object_reference_type(u.Actor),', '''
    "TreasureExitClass3745":L.get_class_reference_type(u.Actor),
    "TreasureExitGate3745":L.get_object_reference_type(u.Actor),
    "TreasureExitOpened3745":L.get_basic_type_by_name("bool"),
    "TreasureExitTouch3745":L.get_basic_type_by_name("bool"),
    "TreasureExitAccepted3745":L.get_basic_type_by_name("bool"),''')
    before('L.add_function_graph(bp, "ObserveActorIdentity3744")', '''
L.add_function_graph(bp,"FindTreasureExit3745")
L.add_function_graph(bp,"CheckTreasureExit3745")''')
    before('boss_reset=store(boss_reset,"BossDefeated3745","false")', '''
boss_reset=reset_ref(boss_reset,"TreasureExitGate3745")
boss_reset=store(boss_reset,"TreasureExitAccepted3745","false")''')
    before('source=store(source,"PlanStreaming","false")',
           'source=reset_ref(source,"TreasureExitGate3745")')
    # ScanBossDoors runs near the defeated boss. Never enumerate actors on tick.
    before('cached,load=branch(scene_check,value("KismetSystemLibrary","IsValidClass",Class=get("BossDoorBase3745")))',
           'scene_check=after(scene_check,call(manager_class,"FindTreasureExit3745"))')
    # The common attempt owner must still arm, time out and dispose of its helper
    # on a terminal floor without any fixed stairs. Do not inherit the stair timer.
    before('contact = stair_gate(contact, get("CryptStairOpeningRequested"))',
           'contact=after(contact,call(manager_class,"CheckTreasureExit3745"))')
    before('accepted = stair_path(accepted, "CryptStairHelperAccepted", helper)', '''
vault_success,ordinary_success=branch(accepted,equal(get("CryptStair"),get("TreasureExitGate3745")))
vault_success,_=branch(vault_success,valid(get("TreasureExitGate3745")))
vault_success=store(vault_success,"TreasureExitAccepted3745","true")
accepted=join(ordinary_success,stair_path(vault_success,"TreasureExitAccepted3745",get("TreasureExitGate3745")))''')
    before('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
           f'vault_room,vault_class={ROOM!r},{ACTOR!r}\n' + _BODY)
    return source


_BODY = '''
def treasure_scope():
    eligible,_=branch(entry(),phase(6))
    for flag in ("InfernoActive3745","PlanReady","PlanStreaming","BossDefeated3745"):
        eligible,_=branch(eligible,get(flag))
    for flag in ("EndingRound3744","TreasureExitAccepted3745"):
        _,eligible=branch(eligible,get(flag))
    eligible,_=branch(eligible,value("Actor","HasAuthority"))
    eligible,_=branch(eligible,plan_eq("ActivePlanDigest",get("PlanDigest")))
    eligible,_=branch(eligible,plan_eq("BossRoom3745",vault_room))
    eligible,_=branch(eligible,plan_eq("BossLowerD3745",vault_room))
    _,eligible=branch(eligible,plan_eq("PlanMatch",""))
    eligible,_=branch(eligible,plan_eq("BossKey3745",value("KismetStringLibrary","Concat_StrStr",
        A=get("PlanMatch"),B=vault_room)))
    eligible,_=branch(eligible,size_is(get("CryptLayerHandles"),100))
    eligible,_=branch(eligible,plan_between(get("BossLowerIndex3745"),"0","24"))
    index=crypt_bool("Add_IntInt",A=crypt_bool("Multiply_IntInt",A=get("BossLowerIndex3745"),B="4"),B="1")
    stream=read_item("CryptLayerHandles",index)
    eligible,_=branch(eligible,valid(stream))
    eligible,_=branch(eligible,value("LevelStreaming","IsLevelVisible",self=stream))
    _,eligible=branch(eligible,value("LevelStreaming","GetIsRequestingUnloadAndRemoval",self=stream))
    level=value("LevelStreaming","GetLoadedLevel",self=stream)
    eligible,_=branch(eligible,valid(level))
    return eligible,level


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FindTreasureExit3745")
seek,level=treasure_scope()
bound,absent=branch(seek,valid(get("TreasureExitGate3745")))
_,replaced=branch(bound,equal(crypt_current_level(get("TreasureExitGate3745")),level))
seek=reset_ref(join(absent,replaced),"TreasureExitGate3745")
cached,load=branch(seek,value("KismetSystemLibrary","IsValidClass",Class=get("TreasureExitClass3745")))
path=value("KismetSystemLibrary","MakeSoftClassPath",PathString=vault_class)
resolve=call("KismetSystemLibrary","LoadClassAsset_Blocking",AssetClass=value(
    "KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",SoftClassPath=path))
load,_=branch(after(load,resolve),value("KismetSystemLibrary","IsValidClass",Class=(resolve,"ReturnValue")))
load=after(load,call("KismetSystemLibrary","SetClassPropertyByName",Object=current_manager(),
    PropertyName="TreasureExitClass3745",Value=(resolve,"ReturnValue")))
scan=call("GameplayStatics","GetAllActorsOfClass",ActorClass=get("TreasureExitClass3745"))
gates=foreach(after(join(cached,load),scan),(scan,"OutActors"))
placed=gates,"Array Element"
found,_=branch((gates,"LoopBody"),valid(placed))
found,_=branch(found,equal(crypt_current_level(placed),level))
found,_=branch(found,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(placed)),B=vault_class))
found=store(found,"TreasureExitGate3745",placed)
found=store(found,"TreasureExitOpened3745","false")
found=store(found,"TreasureExitTouch3745","false")
floor1_save(stair_path(found,"TreasureExitPlaced3745",placed))


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CheckTreasureExit3745")
touch,level=treasure_scope()
vault=get("TreasureExitGate3745")
touch,_=branch(touch,valid(vault))
touch,_=branch(touch,equal(crypt_current_level(vault),level))
touch,_=branch(touch,value("Actor","HasAuthority",self=vault))
volume=value("Actor","GetComponentByClass",self=vault,ComponentClass="/Script/Engine.BoxComponent")
touch,_=branch(touch,valid(volume))
touch,_=branch(touch,component_is_box(volume))
# BP_EndlessPortalEscape.OnOpen changes its own Box from NoCollision to
# Aura on authority. Neither a boss kill nor proximity authorizes extraction.
profile=value("PrimitiveComponent","GetCollisionProfileName",self=volume)
touch,_=branch(touch,crypt_bool("EqualEqual_NameName",A=profile,B="Aura"))
touch,_=branch(touch,value("PrimitiveComponent","K2_IsQueryCollisionEnabled",self=volume))
known,first=branch(touch,get("TreasureExitOpened3745"))
first=store(first,"TreasureExitOpened3745","true")
first=stair_path(first,"TreasureExitOpened3745",vault)
touch=join(known,*floor1_save(first))
touch,local=crypt_stair_player(touch)
touch,_=branch(touch,equal(local,get("RoundPawn3744")))
touch,_=branch(touch,equal(get("OriginalController"),get("RoundController3744")))
touch,left=branch(touch,value("PrimitiveComponent","IsOverlappingActor",self=volume,Other=local))
release,_=branch(left,get("TreasureExitTouch3745"))
store(release,"TreasureExitTouch3745","false")
_,touch=branch(touch,get("TreasureExitTouch3745"))
_,touch=branch(touch,get("CryptStairActivationPending"))
_,touch=branch(touch,valid(get("CryptStairHelper")))
touch=store(touch,"TreasureExitTouch3745","true")
touch=stair_path(touch,"TreasureExitContact3745",vault)
touch=store(store(touch,"CryptStair",vault),"CryptStairBox",volume)
after(touch,call(manager_class,"CreateCryptStairExit"))
'''


def verify_treasure_exit(read, literals, connected):
    scan = read("FindTreasureExit3745")
    touch = read("CheckTreasureExit3745")
    assert ACTOR in literals(scan, "PathString") and ACTOR in literals(scan, "B")
    assert ROOM in literals(scan, "B") and ROOM in literals(touch, "B")
    assert {"Box", "Aura"} <= set(literals(touch, "B"))
    assert connected(touch, "Other") and connected(touch, "CryptStairBox")
    assert connected(touch, "CryptStair") and connected(scan, "TreasureExitGate3745")
    assert "true" in [v.lower() for v in literals(read("UpdateCryptStairExitAttempt"), "TreasureExitAccepted3745")]
    assert not literals(touch, "SpawnTransform") and not literals(touch, "InCollisionProfileName")
