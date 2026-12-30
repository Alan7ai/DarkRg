"""Restore the original linked Hoard01_9 events for the two lower-floor vaults."""
from inferno_reward_scene import ROOM

CRYPT_ROOM = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Center/DarkRitualRoom_01/Crypt_DarkRitualRoom_01_HR_D"
HOARD = "/Game/DungeonCrawler/Props/Common/Hoard/BP_Hoard01_N.BP_Hoard01_N_C"


def install(source):
    def insert(anchor, block):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError("Expected one hoard insertion point " + anchor)
        source = source.replace(anchor, block + "\n" + anchor)

    insert('    "IdentityPawnClass3744": L.get_class_reference_type(u.Actor),', '''
    "HoardClass3745":L.get_class_reference_type(u.Actor),
    "HoardFound3745":L.get_object_reference_type(u.Actor),
    "HoardLocked3745":L.get_object_reference_type(u.Actor),
    "HoardAbility3745":L.get_object_reference_type(u.AbilitySystemComponent),
    "HoardCount3745":L.get_basic_type_by_name("int"),
    "HoardTries3745":L.get_basic_type_by_name("int"),
    "HoardConsumed3745":L.get_basic_type_by_name("bool"),
    "HoardObservedOff3745":L.get_basic_type_by_name("bool"),
    "HoardHasOn3745":L.get_basic_type_by_name("bool"),
    "HoardHasOff3745":L.get_basic_type_by_name("bool"),
    "HoardNext3745":L.get_basic_type_by_name("real"),
    "HoardDoorBusy3745":L.get_basic_type_by_name("bool"),''')
    insert('L.add_function_graph(bp, "ObserveActorIdentity3744")', '''
L.add_function_graph(bp,"ObserveDominionHoard3745")
hoard_fn=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveDominionHoard3745")
hoard_fn.add_graph_input_parameter("Door",L.get_object_reference_type(u.Actor))
L.add_function_graph(bp,"NoteDominionHoard3745")
hoard_fn=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"NoteDominionHoard3745")
hoard_fn.add_graph_input_parameter("Stage",L.get_basic_type_by_name("string"))''')
    insert('boss_reset=store(boss_reset,"BossDefeated3745","false")', '''
for field in ("HoardLocked3745","HoardFound3745","HoardAbility3745"):
    boss_reset=reset_ref(boss_reset,field)
for field in ("HoardTries3745","HoardNext3745"):
    boss_reset=store(boss_reset,field,"0")
boss_reset=store(boss_reset,"HoardObservedOff3745","false")
boss_reset=store(boss_reset,"HoardConsumed3745","false")''')
    insert('boss_note(unbound,"observed-alive",subject)', '''
unbound=after(unbound,call(manager_class,"ObserveDominionHoard3745"))''')
    death = 'bound,_=branch(bound,boss_tag(component,"Mode.Death"))'
    assert source.count(death) == 1
    source = source.replace(death, '''
bound,alive=branch(bound,boss_tag(component,"Mode.Death"))
after(alive,call(manager_class,"ObserveDominionHoard3745"))''')
    # Continue watching for native activation after death. Only the validated
    # door scan passes an actor, and only after the original door has opened.
    insert('boss_known,boss_seek=branch(boss_watch,valid(get("BossSubject3745")))', '''
boss_done=after(boss_done,call(manager_class,"ObserveDominionHoard3745"))''')
    insert('native,grant=branch(grant,boss_tag(gate_asc,"State.Special.BossKilled"))', '''
opened,closed=branch(grant,boss_tag(gate_asc,"State.Interactable.Open"))
opened=after(opened,call(manager_class,"ObserveDominionHoard3745",Door=gate))
grant=join(opened,closed)''')
    insert('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
           f"hoard_room,hoard_crypt,hoard_path={ROOM!r},{CRYPT_ROOM!r},{HOARD!r}\n" + _BODY)
    return source


