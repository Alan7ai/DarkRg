# Hold exactly the requested D instance. No script ever makes a visible level
# hidden again. ULevelStreaming::SetLoadedLevel sets OwningWorld before the
# hidden level is exposed to GetLoadedLevel, prior to AddToWorld/BeginPlay.
def group_equal(a,b):
    return value("KismetStringLibrary","EqualEqual_StrStr",A=a,B=b)


def group_visible(flow,stream,show):
    return after(flow,call("LevelStreaming","SetShouldBeVisible",self=stream,
        bInShouldBeVisible="true" if show else "false"))


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"HoldGroup3745")
held,held_path,slot=[(entry()[0],name) for name in ("Stream","Path","Slot")]
retain,_=branch(entry(),get("PlanReady"))
retain,_=branch(retain,value("Actor","HasAuthority"))
retain,_=branch(retain,plan_between(slot,"0","24"))
retain,_=branch(retain,valid(held))
_,retain=branch(retain,value("LevelStreaming","IsLevelVisible",self=held))
inferno,crypt=branch(retain,get("InfernoActive3745"))
crypt,_=branch(crypt,group_equal(held_path,ritual_path))
crypt,_=branch(crypt,plan_eq("BossLowerD3745",ritual_path))
crypt,_=branch(crypt,crypt_bool("EqualEqual_IntInt",A=slot,B=get("BossLowerIndex3745")))
keep=[crypt]
for group_path in group_inferno_paths:
    chosen,inferno=branch(inferno,group_equal(held_path,group_path))
    keep.append(chosen)
retain=join(*keep)
for field,data in (("GroupPaths3745",held_path),("GroupDeadlines3745",crypt_bool("Add_DoubleDouble",A=now(),B="15")),
                   ("GroupStreams3745",held)):
    retain=after(retain,call("KismetArrayLibrary","Array_Set",TargetArray=get(field),Index=slot,Item=data,bSizeToFit="true"))
group_visible(retain,held,False)


# Pump all pending slots, even if the player leaves this room's neighborhood.
# Spawn-room D is polled on the existing landing tick before slot registration.
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PollGroups3745")
pump,_=branch(entry(),get("PlanReady"))
_,pump=branch(pump,get("EndingRound3744"))
pending_groups=foreach(pump,get("GroupStreams3745"))
held,slot=(pending_groups,"Array Element"),(pending_groups,"Array Index")
inspect_group,_=branch((pending_groups,"LoopBody"),valid(held))
held_path=read_item("GroupPaths3745",slot)
_,inspect_group=branch(inspect_group,group_equal(held_path,""))
_,inspect_group=branch(inspect_group,value("LevelStreaming","GetIsRequestingUnloadAndRemoval",self=held))
inspect_group,_=branch(inspect_group,value("LevelStreaming","ShouldBeLoaded",self=held))
inspect_group,_=branch(inspect_group,value("LevelStreaming","IsLevelLoaded",self=held))
_,inspect_group=branch(inspect_group,value("LevelStreaming","IsLevelVisible",self=held))
room_group,start_group=branch(inspect_group,get("PlanStreaming"))
start_group,_=branch(start_group,equal(held,get("CryptD")))
after(start_group,call(manager_class,"CheckGroup3745",Stream=held,Path=held_path,Slot=slot,Arch=get("CryptA"),Scene=get("CryptS")))
room_group,_=branch(room_group,plan_eq("ActivePlanDigest",get("PlanDigest")))
room_group,_=branch(room_group,size_is(get("CryptLayerHandles"),100))
def group_layer(i):
    return read_item("CryptLayerHandles",crypt_bool("Add_IntInt",A=crypt_bool("Multiply_IntInt",A=slot,B="4"),B=str(i)))
