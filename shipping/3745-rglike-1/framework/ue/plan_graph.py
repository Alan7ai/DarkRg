# Built inside the local manager by room_adapter.py. Never feed a partial
# floor to the transition, minimap or portal owner.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ReadRoundPlan3744")
_,source=branch(entry(),get("PlanStreaming"))
source = store(source, "PlanReady", "false")
source = store(source,"PlanHallway3744","false")
source = store(source,"CryptHallwayProbes","0")
source = store(source,"CryptHallwayNextProbe","0")
source = after(source,call("KismetArrayLibrary","Array_Clear",TargetArray=get("PlanRoomOwners3744")))
source = store(source, "PlanCellValid", "false")
source = store(source, "PlanDoorValid", "false")
source = store(source, "PlanDoorCount", "0")
source = store(source, "PlanSpawnCell", "-1")
source = after(source,call("KismetArrayLibrary","Array_Clear",TargetArray=get("PlanDoors")))
source = reset_ref(source, "PlanRecord")
source = after(source,call("KismetArrayLibrary","Array_Clear",TargetArray=get("PlanFields")))
window=value("KismetMathLibrary","SelectString",A="DNDInfernoPlan3745",B="DNDRoundPlan3744",
             bPickA=get("InfernoActive3745"))
read = call("GameplayStatics","LoadGameFromSlot",SlotName=window,UserIndex="0")
source, _ = branch(after(source,read),valid((read,"ReturnValue")))
source = after(source,call("KismetSystemLibrary","SetObjectPropertyByName",
                           Object=current_manager(),PropertyName="PlanRecord",Value=(read,"ReturnValue")))
source, _ = branch(source, valid(get("PlanRecord")))
events = g.add_get_member_variable_node("Events",record_class.get_path_name())
wire(events,"self",get("PlanRecord"))
fields = events,"Events"
def item(array,index):
    return call("KismetArrayLibrary","Array_Get",TargetArray=array,Index=index),"Item"
def size_is(array,size):
    return value("KismetMathLibrary","EqualEqual_IntInt",A=value("KismetArrayLibrary","Array_Length",TargetArray=array),B=str(size))
def plan_between(n,lo,hi):
    return value("KismetMathLibrary","InRange_IntInt",Value=n,Min=lo,Max=hi,InclusiveMin="true",InclusiveMax="true")
def length(a):
    return value("KismetArrayLibrary","Array_Length",TargetArray=a)
source, _ = branch(source,plan_between(length(fields),"56","311"))
lower,opening=branch(source,get("InfernoActive3745"))
opening,_=branch(opening,value("KismetStringLibrary","EqualEqual_StrStr",A=item(fields,"0"),B="DND3744.3"))
lower,_=branch(lower,value("KismetStringLibrary","EqualEqual_StrStr",A=item(fields,"0"),B="DND3745.I"))
# The second view is immutable and always belongs to the original plan.
for key,i in (("PlanMatch","1"),("PlanGeneration","2"),("PlanDigest","3")):
    lower,_=branch(lower,value("KismetStringLibrary","EqualEqual_StrStr",A=item(fields,i),B=get(key)))
source=join(opening,lower)
source = store(source,"PlanDoorCount",value("KismetStringLibrary","Conv_StringToInt",InString=item(fields,"54")))
source,_=branch(source,value("KismetMathLibrary","EqualEqual_IntInt",A=get("PlanDoorCount"),
    B=value("KismetMathLibrary","Subtract_IntInt",A=length(fields),B="55")))
for name,idx in (("PlanMatch",1),("PlanGeneration",2),("PlanDigest",3)):
    source = store(source,name,item(fields,str(idx)))
