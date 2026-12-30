"""Replace the fixed floor in the archived local manager at authoring time."""

def adapt(edits,span):
    def put(a,b,code):
        assert not any(x<=b and y>=a for x,y in edits),(a,b)
        edits[a,b]=code+'\n'

    # Read and index before permitting any change to the original floor.
    put(857,857,span(857,857)+'''begin_ready=after(begin_ready,call(L.generated_class(bp).get_path_name(),"ReadRoundPlan3744"))''')
    # Validate before enabling tick, changing the pawn or resetting the journal.
    # BeginPlay may precede publication. Refresh on the actual descent event.
    put(867,867,span(867,867)+'''start=after(start,call(L.generated_class(bp).get_path_name(),"ReadRoundPlan3744"))
start,_=branch(start,get("PlanReady"))
start=store(start,"PlanRetries","0")''')
    put(11,14,'')
    put(1259,1259,'''spawn_checks=[]
for name in layers:
    scoped,next_layer=branch((found,"LoopBody") if not spawn_checks else next_layer,
        value("KismetStringLibrary","EqualEqual_StrStr",A=get("PlanSpawnLayer"),B=name))
    scoped,_=branch(scoped,equal(scope,value("LevelStreaming","GetLoadedLevel",self=get("Crypt"+name))))
    spawn_checks.append(scoped)
matched,alternate=branch(join(*spawn_checks),value("KismetStringLibrary","EqualEqual_StrStr",
    A=value("KismetSystemLibrary","GetObjectName",Object=marker),B=get("PlanSpawn")))
alternate,_=branch(alternate,value("KismetMathLibrary","Greater_IntInt",A=get("PlanRetries"),B="0"))
at_start=join(matched,alternate)''')
    put(1278,1279,'')
    put(1289,1293,'arrival=record_stage(at_start,"room-leave")')
    put(1296,1296,'# On a blocked marker, keep scanning the same planned room.')
    put(1313,1313,'''retry,exhausted=branch(retry,value("KismetMathLibrary","Less_IntInt",A=get("PlanRetries"),B="2"))
exhausted=record_stage(exhausted,"crypt-spawn-exhausted")
exhausted=store(exhausted,"Phase","17")
exhausted=tick_enabled(exhausted,False)
exhausted,_=branch(exhausted,valid(get("Clock")))
label(exhausted,"下层出生点不可用，请返回大厅")
retry=store(retry,"PlanRetries",value("KismetMathLibrary","Add_IntInt",A=get("PlanRetries"),B="1"))
retry=record_stage(retry,"crypt-spawn-retry")
'''+span(1313,1313))
    # A, D and S load from the same immutable owner on first use and retry.
    def load(edge):
        return f'''{edge}=after({edge},call(L.generated_class(bp).get_path_name(),"SelectPlanCell3744",CellIndex=get("PlanSpawnCell")))
{edge},_=branch({edge},get("PlanCellValid"))
spawn_origin=value("KismetMathLibrary","MakeVector",X=get("PlanX"),Y=get("PlanY"),Z=get("PlanZ"))
spawn_yaw=value("KismetMathLibrary","MakeRotator",Yaw=get("PlanYaw"),Roll="0",Pitch="0")
for layer in layers:
    stream=call("LevelStreamingDynamic","LoadLevelInstance",LevelName=get("Plan"+layer),Location=spawn_origin,Rotation=spawn_yaw)
    {edge}=store(after({edge},stream),"Crypt"+layer,(stream,"ReturnValue"))'''
    # Do not schedule the first room's journal again. Once room 2 has
    # sealed, wait for the previous visible levels to leave, change only the
    # active window, then join the shared landing, retry and retirement graph.
    put(1239,1239,'''advance,idle=branch(idle,phase(16))
advance,_=branch(advance,get("PlanVisitSealed"))
advance,_=branch(advance,value("KismetStringLibrary","EqualEqual_StrStr",A=get("PlanVisit"),B="2"))
advance,_=branch(advance,valid(get("CryptTransitRoom")))
advance,_=branch(advance,equal(get("Traveler"),pawn))
advance,_=branch(advance,equal(get("OriginalController"),controller))
advance,_=branch(advance,equal(get("OriginalPlayerState"),(state,"PlayerState")))
advance=store(advance,"PreviousPending3745","false")
releasing=foreach(advance,get("PreviousFloor3745"))
old_layer=releasing,"Array Element"
live,_=branch((releasing,"LoopBody"),valid(old_layer))
loaded,_=branch(live,value("LevelStreaming","IsLevelLoaded",self=old_layer))
store(loaded,"PreviousPending3745","true")
pending,advance=branch((releasing,"Completed"),get("PreviousPending3745"))
waiting,late=branch(pending,value("KismetMathLibrary","Less_DoubleDouble",A=now(),B=get("LoadTimeout")))
after(waiting,call(L.generated_class(bp).get_path_name(),"ShowRoomTime",Caption="等待二层卸载…"))
advance=after(advance,call("KismetArrayLibrary","Array_Clear",TargetArray=get("PreviousFloor3745")))
advance=store(advance,"InfernoActive3745","true")
advance=after(advance,call(L.generated_class(bp).get_path_name(),"ReadRoundPlan3744"))
advance,bad_window=branch(advance,get("PlanReady"))
bad_window=store(join(bad_window,late),"Phase","17")
bad_window=after(bad_window,call(L.generated_class(bp).get_path_name(),"ShowRoomTime",Caption="三层加载未确认，已保留封单"))
tick_enabled(bad_window,False)
advance=store(advance,"Room",get("CryptTransitRoom"))
advance=after(advance,g.add_set_member_variable_node("CryptTransitRoom"))
advance=store(advance,"RoomStanding",value("Actor","K2_GetActorLocation",self=pawn))
advance=store(advance,"RoomStandingFacing",value("Actor","K2_GetActorRotation",self=pawn))
advance=store(advance,"PlanRetries","0")
advance=store(advance,"LoadTimeout",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="45"))
advance=show_next_floor(advance)
advance=record_stage(advance,"inferno-window-ready")
''' + load('advance') + '''
store(advance,"Phase","18")
landing,idle=branch(idle,phase(18))
landing,_=branch(landing,equal(get("Traveler"),pawn))
landing=store(landing,"CourierRoomSeconds",now())
due=join(due,landing)
''' + span(1239,1239))
    put(1328,1330,load('draining'))
    put(1332,1332,'''store(draining,"Phase",value("KismetMathLibrary","SelectInt",
    A="18",B="2",bPickA=get("InfernoActive3745")))''')
    put(1339,1339,'''inferno,crypt=branch(grounded,get("InfernoActive3745"))
grounded=join(record_stage(crypt,"crypt-arrive"),record_stage(inferno,"inferno-arrive"))''')
    put(5077,5077,'''_,request=branch(request,get("InfernoActive3745"))
''' + span(5077,5077))
    put(3486,3488,load('loaded'))
    put(1342,1343,'''crypt_started=after(remove_clock(grounded),call(manager_class,"PrepareCryptNeighbors"))
crypt_started,_=branch(crypt_started,get("PlanStreaming"))
crypt_started=store(crypt_started,"CryptStarted","true")
crypt_started=store(crypt_started,"CryptStairDeadline",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="60.0"))''')
    put(1388,1388,'''owned,unclaimed=branch(end_closed,get("PlanStreaming"))
owned=after(owned,call(L.generated_class(bp).get_path_name(),"EndPlanStreaming3744"))
for layer in layers:
    unclaimed=release(unclaimed,"Crypt"+layer)
end_closed=join(owned,unclaimed)''')
    put(4058,4058,span(4058,4058).replace('ReleaseCryptNeighbors','EndPlanStreaming3744'))
    # No extra blue escape pedestal at the spawn point. This room may have
    # a red pedestal or no generic point at all.
    put(3589,3636,'')
    put(3649,3705,'''source=after(entry(),call("KismetArrayLibrary","Array_Clear",TargetArray=get("NearbyCryptModules")))
for i in range(25):
    x,y=i%5,i//5
    here,source=branch(source,bounds_match(coords,x,y,x+1,y+1))
    here=after(here,call(L.generated_class(bp).get_path_name(),"SelectPlanCell3744",CellIndex=str(25+i)))
    here,_=branch(here,get("PlanCellValid"))
    near=value("KismetStringLibrary","ParseIntoArray",SourceString=get("PlanNeighbors"),Delimiter=",",CullEmptyStrings="true")
    store(here,"NearbyCryptModules",near)

stream_fields=("CryptLayerHandles","CryptLayerStates","CryptLayerRetryTime")
manager_class=L.generated_class(bp).get_path_name()
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PrepareCryptNeighbors")
source=after(entry(),call(manager_class,"BeginPlanStreaming3744"))
source,_=branch(source,get("PlanStreaming"))
source=after(source,call(manager_class,"SelectPlanCell3744",CellIndex=get("PlanSpawnCell")))
source,_=branch(source,get("PlanCellValid"))
for i,layer in enumerate(layers):
    slot=value("KismetMathLibrary","Add_IntInt",A=value("KismetMathLibrary","Multiply_IntInt",A=get("PlanIndex"),B="4"),B=str(i))
    source=after(source,call("KismetArrayLibrary","Array_Set",TargetArray=get("CryptLayerHandles"),Index=slot,Item=get("Crypt"+layer)))
    source=after(source,call("KismetArrayLibrary","Array_Set",TargetArray=get("CryptLayerStates"),Index=slot,Item="2"))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"StreamCryptNeighbors")
active,_=branch(entry(),get("CryptStarted"))
active,_=branch(active,get("PlanStreaming"))
_,active=branch(active,phase(13))
active,_=branch(active,valid(get("Traveler")))
source=after(active,call(manager_class,"ChooseCryptModules",Location=position(get("Traveler"))))
cells=foreach(source,get("NearbyCryptModules"))
cell=value("KismetStringLibrary","Conv_StringToInt",InString=(cells,"Array Element"))
after((cells,"LoopBody"),call(manager_class,"StreamPlanCell3744",CellIndex=cell))
source=cells,"Completed"''')
    put(3795,3795,span(3795,3795).replace('(*stream_fields,','(*stream_fields, "PlanEscapeStairs", "PlanRedNames",'))
    put(4126,4126,'')
    put(4163,4201,'''source=after(entry(),call(manager_class,"RefreshPlanDoors3744"))
source,_=branch(source,phase(6))
probe,_=branch(source,crypt_bool("GreaterEqual_DoubleDouble",A=now(),B=get("CryptNextPathCheck")))
probe=store(probe,"CryptNextPathCheck",crypt_bool("Add_DoubleDouble",A=now(),B="2.0"))
probe=after(probe,call(manager_class,"ProbeCryptGround"))
probe,_=branch(probe,get("PlanStreaming"))
probe,_=branch(probe,value("KismetStringLibrary","EqualEqual_StrStr",A=get("PlanDigest"),B=get("ActivePlanDigest")))
probe,_=branch(probe,valid(get("Traveler")))
in_hall,other=branch(probe,get("PlanHallway3744"))
probe=join(after(in_hall,call(manager_class,"ProbeCryptHallway")),other)
doors=foreach(probe,get("PlanDoors"))
door_index=doors,"Array Index"
probe=after((doors,"LoopBody"),call(manager_class,"SelectPlanDoor3744",DoorIndex=door_index))
probe,_=branch(probe,get("PlanDoorValid"))
door_position=value("KismetMathLibrary","MakeVector",X=get("PlanDoorX"),Y=get("PlanDoorY"),Z=get("PlanDoorZ"))
probe,_=branch(probe,crypt_near(position(get("Traveler")),door_position,1700))
for owner in ("PlanFirst","PlanSecond"):
    stream_index=value("KismetMathLibrary","Multiply_IntInt",A=get(owner),B="4")
    probe,_=crypt_stream_ready(probe,read_item("CryptLayerHandles",stream_index))
# A connector's normal is perpendicular to its shared cell edge. On an
# X edge the X coordinate is an interior grid line, never a slot offset.
pitch=LAYOUT["cellCm"]
x_edge=None
for i in range(LAYOUT["width"]-1):
    x=LAYOUT["origin"][0]+pitch//2+i*pitch
    on_line=crypt_bool("EqualEqual_IntInt",A=get("PlanDoorX"),B=str(x))
    x_edge=on_line if x_edge is None else crypt_bool("BooleanOR",A=x_edge,B=on_line)
x_probe,y_probe=branch(probe,x_edge)
for edge,axis in ((x_probe,"X"),(y_probe,"Y")):
    samples=[crypt_bool("Add_VectorVector",A=door_position,B=f"(X={delta if axis=='X' else 0},Y={delta if axis=='Y' else 0},Z=40)")
             for delta in (-240,240)]
    after(edge,call(manager_class,"ProbeCryptDoorwayPath",DoorIndex=door_index,DoorLocation=door_position,
                    FirstSample=samples[0],SecondSample=samples[1]))
''')
    # The editor needs the original connector classes' parameterless OnUpdate
    # signatures. The package only ships our manager, never these stand-ins.
    put(220,229,'''def floor_connector_class(floor):
    path="/Game/DungeonCrawler/Props/Common/Door/ModuleConnection/BP_"+floor+"ModuleConnector"
    asset=u.EditorAssetLibrary.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
    if asset is None:
        asset=L.create_blueprint_asset_with_parent(path,u.Actor)
        L.add_function_graph(asset,"OnUpdate")
        assert L.compile_blueprint(asset) and u.EditorAssetLibrary.save_loaded_asset(asset)
    return L.generated_class(asset)

crypt_connector_class=floor_connector_class("Crypt")
inferno_connector_class=floor_connector_class("Inferno")
L.add_function_graph(bp,"ScanFloorConnectors3745")
''')
    # Pair visible streamed levels even when the player is across the room.
    put(482,482,'''    "CryptDoorFrameVisible": L.get_basic_type_by_name("bool"),
    "CryptDoorWallActive": L.get_basic_type_by_name("bool"),
'''+span(482,482))
    put(4207,4207,'')
    put(4212,4212,span(4212,4212).replace('active, _','active, no_record').rstrip())
    put(4217,4217,'''    if label=="CryptDoorPaired":
        # Extend the existing pairing event only on Inferno. No extra writes
        # or per-scan records for a cached, already verified doorway.
        keeper_name=value("KismetSystemLibrary","GetObjectName",Object=get("CryptDoorFirst"))
        suffix=value("KismetStringLibrary","Concat_StrStr",A=" | ",B=keeper_name)
        label_text=value("KismetStringLibrary","Concat_StrStr",A=label_text,
            B=value("KismetMathLibrary","SelectString",A=suffix,B="",bPickA=get("InfernoActive3745")))
    return join(floor1_record(active,label,label_text),no_record)''')
    put(4230,4267,'''stable,missing_keeper=branch(stable,valid(keeper))
stable,wrong_level=branch(stable,equal(crypt_current_level(keeper),first_level))
stable,moved_keeper=branch(stable,crypt_near(position(keeper),where,70))
pending=crypt_set_item(join(pending_first,reloaded,missing_keeper,wrong_level,moved_keeper),
                       "CryptOpenDoorways",idx,"false")
stable=store(stable,"CryptDoorFirst",keeper)
stable=after(stable,g.add_set_member_variable_node("CryptDoorSecond"))
''')
    put(4273,4273,'''live,_=branch((actors,"LoopBody"),valid(actor))
near,_=branch(live,crypt_near(position(actor),where,70))''')
    put(4285,4285,'''live,_=branch((markers,"LoopBody"),valid(marker))
near_marker,_=branch(live,crypt_near(position(marker),where,20))''')
    put(4298,4302,'''def floor_connector_branches(source):
    inferno,crypt=branch(source,get("InfernoActive3745"))
    return ((inferno,inferno_connector_class),(crypt,crypt_connector_class))

def checked_floor_connector(source,actor,refresh=False):
    checked=[]
    for edge,cls in floor_connector_branches(source):
        edge,typed=cargo_chest_cast(edge,actor,cls)
        if refresh:
            for field,flag in (("bWallHidden","true"),("bDoorHidden","false")):
                edge=after(edge,call("KismetSystemLibrary","SetBoolPropertyByName",
                                     Object=actor,PropertyName=field,Value=flag))
            edge=after(edge,call(cls.get_path_name(),"OnUpdate",self=typed))
        checked.append(edge)
    return join(*checked)

pair=checked_floor_connector(pair,first_actor,refresh=True)''')
    put(4303,4309,'''
def crypt_wall_frames(source,on_wall,stop_after_first=False):
    meshes=value("Actor","K2_GetComponentsByClass",self=first_actor,ComponentClass="/Script/Engine.StaticMeshComponent")
    macro="ForEachLoopWithBreak" if stop_after_first else "ForEachLoop"
    loop=g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:"+macro)
    wire(loop,"Array",meshes)
    after(source,loop,"Exec")
    wall=loop,"Array Element"
    name=value("KismetSystemLibrary","GetObjectName",Object=wall)
    frame=value("KismetStringLibrary","StartsWith",SourceString=name,InPrefix="WallFrame")
    active,_=branch((loop,"LoopBody"),frame)
    active,_=branch(active,crypt_bool("BooleanOR",A=value("SceneComponent","IsVisible",self=wall),
        B=value("PrimitiveComponent","K2_IsCollisionEnabled",self=wall)))
    repaired=on_wall(active,wall)
    if stop_after_first:
        after(repaired,loop,"Break")
    return loop,"Completed"

def restore_crypt_connector(source,wall):
    source=checked_floor_connector(source,first_actor,refresh=True)
    return crypt_note_seam(source,"CryptDoorWallRestored",idx)

def clear_crypt_wall(source,wall):
    source=after(source,call("SceneComponent","SetVisibility",self=wall,bNewVisibility="false"))
    source=after(source,call("PrimitiveComponent","SetCollisionEnabled",self=wall,NewType="NoCollision"))
    return crypt_note_seam(source,"CryptDoorResidualWallCleared",idx)

# Run the native state refresh once, then clear remaining wall components.
# Refreshing between two components can overwrite a previous correction.
walls=crypt_wall_frames(join(stable,pair),restore_crypt_connector,stop_after_first=True)
walls=crypt_wall_frames(walls,clear_crypt_wall)

# Confirm the keeper's presentation before retiring a peer. The stock door
# actor remains under the connector's native ownership.
walls=store(store(walls,"CryptDoorFrameVisible","false"),"CryptDoorWallActive","false")
components=foreach(walls,value("Actor","K2_GetComponentsByClass",self=first_actor,
    ComponentClass="/Script/Engine.StaticMeshComponent"))
mesh=components,"Array Element"
name=value("KismetSystemLibrary","GetObjectName",Object=mesh)
visible=value("SceneComponent","IsVisible",self=mesh)
wall=value("KismetStringLibrary","StartsWith",SourceString=name,InPrefix="WallFrame")
is_wall,other=branch((components,"LoopBody"),wall)
blocked,_=branch(is_wall,crypt_bool("BooleanOR",A=visible,
    B=value("PrimitiveComponent","K2_IsCollisionEnabled",self=mesh)))
store(blocked,"CryptDoorWallActive","true")
frame,_=branch(other,value("KismetStringLibrary","StartsWith",SourceString=name,InPrefix="DoorFrame"))
frame,_=branch(frame,visible)
store(frame,"CryptDoorFrameVisible","true")
resolved,unresolved=branch((components,"Completed"),crypt_bool("BooleanAND",A=get("CryptDoorFrameVisible"),
    B=crypt_bool("Not_PreBool",A=get("CryptDoorWallActive"))))
unresolved=crypt_set_item(unresolved,"CryptOpenDoorways",idx,"false")
unresolved,_=branch(unresolved,crypt_near(position(get("Traveler")),where,900))
unresolved,_=branch(unresolved,valid(get("Record")))
events=g.add_get_member_variable_node("Events",record_class.get_path_name())
wire(events,"self",get("Record"))
label=value("KismetStringLibrary","BuildString_Int",AppendTo="",Prefix="CryptDoorAperturePending=",InInt=idx,Suffix="")
_,unresolved=branch(unresolved,value("KismetArrayLibrary","Array_Contains",TargetArray=(events,"Events"),ItemToFind=label))
floor1_save(after(unresolved,call("KismetArrayLibrary","Array_Add",TargetArray=(events,"Events"),NewItem=label)))

double,single=branch(resolved,crypt_bool("BooleanAND",A=two_connectors,B=valid(second_actor)))
double=after(double,call("Actor","K2_DestroyActor",self=second_actor))
cached,paired=branch(join(double,single),read_item("CryptOpenDoorways",idx))
paired=crypt_set_item(paired,"CryptDoorKeepers",idx,first_actor)
paired=crypt_set_item(paired,"CryptDoorLevels",idx,first_package)
paired=crypt_set_item(paired,"CryptDoorPeers",idx,second_package)
paired=crypt_set_item(paired,"CryptOpenDoorways",idx,"true")
paired=crypt_note_seam(paired,"CryptDoorPaired",idx)

# A late stock spawn may bring a second wall. Remove it only after verifying
# the keeper, and only at the same seam in one of the two owner levels.
neighbors_at_seam=foreach(join(cached,paired),get("CryptConnectors"))
neighbor=neighbors_at_seam,"Array Element"
extra,_=branch((neighbors_at_seam,"LoopBody"),valid(neighbor))
_,extra=branch(extra,equal(keeper,neighbor))
extra,_=branch(extra,crypt_near(position(neighbor),where,70))
extra,_=branch(extra,crypt_bool("BooleanOR",A=equal(crypt_current_level(neighbor),first_level),
                                B=equal(crypt_current_level(neighbor),second_level)))
extra=after(extra,call("Actor","K2_DestroyActor",self=neighbor))
crypt_note_seam(extra,"CryptDoorLateDuplicate",idx)
''')
    put(4316,4316,'''def floor_connector_design(floor):
    name="Id_Props_"+floor+"ModuleConnector"
    return "/Game/DungeonCrawler/Data/Generated/V2/Props/Props/"+name+"."+name

design=value("KismetMathLibrary","SelectString",A=floor_connector_design("Inferno"),
             B=floor_connector_design("Crypt"),bPickA=get("InfernoActive3745"))''')
    put(4324,4324,'''same_level=checked_floor_connector(same_level,created)''')
    put(4334,4334,span(4334,4334).replace('str(3 * len(crypt_seams))','value("KismetMathLibrary","Multiply_IntInt",A=get("PlanDoorCount"),B="3")'))
    put(4594,4597,'initial=update_stairs')
    put(4609,4609,'''placed=after(placed,call(manager_class,"CheckPlanOwner3744",Candidate=stair_actor))
placed=stair_gate(placed,get("PlanLevelOwned"))
_,placed=branch(placed,value("KismetArrayLibrary","Array_Contains",TargetArray=get("PlanEscapeStairs"),ItemToFind=stair_actor))''')
    put(4618,4627,'''placed=append(placed,"PlanEscapeStairs",stair_actor)
placed=stair_path(placed,"CryptStairPlaced",stair_actor)
remaining=value("KismetMathLibrary","Subtract_DoubleDouble",A=get("CryptStairDeadline"),B=now())
timer=call("KismetSystemLibrary","K2_SetTimer",Object=stair_actor,FunctionName="OpenExit",
           Time=value("KismetMathLibrary","FMax",A=remaining,B="0.001"),bLooping="false")
store(after(placed,timer),"CryptStairOpeningRequested","true")''')
    put(4650,4650,'')
    put(4706,4707,'')
    put(4732,4741,'''placed=after(placed,call(manager_class,"CheckPlanOwner3744",Candidate=down_stair))
placed=stair_gate(placed,get("PlanLevelOwned"))''')
    put(4765,4766,'''stairs=foreach(contact,get("PlanEscapeStairs"))
stair_actor=stairs,"Array Element"
contact=stair_gate((stairs,"LoopBody"),phase(6))
_,contact=branch(contact,get("CryptStairActivationPending"))
stair_box=value("Actor","GetComponentByClass",self=stair_actor,ComponentClass="/Script/Engine.BoxComponent")''')
    put(4775,4779,'''_,first_touch=branch(touching,valid(get("CryptStairHelper")))
first_touch=store(store(first_touch,"CryptStair",stair_actor),"CryptStairBox",stair_box)''')
    # The spawn handles are already part of the common set. Release exactly once.
    put(5149,5152,'''grounded=store(grounded,"PreviousFloor3745",get("CryptLayerHandles"))
grounded=after(grounded,call(manager_class,"EndPlanStreaming3744"))
for layer in ("CryptA","CryptD","CryptS"):
    grounded=after(grounded,g.add_set_member_variable_node(layer))''')
    put(5233,5233,'')
    put(5301,5324,'''cells=foreach(portal_update,get("NearbyCryptModules"))
cell=value("KismetStringLibrary","Conv_StringToInt",InString=(cells,"Array Element"))
after((cells,"LoopBody"),call(manager_class,"RefreshPlanPortal3744",CellIndex=cell))
portal_update=cells,"Completed"''')
    put(5409,5411,'''reds=foreach(contact,get("PlanRedNames"))
name=reds,"Array Element"
_,contact=branch((reds,"LoopBody"),value("KismetStringLibrary","EqualEqual_StrStr",A=name,B=""))
after(contact,call(manager_class,"CheckCryptRedPortal",Index=(reds,"Array Index"),ModuleName=name))''')