room_group,_=branch(room_group,equal(held,group_layer(1)))
after(room_group,call(manager_class,"CheckGroup3745",Stream=held,Path=held_path,Slot=slot,
    Arch=group_layer(0),Scene=group_layer(2)))


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CheckGroup3745")
held,held_path,slot,arch,scene=[(entry()[0],name) for name in ("Stream","Path","Slot","Arch","Scene")]
inspect_group,late_group=branch(entry(),crypt_bool("Less_DoubleDouble",A=now(),B=read_item("GroupDeadlines3745",slot)))
for layer_handle in (arch,scene):
    inspect_group,_=branch(inspect_group,valid(layer_handle))
    inspect_group,_=branch(inspect_group,value("LevelStreaming","IsLevelVisible",self=layer_handle))
inferno,probe=branch(inspect_group,get("InfernoActive3745"))
# At the ritual center, the placed markers are 25 cm below the module
# origin. The visible middle decoration is non-colliding. Wait for an actual
# walkable hit in this room's A layer, leaving capsule fitting to the game.
center=get("BossLowerCenter3745")
ground_trace=call("KismetSystemLibrary","LineTraceSingle",
    Start=crypt_bool("Add_VectorVector",A=center,B="(X=0,Y=0,Z=50)"),
    End=crypt_bool("Add_VectorVector",A=center,B="(X=0,Y=0,Z=-50)"),
    TraceChannel="TraceTypeQuery1",bTraceComplex="false",DrawDebugType="None",bIgnoreSelf="true")
probe,_=branch(after(probe,ground_trace),(ground_trace,"ReturnValue"))
ground_hit=call("GameplayStatics","BreakHitResult",Hit=(ground_trace,"OutHit"))
surface=ground_hit,"HitActor"
probe,_=branch(probe,valid(surface))
probe,_=branch(probe,equal(crypt_current_level(surface),value("LevelStreaming","GetLoadedLevel",self=arch)))
up=call("KismetMathLibrary","BreakVector",InVec=(ground_hit,"ImpactNormal"))
probe,_=branch(probe,crypt_bool("GreaterEqual_DoubleDouble",A=(up,"Z"),B="0.7"))
probe=store(probe,"CryptGroupGround3745",hallway_text("vector",(ground_hit,"ImpactPoint")))
inspect_group=store(join(inferno,probe),"CryptGroupTerrain3745","geometry-visible")
late_group=store(late_group,"CryptGroupGround3745","unverified")
late_group=store(late_group,"CryptGroupTerrain3745","geometry-timeout")
# Consume the reservation before invoking any room function. Failure to
# resolve an object must never strand the D layer or trigger per-tick retries.
inspect_group=crypt_set_item(join(inspect_group,late_group),"GroupPaths3745",slot,"")
inferno,crypt=branch(inspect_group,get("InfernoActive3745"))
inferno=after(inferno,call(manager_class,"FilterInfernoGroups3745",Stream=held,Path=held_path))
crypt=after(crypt,call(manager_class,"FilterCryptGroup3745",Stream=held))
_,finish_group=branch(join(crypt,inferno),value("LevelStreaming","GetIsRequestingUnloadAndRemoval",self=held))
finish_group=group_visible(finish_group,held,True)
_,note_group=branch(finish_group,get("InfernoActive3745"))
note_group,_=branch(note_group,valid(get("IdentityRecord3744")))
note_group,_=branch(note_group,plan_eq("IdentityMatch3744",get("PlanMatch")))
identity_record(note_group,"CryptBossGroup3745",identity_common()+(
    ("instance",hallway_text("object",value("LevelStreaming","GetLoadedLevel",self=held))),
    ("slot",identity_int(slot)),("terrain",get("CryptGroupTerrain3745")),("ground",get("CryptGroupGround3745")),
    ("choice",identity_int(get("CryptChoice3745"))),("result",get("CryptGroupResult3745"))))


# The layout digest stays constant across movement, streaming retries and the
# second plan read. Use six independent hex positions, without touching UE RNG.
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ChooseCryptBoss3745")
roll=value("KismetStringLibrary","GetCharacterAsNumber",SourceString=get("PlanDigest"),Index="0")
for at in range(1,6):
    digit=value("KismetStringLibrary","GetCharacterAsNumber",SourceString=get("PlanDigest"),Index=str(at))
    roll=crypt_bool("Add_IntInt",A=roll,B=digit)