source=store(source,"PlanFields",fields)
rows=foreach(source,get("PlanFields"))
door,_=branch((rows,"LoopBody"),plan_between((rows,"Array Index"),"55","310"))
append(door,"PlanDoors",(rows,"Array Element"))
indexed=store((rows,"Completed"),"PlanReady","true")
after(indexed,call(manager_class,"IndexPlan3744"))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"OpenVisit3744")
live,_=branch(entry(),get("PlanReady"))
live,_=branch(live,valid(get("PlanRecord")))
key=value("KismetStringLibrary","Concat_StrStr",A="DNDOpen3744_",B=get("PlanMatch"))
suffix=value("KismetStringLibrary","Concat_StrStr",A="_",B=get("PlanVisit"))
live=store(live,"PlanVisitOpen",value("KismetStringLibrary","Concat_StrStr",A=key,B=suffix))
after(live,call("GameplayStatics","SaveGameToSlot",SaveGameObject=get("PlanRecord"),
                SlotName=get("PlanVisitOpen"),UserIndex="0"))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CloseVisit3744")
open_exists=call("GameplayStatics","DoesSaveGameExist",SlotName=get("PlanVisitOpen"),UserIndex="0")
active,_=branch(after(entry(),open_exists),(open_exists,"ReturnValue"))
after(active,call("GameplayStatics","DeleteGameInSlot",SlotName=get("PlanVisitOpen"),UserIndex="0"))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ReadRoomSeal3744")
source=store(entry(),"PlanVisitSealed","false")
source,_=branch(source,get("PlanReady"))
source=reset_ref(source,"PlanSealRecord")
seal_exists=call("GameplayStatics","DoesSaveGameExist",SlotName=get("PlanVisitSeal"),UserIndex="0")
source,_=branch(after(source,seal_exists),(seal_exists,"ReturnValue"))
seal=call("GameplayStatics","LoadGameFromSlot",SlotName=get("PlanVisitSeal"),UserIndex="0")
source,_=branch(after(source,seal),valid((seal,"ReturnValue")))
source=after(source,call("KismetSystemLibrary","SetObjectPropertyByName",Object=current_manager(),
    PropertyName="PlanSealRecord",Value=(seal,"ReturnValue")))
source,_=branch(source,valid(get("PlanSealRecord")))
events=g.add_get_member_variable_node("Events",record_class.get_path_name())
wire(events,"self",get("PlanSealRecord"))
fields=events,"Events"
source,_=branch(source,size_is(fields,5))
for i,expected in enumerate(("DNDSEAL3744.1",get("PlanMatch"),get("PlanGeneration"),get("PlanDigest"),get("PlanVisit"))):
    source,_=branch(source,value("KismetStringLibrary","EqualEqual_StrStr",A=item(fields,str(i)),B=expected))
store(source,"PlanVisitSealed","true")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SelectPlanCell3744")
source=store(entry(),"PlanCellValid","false")
source,_=branch(source,get("PlanReady"))
idx=entry()[0],"CellIndex"
source,_=branch(source,value("KismetMathLibrary","InRange_IntInt",Value=idx,Min="0",Max="49",InclusiveMin="true",InclusiveMax="true"))
row=item(get("PlanFields"),value("KismetMathLibrary","Add_IntInt",A=idx,B="4"))
parsed=value("KismetStringLibrary","ParseIntoArray",SourceString=row,Delimiter="|",CullEmptyStrings="false")
source=store(source,"PlanCellFields",parsed)
source,_=branch(source,size_is(get("PlanCellFields"),22))
def field(k):
    return item(get("PlanCellFields"),str(k))
for key,k in (("PlanInstance",0),("PlanA",1),("PlanD",2),("PlanS",3),("PlanMap",8),
              ("PlanColor",9),("PlanMarker",10),("PlanMarkerLayer",11),("PlanSpawn",15),("PlanDown",16),
              ("PlanMarkerClass",18),("PlanSpawnLayer",19),("PlanNav",20),("PlanNeighbors",21)):
    source=store(source,key,field(k))
for key,k in (("PlanX",4),("PlanY",5),("PlanZ",6),("PlanYaw",7),("PlanBoss",12),("PlanMonster",13),("PlanChest",14),("PlanIndex",17)):
    source=store(source,key,value("KismetStringLibrary","Conv_StringToInt",InString=field(k)))
source,_=branch(source,value("KismetMathLibrary","InRange_IntInt",Value=get("PlanIndex"),Min="0",Max="24",InclusiveMin="true",InclusiveMax="true"))
store(source,"PlanCellValid","true")