_BODY = '''
def hoard_note(edge,stage):
    return after(edge,call(manager_class,"NoteDominionHoard3745",Stage=stage))

def hoard_free(edge):
    for ref in ("HoardLocked3745","HoardFound3745","HoardAbility3745"):
        edge=reset_ref(edge,ref)
    return edge

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"NoteDominionHoard3745")
record,_=branch(entry(),valid(get("IdentityRecord3744")))
record,_=branch(record,plan_eq("IdentityMatch3744",get("PlanMatch")))
seen=get("HoardFound3745")
seen_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=seen)
fields=identity_common()+(("stage",(entry()[0],"Stage")),("room",get("BossRoom3745")),
    ("origin",hallway_text("vector",get("BossOrigin3745"))),
    ("count",identity_int(get("HoardCount3745"))))
detail,unknown=branch(record,valid(seen))
detail,no_asc=branch(detail,valid(seen_asc))
identity_record(join(unknown,no_asc),"TreasureHoard3745",fields)
# Only inspect the two native grants for the few transition records.
for flag in ("HoardHasOn3745","HoardHasOff3745"):
    detail=store(detail,flag,"false")
handles=call(boss_asc,"GetAllAbilities",self=seen_asc)
abilities=foreach(after(detail,handles),(handles,"OutAbilityHandles"))
spec=call(boss_gas,"GetGameplayAbilityFromSpecHandle",AbilitySystem=seen_asc,
    AbilitySpecHandle=(abilities,"Array Element"))
ability=spec,"ReturnValue"
check,_=branch((abilities,"LoopBody"),valid(ability))
for name,flag in (("GA_NotBless_C","HoardHasOn3745"),("GA_StatueBless_ItemDispenser_C","HoardHasOff3745")):
    matched,check=branch(check,value("KismetStringLibrary","EqualEqual_StrStr",
        A=crypt_class_name(crypt_actor_class(ability)),B=name))
    store(matched,flag,"true")
detail=abilities,"Completed"
identity_record(detail,"TreasureHoard3745",fields+(
    ("actor",hallway_text("object",seen)),("location",hallway_text("vector",position(seen))),
    ("hasOn",hallway_text("bool",get("HoardHasOn3745"))),
    ("hasOff",hallway_text("bool",get("HoardHasOff3745"))),
    ("on",hallway_text("bool",boss_tag(seen_asc,"State.Interactable.On"))),
    ("off",hallway_text("bool",boss_tag(seen_asc,"State.Interactable.Off"))),
    ("collision",hallway_text("bool",value("Actor","GetActorEnableCollision",self=seen)))))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveDominionHoard3745")
_,observe=branch(entry(),get("HoardConsumed3745"))
observe,_=branch(observe,phase(6))
_,observe=branch(observe,get("EndingRound3744"))
for flag in ("PlanReady","PlanStreaming"):
    observe,_=branch(observe,get(flag))
observe,_=branch(observe,value("Actor","HasAuthority"))
observe,_=branch(observe,plan_eq("ActivePlanDigest",get("PlanDigest")))
inferno,crypt=branch(observe,get("InfernoActive3745"))
inferno,_=branch(inferno,plan_eq("BossRoom3745",hoard_room))
crypt,_=branch(crypt,plan_eq("BossRoom3745",hoard_crypt))
observe,_=branch(join(inferno,crypt),plan_eq("BossLowerD3745",get("BossRoom3745")))
_,observe=branch(observe,plan_eq("PlanMatch",""))
observe,_=branch(observe,plan_eq("BossKey3745",value("KismetStringLibrary","Concat_StrStr",
    A=get("PlanMatch"),B=get("BossRoom3745"))))
observe,_=branch(observe,size_is(get("CryptLayerHandles"),100))
observe,_=branch(observe,plan_between(get("BossLowerIndex3745"),"0","24"))
slot=crypt_bool("Add_IntInt",A=crypt_bool("Multiply_IntInt",A=get("BossLowerIndex3745"),B="4"),B="1")
stream=read_item("CryptLayerHandles",slot)
observe,_=branch(observe,valid(stream))
_,observe=branch(observe,value("LevelStreaming","GetIsRequestingUnloadAndRemoval",self=stream))
observe,_=branch(observe,value("LevelStreaming","IsLevelVisible",self=stream))
observe,_=branch(observe,valid(value("LevelStreaming","GetLoadedLevel",self=stream)))

# An On state before the kill, a lost actor or a replaced ability system
# permanently disarms the handoff. No new search can replace a bound pile.
door=entry()[0],"Door"
dead,live=branch(observe,valid(door))
dead,_=branch(dead,get("BossDefeated3745"))
dead,_=branch(dead,value("Actor","HasAuthority",self=door))
dead,_=branch(dead,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_class_name(crypt_actor_class(door)),B="BP_BossRewardDoor_C"))
dead=boss_in_cell(dead,door)
door_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=door)
dead,_=branch(dead,valid(door_asc))
dead,_=branch(dead,boss_tag(door_asc,"State.Interactable.Open"))
# GA_DoorOpen sends Event.Props.Open.EndAbility on the original object link.
# Let that call finish before checking whether the same locked pile needs help.
dead=store(dead,"HoardDoorBusy3745","false")
handles=call(boss_asc,"GetAllAbilities",self=door_asc)
abilities=foreach(after(dead,handles),(handles,"OutAbilityHandles"))
spec=call(boss_gas,"GetGameplayAbilityFromSpecHandle",AbilitySystem=door_asc,
    AbilitySpecHandle=(abilities,"Array Element"))
ability=spec,"ReturnValue"
check,_=branch((abilities,"LoopBody"),valid(ability))
check,_=branch(check,(spec,"bIsInstance"))
check,_=branch(check,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_class_name(crypt_actor_class(ability)),B="GA_SingleStoneDoorOpen_C"))
check,_=branch(check,value(boss_gas,"IsGameplayAbilityActive",GameplayAbility=ability))
store(check,"HoardDoorBusy3745","true")
_,dead=branch((abilities,"Completed"),get("HoardDoorBusy3745"))
dead=store(dead,"HoardConsumed3745","true")
locked=get("HoardLocked3745")
locked_asc=get("HoardAbility3745")
watch,seek=branch(live,valid(locked))
watch,lost=branch(watch,valid(locked_asc))
watch,replaced=branch(watch,equal(locked_asc,value(boss_gas,"GetAbilitySystemComponent",Actor=locked)))
on,watch=branch(watch,boss_tag(locked_asc,"State.Interactable.On"))
now_off,neutral=branch(watch,boss_tag(locked_asc,"State.Interactable.Off"))
_,first_off=branch(now_off,get("HoardObservedOff3745"))
hoard_note(store(first_off,"HoardObservedOff3745","true"),"observed-off")
off_lost,_=branch(neutral,get("HoardObservedOff3745"))
native_on,on=branch(on,get("BossDefeated3745"))
hoard_free(hoard_note(store(native_on,"HoardConsumed3745","true"),"native-on"))
invalidated=store(join(lost,replaced,on,off_lost),"HoardConsumed3745","true")
hoard_free(hoard_note(invalidated,"precondition-changed"))
_,seek=branch(seek,get("BossDefeated3745"))
seek,_=branch(seek,crypt_bool("GreaterEqual_DoubleDouble",A=now(),B=get("HoardNext3745")))
seek,_=branch(seek,crypt_bool("Less_IntInt",A=get("HoardTries3745"),B="6"))
seek=store(seek,"HoardNext3745",crypt_bool("Add_DoubleDouble",A=now(),B="1.0"))
seek=store(seek,"HoardTries3745",crypt_bool("Add_IntInt",A=get("HoardTries3745"),B="1"))
scan=store(reset_ref(join(seek,dead),"HoardFound3745"),"HoardCount3745","0")
cached,load=branch(scan,value("KismetSystemLibrary","IsValidClass",Class=get("HoardClass3745")))
soft=value("KismetSystemLibrary","MakeSoftClassPath",PathString=hoard_path)
resolve=call("KismetSystemLibrary","LoadClassAsset_Blocking",AssetClass=value(
    "KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",SoftClassPath=soft))
load,unresolved=branch(after(load,resolve),value("KismetSystemLibrary","IsValidClass",Class=(resolve,"ReturnValue")))
load=after(load,call("KismetSystemLibrary","SetClassPropertyByName",Object=current_manager(),
    PropertyName="HoardClass3745",Value=(resolve,"ReturnValue")))
scan=call("GameplayStatics","GetAllActorsOfClass",ActorClass=get("HoardClass3745"))
each=foreach(after(join(cached,load),scan),(scan,"OutActors"))
pile=each,"Array Element"
same,_=branch((each,"LoopBody"),valid(pile))
same,_=branch(same,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(pile)),B=hoard_path))
same=boss_in_cell(same,pile)
same,_=branch(same,value("Actor","HasAuthority",self=pile))
same=store(same,"HoardCount3745",crypt_bool("Add_IntInt",A=get("HoardCount3745"),B="1"))
store(same,"HoardFound3745",pile)
found,missing=branch((each,"Completed"),crypt_bool("EqualEqual_IntInt",A=get("HoardCount3745"),B="1"))
pile=get("HoardFound3745")
found,stale=branch(found,valid(pile))
asc=value(boss_gas,"GetAbilitySystemComponent",Actor=pile)
found,absent=branch(found,valid(asc))
# D-layer spawner #32 on #467 in Dominion, #16 on #40 in Dark Ritual.
# The latter has local X=1452.301 and the linker's X=-150. Both rotate
# about the module origin. Exclude every other room and every SuperHoard.
delta=crypt_bool("Subtract_VectorVector",A=position(pile),B=get("BossOrigin3745"))
z=call("KismetMathLibrary","BreakVector",InVec=delta),"Z"
radius=crypt_bool("VSizeXY",A=delta)
inferno,crypt=branch(found,get("InfernoActive3745"))
inferno,bad_z=branch(inferno,crypt_bool("InRange_FloatFloat",Value=z,Min="-610",Max="-460"))
inferno,bad_xy=branch(inferno,crypt_bool("InRange_FloatFloat",Value=radius,Min="357",Max="507"))
crypt,wrong_z=branch(crypt,crypt_bool("InRange_FloatFloat",Value=z,Min="-75",Max="75"))
crypt,wrong_xy=branch(crypt,crypt_bool("InRange_FloatFloat",Value=radius,Min="1227",Max="1378"))
found=join(inferno,crypt)
for failure,label in ((unresolved,"missing-class"),(join(missing,stale),"not-unique"),
                      (absent,"missing-asc"),(join(bad_z,bad_xy,wrong_z,wrong_xy),"placement-mismatch")):
    final,_=branch(failure,get("BossDefeated3745"))
    hoard_free(hoard_note(final,label))

post,pre=branch(found,get("BossDefeated3745"))
early,pre=branch(pre,boss_tag(asc,"State.Interactable.On"))
early=store(early,"HoardConsumed3745","true")
hoard_free(hoard_note(early,"already-on-before-kill"))
pre=store(store(pre,"HoardLocked3745",pile),"HoardAbility3745",asc)
pre=store(pre,"HoardTries3745","6")
pre,neutral=branch(pre,boss_tag(asc,"State.Interactable.Off"))
hoard_note(store(pre,"HoardObservedOff3745","true"),"observed-off")
# BP_HoardBase sends Off at linked authority startup. If both tags were
# absent on this live boss's pile, replay only that startup event once.
neutral=hoard_note(neutral,"observed-neutral")
neutral=after(neutral,call(boss_gas,"SendGameplayEventToActor",Actor=pile,
    EventTag='(TagName="Ability.Props.Off")'))
neutral,_=branch(neutral,valid(pile))
neutral,_=branch(neutral,valid(asc))
initialized,neutral=branch(neutral,boss_tag(asc,"State.Interactable.Off"))
hoard_note(store(initialized,"HoardObservedOff3745","true"),"initialized-off")
hoard_note(neutral,"initialization-unconfirmed")

# Only the originally bound actor and ASC may receive the link output.
# A stable neutral pile is distinct from a previously Off one losing its
# state. Never restore a spent or previously activated pile.
ready,post=branch(post,boss_tag(asc,"State.Interactable.On"))
post,other=branch(post,equal(pile,locked))
post,different=branch(post,equal(asc,locked_asc))
post,neutral=branch(post,boss_tag(asc,"State.Interactable.Off"))
unexpected,neutral=branch(neutral,get("HoardObservedOff3745"))
post=join(post,neutral)
post=hoard_note(post,"activation-requested")
post=after(post,call(boss_gas,"SendGameplayEventToActor",Actor=pile,
    EventTag='(TagName="Ability.Props.On")'))
post,expired=branch(post,valid(pile))
post,expired_asc=branch(post,valid(asc))
enabled,pending=branch(post,boss_tag(asc,"State.Interactable.On"))
for edge,label in ((ready,"native-on"),(unexpected,"unknown-state"),(join(other,different),"unbound"),
                   (enabled,"activated"),(join(expired,expired_asc,pending),"unconfirmed")):
    hoard_free(hoard_note(edge,label))
'''