store(entry(),"CryptChoice3745",crypt_bool("Percent_IntInt",A=roll,B="3"))


g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FilterCryptGroup3745")
held=entry()[0],"Stream"
resolve_group=store(entry(),"CryptGroupResult3745","guard-failed")
resolve_group,_=branch(resolve_group,valid(held))
_,resolve_group=branch(resolve_group,value("LevelStreaming","IsLevelVisible",self=held))
resolve_group,_=branch(resolve_group,value("Actor","HasAuthority"))
resolve_group,_=branch(resolve_group,plan_eq("BossLowerD3745",ritual_path))
resolve_group,_=branch(resolve_group,plan_eq("ActivePlanDigest",get("PlanDigest")))
resolve_group,_=branch(resolve_group,crypt_bool("GreaterEqual_IntInt",
    A=value("KismetStringLibrary","Len",S=get("PlanDigest")),B="6"))
resolve_group=after(resolve_group,call(manager_class,"ChooseCryptBoss3745"))
instance=value("LevelStreaming","GetLoadedLevel",self=held)
resolve_group,_=branch(resolve_group,valid(instance))
resolve_group,_=branch(resolve_group,value("KismetStringLibrary","StartsWith",
    SourceString=hallway_text("object",instance),InPrefix=ritual_path+"_LevelInstance_"))
# Soft paths use the actual UWorld and PersistentLevel, including the dynamic
# suffix. GetAllActorsOfClass cannot enumerate these not-yet-visible actors.
group=panel_find(instance,".BP_GameSpawnerGroup_C_0")
resolve_group=store(resolve_group,"CryptGroupResult3745","group-unresolved")
resolve_group,_=branch(resolve_group,valid(group))
resolve_group,_=branch(resolve_group,equal(panel_outer(group),instance))
def group_type(obj):
    return crypt_class_name(crypt_actor_class(obj))
resolve_group,_=branch(resolve_group,group_equal(group_type(group),"BP_GameSpawnerGroup_C"))
markers=[]
for which in range(3):
    resolve_group=store(resolve_group,"CryptGroupResult3745","marker-unresolved-"+str(which))
    marker=panel_find(instance,".BP_GameSpawner_C_"+str(which))
    resolve_group,_=branch(resolve_group,valid(marker))
    resolve_group,_=branch(resolve_group,equal(panel_outer(marker),instance))
    resolve_group,_=branch(resolve_group,group_equal(group_type(marker),"BP_GameSpawner_C"))
    resolve_group,typed=cargo_chest_cast(resolve_group,marker,spawner_class)
    resolve_group,_=branch(resolve_group,value("Actor","HasAuthority",self=typed))
    resolve_group,_=branch(resolve_group,equal(value("Actor","GetAttachParentActor",self=typed),group))
    markers.append(typed)
# Keep the original group and the selected point with its native linkage,
# transform, monster data, equipment, loot and AI. Never touch a spawned pawn.
room_key=value("KismetStringLibrary","Concat_StrStr",A=get("PlanMatch"),B=ritual_path)
same_room,first_group=branch(resolve_group,plan_eq("BossKey3745",room_key))
finished,same_room=branch(same_room,get("BossDefeated3745"))
live,same_room=branch(same_room,valid(get("BossSubject3745")))
already=join(finished,live)
already=store(already,"CryptGroupResult3745","existing-or-defeated")
for marker in markers:
    already=after(already,call("Actor","K2_DestroyActor",self=marker))
choose_group=join(first_group,same_room)
for which in range(3):
    select,choose_group=branch(choose_group,crypt_bool("EqualEqual_IntInt",A=get("CryptChoice3745"),B=str(which)))
    select=store(select,"CryptGroupResult3745","filter-incomplete")
    for i,marker in enumerate(markers):
        if i!=which:
            select=after(select,call("Actor","K2_DestroyActor",self=marker))
            _,select=branch(select,valid(marker))
    select,_=branch(select,valid(markers[which]))
    store(select,"CryptGroupResult3745","selected-"+("GhostKing","SkeletonWarlord","Lich")[which])
