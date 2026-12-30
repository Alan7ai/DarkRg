# Inlined in the existing manager. Paths and class pairs are taken from the
# shipped module/monster assets. A summoned actor cannot enter via a substring.
boss_rooms = {
    "Ruins/Ruins_Barbican_01/Ruins_Barbican_01_D": ("SpectralKnight",),
    "Ruins/Ruins_GreatHall_01_Destroyed/Ruins_GreatHall_01_Destroyed_D": ("Banshee",),
    "Crypt/Center/DarkRitualRoom_01/Crypt_DarkRitualRoom_01_HR_D": ("GhostKing","SkeletonWarlord","Lich"),
    "Inferno/Center/Inferno_DemonOverseersDominion/Inferno_DemonOverseersDominion_D": ("DemonOverseer",),
}
boss_prefix = "/Game/DungeonCrawler/Maps/Dungeon/Modules/"
boss_gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
boss_asc = "/Script/GameplayAbilities.AbilitySystemComponent"
boss_kill_tag = '(TagName="State.Special.BossKilled")'


def boss_tag(asc,tag):
    count=value(boss_asc,"GetGameplayTagCount",self=asc,GameplayTag='(TagName="'+tag+'")')
    return crypt_bool("Greater_IntInt",A=count,B="0")


def boss_in_cell(flow,actor):
    # The spawned actor can be in PersistentLevel. Use the horizontal footprint
    # of this 1x1 module, including its underground vault, at every rotation.
    dist=call("KismetMathLibrary","BreakVector",InVec=crypt_bool("Subtract_VectorVector",
        A=position(actor),B=get("BossOrigin3745")))
    for axis in ("X","Y"):
        flow,_=branch(flow,crypt_bool("InRange_FloatFloat",Value=(dist,axis),Min="-1600",Max="1600",
            InclusiveMin="false",InclusiveMax="false"))
    upper,lower=branch(flow,phase(0))
    # Dungeon spawners may also retain the persistent player's level. A
    # different streamed level at these coordinates is never this room.
    actor_level=crypt_current_level(actor)
    persistent,streamed=branch(lower,equal(actor_level,crypt_current_level(get("RoundPawn3744"))))
    slot=crypt_bool("Add_IntInt",A=crypt_bool("Multiply_IntInt",A=get("BossLowerIndex3745"),B="4"),B="1")
    streamed,_=branch(streamed,equal(actor_level,
        value("LevelStreaming","GetLoadedLevel",self=read_item("CryptLayerHandles",slot))))
    return join(upper,persistent,streamed)


def boss_note(flow,stage,actor):
    return after(flow,call(manager_class,"NoteBossReward3745",Stage=stage,Subject=actor))


def boss_note_once(flow,stage,actor):
    key=crypt_actor_field(hallway_text("object",actor),"result",stage)
    _,flow=branch(flow,crypt_actor_contains("BossDoorsSeen3745",key))
    flow,_=branch(flow,crypt_bool("Less_IntInt",A=length(get("BossDoorsSeen3745")),B="12"))
    flow=append(flow,"BossDoorsSeen3745",key)
    return boss_note(flow,stage,actor)


def boss_reset_subject(flow):
    return reset_ref(reset_ref(flow,"BossSubject3745"),"BossAbility3745")


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"NoteBossReward3745")
boss_log,boss_init=branch(entry(),valid(get("IdentityRecord3744")))
boss_init=after(boss_init,call(manager_class,"ObserveActorIdentity3744"))
boss_log,_=branch(join(boss_log,boss_init),valid(get("IdentityRecord3744")))
boss_log,_=branch(boss_log,plan_eq("IdentityMatch3744",get("PlanMatch")))
boss_log,_=branch(boss_log,crypt_bool("Less_IntInt",A=get("BossNotes3745"),B="16"))
boss_log=store(boss_log,"BossNotes3745",crypt_bool("Add_IntInt",A=get("BossNotes3745"),B="1"))
boss_logged=identity_record(boss_log,"BossReward3745",identity_common()+(
    ("stage",(entry()[0],"Stage")),("room",get("BossRoom3745")),
    ("actor",hallway_text("object",(entry()[0],"Subject"))),
    ("origin",hallway_text("vector",get("BossOrigin3745"))),
))
# The regular identity writer runs every five seconds. Persist these bounded
# transitions even if the player steps into an exit immediately afterwards.
flush_boss=call("GameplayStatics","SaveGameToSlot",SaveGameObject=get("IdentityRecord3744"),
    SlotName="DNDActorIdentity3744",UserIndex="0")