# The existing UpdateCryptLayer handles retries and checks the exact UE
# streaming handle. Give each module four stable slots (A, D, S and nav).
# A manager may switch owners only after the previous owner released them.
def plan_eq(name,literal):
    return value("KismetStringLibrary","EqualEqual_StrStr",A=get(name),B=literal)

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"IndexPlan3744")
source=after(entry(),call("KismetArrayLibrary","Array_Resize",TargetArray=get("PlanRoomOwners3744"),Size="50"))
source=after(source,call("KismetArrayLibrary","Array_Clear",TargetArray=get("PlanRedNames")))
source=after(source,call("KismetArrayLibrary","Array_Resize",TargetArray=get("PlanRedNames"),Size="25"))
rows=foreach(source,get("PlanFields"))
idx=rows,"Array Index"
source,_=branch((rows,"LoopBody"),plan_between(idx,"4","53"))
cell=value("KismetMathLibrary","Subtract_IntInt",A=idx,B="4")
source=after(source,call(manager_class,"SelectPlanCell3744",CellIndex=cell))
source,bad_cell=branch(source,get("PlanCellValid"))
store(bad_cell,"PlanReady","false")
# The bridge writes world X + 5*Y order for both floors, after rotation.
source=crypt_set_item(source,"PlanRoomOwners3744",cell,get("PlanIndex"))
source,_=branch(source,plan_between(idx,"29","53"))
hall,other=branch(source,plan_eq("PlanNav","/Game/DNDLocal/LowerFloor/L_CryptHallwayNav3742"))
# Same transform as streamed A/D/S and the two-way navigation link.
origin=value("KismetMathLibrary","MakeVector",X=get("PlanX"),Y=get("PlanY"),Z=get("PlanZ"))
yaw=value("KismetMathLibrary","MakeRotator",Yaw=get("PlanYaw"),Roll="0",Pitch="0")
room=value("KismetMathLibrary","MakeTransform",Location=origin,Rotation=yaw)
center=value("KismetMathLibrary","MakeVector",X="-1130.359",Y="-735.708",Z="-190")
hall=store(hall,"PlanHallwayCenter3744",value("KismetMathLibrary","TransformLocation",T=room,Location=center))
source=join(store(hall,"PlanHallway3744","true"),other)
red,other=branch(source,plan_eq("PlanColor","red"))
red=crypt_set_item(red,"PlanRedNames",get("PlanIndex"),get("PlanInstance"))
_,spawn=branch(join(red,other),plan_eq("PlanSpawn","-"))
store(spawn,"PlanSpawnCell",cell)
_,bad=branch((rows,"Completed"),plan_between(get("PlanSpawnCell"),"25","49"))
store(bad,"PlanReady","false")

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CheckPlanOwner3744")
source=store(entry(),"PlanLevelOwned","false")
candidate=entry()[0],"Candidate"
source,_=branch(source,valid(candidate))
loop=foreach(source,get("CryptLayerHandles"))
handle=loop,"Array Element"
source,_=branch((loop,"LoopBody"),valid(handle))
source,_=branch(source,equal(value("Actor","GetLevel",self=candidate),
    value("LevelStreaming","GetLoadedLevel",self=handle)))
store(source,"PlanLevelOwned","true")

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SelectPlanDoor3744")
idx=entry()[0],"DoorIndex"
source=store(entry(),"PlanDoorValid","false")
source,_=branch(source,get("PlanReady"))
source,_=branch(source,plan_between(idx,"0",value("KismetMathLibrary","Subtract_IntInt",A=get("PlanDoorCount"),B="1")))
parsed=value("KismetStringLibrary","ParseIntoArray",SourceString=read_item("PlanDoors",idx),Delimiter="|",CullEmptyStrings="false")
source=store(source,"PlanDoorFields",parsed)
source,_=branch(source,size_is(get("PlanDoorFields"),7))
for key,k in (("PlanFirst",0),("PlanSecond",1),("PlanDoorX",4),("PlanDoorY",5),("PlanDoorZ",6)):
    source=store(source,key,value("KismetStringLibrary","Conv_StringToInt",InString=read_item("PlanDoorFields",str(k))))