def verify_treasure_hoard(probe, actors, read, literals):
    """Validate the compiled event and run the missing-stream guard in isolation."""
    import unreal as u
    from range_check import set_field

    graph = read("ObserveDominionHoard3745")
    assert read("NoteDominionHoard3745")
    assert {ROOM, CRYPT_ROOM, HOARD} <= set(literals(graph, "B"))
    assert {"observed-off", "observed-neutral", "initialized-off", "native-on", "unbound", "activation-requested",
            "activated", "unconfirmed", "precondition-changed"} <= set(literals(graph, "Stage"))
    sends = [n for n in graph if {"Actor", "EventTag", "Payload"} <= n.keys()]
    assert len(sends) == 2
    for event in ("Ability.Props.On", "Ability.Props.Off"):
        assert sum(event in str(n["EventTag"].get_pin_value()) for n in sends) == 1
    assert all(n["Actor"].list_connected_pins() and not n["Payload"].list_connected_pins() for n in sends)
    manager = actors.spawn_actor_from_class(probe.get_class(), u.Vector(), transient=True)
    assert manager
    try:
        system = u.get_default_object(u.load_class(None, "/Script/Engine.KismetSystemLibrary"))
        for name, data in dict(PlanMatch="test", BossKey3745="test"+ROOM, BossRoom3745=ROOM,
                               BossLowerD3745=ROOM, PlanDigest="p", ActivePlanDigest="p").items():
            system.call_method("SetStringPropertyByName", (manager, name, data))
        for name, data in dict(PlanReady=True, PlanStreaming=True, InfernoActive3745=True, Phase=6).items():
            set_field(manager, name, data)
        for death in (False, True):
            set_field(manager, "BossDefeated3745", death)
            manager.call_method("ObserveDominionHoard3745", (None,))
            assert manager.get_editor_property("HoardTries3745") == 0
            assert not manager.get_editor_property("HoardConsumed3745")
            assert not manager.get_editor_property("HoardClass3745")
        u.log("3745 verified Dominion hoard event pins and missing-stream rejection (also Dark Ritual)")
    finally:
        actors.destroy_actor(manager)