flushed,_=branch(after(boss_logged,flush_boss),(flush_boss,"ReturnValue"))
store(flushed,"IdentityDirty3744","false")


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PollBossReward3745")
boss_tick,_=branch(entry(),get("PlanReady"))
_,boss_tick=branch(boss_tick,get("EndingRound3744"))
boss_tick,_=branch(boss_tick,value("Actor","HasAuthority"))
boss_player=value("GameplayStatics","GetPlayerPawn",PlayerIndex="0")
boss_tick,_=branch(boss_tick,valid(boss_player))
boss_tick,_=branch(boss_tick,equal(boss_player,get("RoundPawn3744")))
boss_first,boss_lower=branch(boss_tick,phase(0))
boss_lower,boss_transit=branch(boss_lower,phase(6))
boss_reset_subject(boss_transit)
boss_lower,_=branch(boss_lower,get("PlanStreaming"))
boss_lower,_=branch(boss_lower,plan_eq("ActivePlanDigest",get("PlanDigest")))
boss_lower,_=branch(boss_lower,size_is(get("CryptLayerHandles"),100))
boss_index=crypt_bool("Add_IntInt",A=crypt_bool("Multiply_IntInt",A=get("BossLowerIndex3745"),B="4"),B="1")
boss_layer=read_item("CryptLayerHandles",boss_index)
boss_lower,boss_absent=branch(boss_lower,valid(boss_layer))
boss_lower,boss_hidden=branch(boss_lower,value("LevelStreaming","IsLevelVisible",self=boss_layer))
boss_reset_subject(join(boss_absent,boss_hidden))
boss_first,_=branch(boss_first,crypt_bool("Not_PreBool",A=get("InfernoActive3745")))


def boss_select_floor(flow,floor):
    flow=store(flow,"BossOrigin3745",get("Boss"+floor+"Center3745"))
    return store(flow,"BossRoom3745",get("Boss"+floor+"D3745"))


boss_tick=join(boss_select_floor(boss_first,"Ruins"),boss_select_floor(boss_lower,"Lower"))
_,boss_tick=branch(boss_tick,plan_eq("BossRoom3745",""))
boss_key=value("KismetStringLibrary","Concat_StrStr",A=get("PlanMatch"),B=get("BossRoom3745"))
boss_same,boss_reset=branch(boss_tick,plan_eq("BossKey3745",boss_key))
boss_reset=store(boss_reset_subject(boss_reset),"BossKey3745",boss_key)
boss_reset=store(boss_reset,"BossDefeated3745","false")
boss_reset=store(boss_reset,"BossNextSearch3745","0")
boss_reset=store(boss_reset,"BossNotes3745","0")
boss_reset=after(boss_reset,call("KismetArrayLibrary","Array_Clear",TargetArray=get("BossDoorsSeen3745")))
boss_done,boss_watch=branch(join(boss_same,boss_reset),get("BossDefeated3745"))
boss_known,boss_seek=branch(boss_watch,valid(get("BossSubject3745")))
after(boss_known,call(manager_class,"CheckBossLife3745",Subject=get("BossSubject3745")))
boss_seek=boss_reset_subject(boss_seek)
for flow,method,period in ((boss_seek,"FindBossSubject3745","0.75"),(boss_done,"ScanBossDoors3745","1.5")):
    flow,_=branch(flow,crypt_bool("GreaterEqual_DoubleDouble",A=now(),B=get("BossNextSearch3745")))
    flow,_=branch(flow,crypt_near(position(boss_player),get("BossOrigin3745"),4500))
    flow=store(flow,"BossNextSearch3745",crypt_bool("Add_DoubleDouble",A=now(),B=period))
    after(flow,call(manager_class,method))


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FindBossSubject3745")
boss_list=call("GameplayStatics","GetAllActorsOfClass",ActorClass="/Script/Engine.Character")
boss_loop=foreach(after(entry(),boss_list),(boss_list,"OutActors"))
boss_candidate=boss_loop,"Array Element"
boss_find,_=branch((boss_loop,"LoopBody"),valid(boss_candidate))
_,boss_find=branch(boss_find,valid(get("BossSubject3745")))
boss_find=boss_in_cell(boss_find,boss_candidate)
boss_class=crypt_class_name(crypt_actor_class(boss_candidate))
boss_matches=[]
for room,monsters in boss_rooms.items():
    in_room,boss_find=branch(boss_find,plan_eq("BossRoom3745",boss_prefix+room))
    for monster in monsters:
        for grade in ("Common","Elite"):
            found,in_room=branch(in_room,value("KismetStringLibrary","EqualEqual_StrStr",
                A=boss_class,B="BP_"+monster+"_"+grade+"_C"))
            boss_matches.append(found)