for key,k in (("PlanFirstMarker",2),("PlanSecondMarker",3)):
    source=store(source,key,read_item("PlanDoorFields",str(k)))
for key in ("PlanFirst","PlanSecond"):
    source,_=branch(source,plan_between(get(key),"0","24"))
_,source=branch(source,value("KismetMathLibrary","EqualEqual_IntInt",A=get("PlanFirst"),B=get("PlanSecond")))
for key in ("PlanFirstMarker","PlanSecondMarker"):
    _,source=branch(source,plan_eq(key,""))
_,source=branch(source,plan_eq("PlanFirstMarker","-"))
store(source,"PlanDoorValid","true")

door_arrays=("CryptOpenDoorways","CryptDoorKeepers","CryptDoorLevels","CryptDoorPeers","CryptDoorPathStatus")
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"BeginPlanStreaming3744")
source,_=branch(entry(),get("PlanReady"))
_,source=branch(source,get("CryptStarted"))
_,source=branch(source,get("PlanStreaming"))
for array in stream_fields:
    source,_=branch(source,size_is(get(array),0))
for array in stream_fields:
    source=after(source,call("KismetArrayLibrary","Array_Resize",TargetArray=get(array),Size="100"))
for array in ("CryptPortalGates","CryptPortalTouchLatched","CryptPortalOpenObserved"):
    source=after(source,call("KismetArrayLibrary","Array_Resize",TargetArray=get(array),Size="25"))
for array in door_arrays:
    source=after(source,call("KismetArrayLibrary","Array_Resize",TargetArray=get(array),Size=get("PlanDoorCount")))
source=store(source,"ActivePlanDigest",get("PlanDigest"))
source=store(source,"PlanStreaming","true")
legacy_path="/Game/DungeonCrawler/Props/Common/FloorPortal/BP_FloorPortal.BP_FloorPortal_C"
legacy_ref=value("KismetSystemLibrary","MakeSoftClassPath",PathString=legacy_path)
legacy_load=call("KismetSystemLibrary","LoadClassAsset_Blocking",AssetClass=value(
    "KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",SoftClassPath=legacy_ref))
# The marker class is supplied by the game, not the editor fixture.
load_legacy,_=branch(source,valid(get("Traveler")))
after(after(load_legacy,legacy_load),call("KismetSystemLibrary","SetClassPropertyByName",
    Object=current_manager(),PropertyName="CryptLegacyPortalMarkerClass",Value=(legacy_load,"ReturnValue")))

def select_stream_cell():
    cell=entry()[0],"CellIndex"
    source,_=branch(entry(),get("PlanStreaming"))
    source,_=branch(source,plan_eq("PlanDigest",get("ActivePlanDigest")))
    source,_=branch(source,value("KismetMathLibrary","InRange_IntInt",Value=cell,Min="25",Max="49",InclusiveMin="true",InclusiveMax="true"))
    source=after(source,call(manager_class,"SelectPlanCell3744",CellIndex=cell))
    source,_=branch(source,get("PlanCellValid"))
    return source

def stream_slot(layer):
    return value("KismetMathLibrary","Add_IntInt",A=value("KismetMathLibrary","Multiply_IntInt",
                 A=get("PlanIndex"),B="4"),B=str(layer))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"StreamPlanCell3744")
source=select_stream_cell()
coords=value("KismetMathLibrary","MakeVector",X=get("PlanX"),Y=get("PlanY"),Z=get("PlanZ"))
facing=value("KismetMathLibrary","MakeRotator",Yaw=get("PlanYaw"),Roll="0",Pitch="0")
for i,layer in enumerate(("PlanA","PlanD","PlanS","PlanNav")):
    if i==3:
        _,source=branch(source,plan_eq(layer,"-"))
    source=after(source,call(manager_class,"UpdateCryptLayer",Index=stream_slot(i),Path=get(layer),
                            Location=coords,Rotation=facing,Time=now()))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RefreshPlanPortal3744")
source=select_stream_cell()
source,_=branch(source,phase(6))
source,_=branch(source,value("Actor","HasAuthority"))
_,source=branch(source,plan_eq("PlanColor","none"))
for i,layer in enumerate(("A","D","S")):
    matches,source=branch(source,plan_eq("PlanMarkerLayer",layer))
    stream=read_item("CryptLayerHandles",stream_slot(i))
    matches,_=unregistered_portal(matches,stream,get("PlanIndex"))
    for kind,cls in (("BP_FloorPortal_C",get("CryptLegacyPortalMarkerClass")),("BP_GameSpawner_C",spawner_class.get_path_name())):
        use, matches=branch(matches,plan_eq("PlanMarkerClass",kind))
        if kind=="BP_FloorPortal_C":
            use,_=branch(use,value("KismetSystemLibrary","IsValidClass",Class=cls))
        actors=call("GameplayStatics","GetAllActorsOfClass",ActorClass=cls)
        use=after(use,actors)
        for color,suffix in (("red","Down"),("blue","Escape")):
            color_source,use=branch(use,plan_eq("PlanColor",color))
            asset_id="Id_Props_PedestalPortalScroll"+suffix
            path="/Game/DungeonCrawler/Data/Generated/V2/Props/Props/"+asset_id+"."+asset_id
            after(color_source,call(manager_class,"UpdateCryptPortal",Index=get("PlanIndex"),
                 ModuleName=get("PlanInstance"),PortalStream=stream,Candidates=(actors,"OutActors"),
                 MarkerName=get("PlanMarker"),PropsPath=path,PortalClassName="BP_PedestalPortalScroll"+suffix+"_C",
                 IsRed=str(color=="red").lower()))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ScanFloorConnectors3745")
for edge,cls in floor_connector_branches(entry()):
    scan=call("GameplayStatics","GetAllActorsOfClass",ActorClass=cls.get_path_name())
    store(after(edge,scan),"CryptConnectors",(scan,"OutActors"))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RefreshPlanDoors3744")
source,_=branch(entry(),get("PlanStreaming"))
source,_=branch(source,plan_eq("PlanDigest",get("ActivePlanDigest")))
source,_=branch(source,phase(6))
source,_=branch(source,valid(get("Traveler")))
source,_=branch(source,crypt_bool("GreaterEqual_DoubleDouble",A=now(),B=get("CryptNextDoorCheck")))
source=store(source,"CryptNextDoorCheck",crypt_bool("Add_DoubleDouble",A=now(),B="1.0"))
source=after(source,call(manager_class,"ScanFloorConnectors3745"))
scan=call("GameplayStatics","GetAllActorsOfClass",ActorClass=spawner_class.get_path_name())
source=store(after(source,scan),"CryptConnectorMarkers",(scan,"OutActors"))
rows=foreach(source,get("PlanDoors"))
idx=rows,"Array Index"
source=after((rows,"LoopBody"),call(manager_class,"SelectPlanDoor3744",DoorIndex=idx))
source,_=branch(source,get("PlanDoorValid"))
def plan_door_stream(key):
    return read_item("CryptLayerHandles",value("KismetMathLibrary","Multiply_IntInt",A=get(key),B="4"))
first,second=plan_door_stream("PlanFirst"),plan_door_stream("PlanSecond")
_,source=branch(source,equal(first,second))
# Only pair rows backed by two currently visible, distinct A levels.
source,first_level=crypt_stream_ready(source,first)
source,second_level=crypt_stream_ready(source,second)
_,source=branch(source,equal(first_level,second_level))
pos=value("KismetMathLibrary","MakeVector",X=get("PlanDoorX"),Y=get("PlanDoorY"),Z=get("PlanDoorZ"))
after(source,call(manager_class,"OpenCryptDoorway",DoorIndex=idx,FirstMarker=get("PlanFirstMarker"),
    SecondMarker=get("PlanSecondMarker"),PairUsesTwoConnectors=value("KismetMathLibrary","Not_PreBool",A=plan_eq("PlanSecondMarker","-")),
    DoorLocation=pos,First=first,Second=second))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"EndPlanStreaming3744")
source,_=branch(entry(),get("PlanStreaming"))
source=store(source,"PlanStreaming","false")
source=after(source,call(manager_class,"ReleaseCryptNeighbors"))
store(source,"ActivePlanDigest","")