after(join(*boss_matches),call(manager_class,"CheckBossLife3745",Subject=boss_candidate))


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CheckBossLife3745")
subject=entry()[0],"Subject"
_,life=branch(entry(),get("BossDefeated3745"))
_,life=branch(life,get("EndingRound3744"))
life,_=branch(life,valid(subject))
life,_=branch(life,value("Actor","HasAuthority",self=subject))
component=value(boss_gas,"GetAbilitySystemComponent",Actor=subject)
life,no_component=branch(life,valid(component))
boss_note_once(no_component,"missing-ability-system",subject)
life,no_class=branch(life,boss_tag(component,"Type.Monster.Class.Boss"))
boss_note_once(no_class,"missing-boss-tag",subject)
bound,unbound=branch(life,valid(get("BossSubject3745")))
# A first sighting of a corpse, disappearance and destruction are not kills.
corpse,unbound=branch(unbound,boss_tag(component,"Mode.Death"))
boss_note_once(corpse,"first-seen-dead",subject)
unbound=store(unbound,"BossSubject3745",subject)
unbound=store(unbound,"BossAbility3745",component)
boss_note(unbound,"observed-alive",subject)
bound,_=branch(bound,equal(get("BossSubject3745"),subject))
bound,_=branch(bound,equal(get("BossAbility3745"),component))
bound,_=branch(bound,boss_tag(component,"Mode.Death"))
bound=store(bound,"BossDefeated3745","true")
bound=store(bound,"BossNextSearch3745",crypt_bool("Add_DoubleDouble",A=now(),B="0.25"))
bound=boss_note(bound,"confirmed-death",subject)
bound=boss_reset_subject(bound)
bound,_=branch(bound,phase(6))
bound,_=branch(bound,get("InfernoActive3745"))
bound,_=branch(bound,plan_eq("BossRoom3745",boss_prefix+next(k for k in boss_rooms if k.startswith("Inferno/"))))
after(bound,call(manager_class,"TriggerBossScene3745"))


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ScanBossDoors3745")
# Only the installed game supplies these classes. Avoid actor-wide scans
# and exclude ordinary stone doors, module connectors and dual-boss vaults.
scene_check=after(entry(),call(manager_class,"TriggerBossScene3745"))
cached,load=branch(scene_check,value("KismetSystemLibrary","IsValidClass",Class=get("BossDoorBase3745")))
base_path="/Game/DungeonCrawler/Props/Common/Door/BossReward/BP_BossRewardDoorBase.BP_BossRewardDoorBase_C"
soft_path=value("KismetSystemLibrary","MakeSoftClassPath",PathString=base_path)
soft_class=value("KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",SoftClassPath=soft_path)
resolve=call("KismetSystemLibrary","LoadClassAsset_Blocking",AssetClass=soft_class)
load,_=branch(after(load,resolve),value("KismetSystemLibrary","IsValidClass",Class=(resolve,"ReturnValue")))
load=after(load,call("KismetSystemLibrary","SetClassPropertyByName",Object=current_manager(),
    PropertyName="BossDoorBase3745",Value=(resolve,"ReturnValue")))
doors=call("GameplayStatics","GetAllActorsOfClass",ActorClass=get("BossDoorBase3745"))
door_loop=foreach(after(join(cached,load),doors),(doors,"OutActors"))
door=door_loop,"Array Element"
door_flow,_=branch((door_loop,"LoopBody"),valid(door))
door_flow=boss_in_cell(door_flow,door)
door_name=crypt_class_name(crypt_actor_class(door))
ruins_door,lower_door=branch(door_flow,phase(0))
stone,wooden=branch(ruins_door,value("KismetStringLibrary","EqualEqual_StrStr",
    A=door_name,B="BP_BossReward_DoubleStoneDoor_C"))
wooden,_=branch(wooden,value("KismetStringLibrary","EqualEqual_StrStr",
    A=door_name,B="BP_BossReward_DoubleWoodenDoorArched_C"))
wooden,_=branch(wooden,plan_eq("BossRoom3745",boss_prefix+next(iter(boss_rooms))))
single,_=branch(lower_door,value("KismetStringLibrary","EqualEqual_StrStr",A=door_name,B="BP_BossRewardDoor_C"))
after(join(stone,wooden,single),call(manager_class,"GrantBossReward3745",Subject=door))


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"GrantBossReward3745")
gate=entry()[0],"Subject"
grant,_=branch(entry(),get("BossDefeated3745"))
_,grant=branch(grant,get("EndingRound3744"))
grant,_=branch(grant,valid(gate))
grant,_=branch(grant,value("Actor","HasAuthority",self=gate))
gate_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=gate)
grant,_=branch(grant,valid(gate_asc))
native,grant=branch(grant,boss_tag(gate_asc,"State.Special.BossKilled"))
grant,_=branch(grant,boss_tag(gate_asc,"State.Interactable.Locked"))
# The locked interaction queries BossKill. Leave its native ability, effect,
# audio and the subsequent open/close cycle entirely with the door.
grant_tags=value("/Script/GameplayTags.BlueprintGameplayTagLibrary","MakeGameplayTagContainerFromTag",
    SingleTag=boss_kill_tag)
write=call(boss_gas,"AddLooseGameplayTags",Actor=gate,GameplayTags=grant_tags,bShouldReplicate="false")
granted,failed=branch(after(grant,write),(write,"ReturnValue"))
granted,missing=branch(granted,boss_tag(gate_asc,"State.Special.BossKilled"))
for result,status in ((native,"already-ready"),(granted,"condition-restored"),(join(failed,missing),"condition-missing")):
    boss_note_once(result,status,gate)
