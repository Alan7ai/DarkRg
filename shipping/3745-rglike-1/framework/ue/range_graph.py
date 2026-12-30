# Embedded in the 3721 author script. Refresh the immutable 50-cell lookup
# once per scan. Every AI, update-rate and environment branch uses far_position.
def range_owner(x,y):
    inside=alltrue(*(math("InRange_IntInt",Value=n,Min="-2",Max="2",
                          InclusiveMin="true",InclusiveMax="true") for n in (x,y)))
    slot=math("Add_IntInt",A=get("RangeFloor3744"),B=math("Add_IntInt",
        A=math("Add_IntInt",A=x,B="12"),B=math("Multiply_IntInt",A=y,B="5")))
    # Kismet evaluates both arguments of SelectInt, even for out-of-bounds points.
    safe_index=math("SelectInt",A=slot,B="0",bPickA=inside)
    owner=result(fun("KismetArrayLibrary","Array_Get",TargetArray=get("RangeOwners3744"),Index=safe_index),"Item")
    return math("SelectInt",A=owner,B="-1",bPickA=alltrue(inside,get("RangeReady3744")))

def far_position(position):
    x,y=[cell(position,axis) for axis in ("X","Y")]
    same_cell=alltrue(math("EqualEqual_IntInt",A=x,B=get("PlayerCellX")),
                      math("EqualEqual_IntInt",A=y,B=get("PlayerCellY")))
    same_room=alltrue(math("GreaterEqual_IntInt",A=get("RangePlayer3744"),B="0"),
                      math("EqualEqual_IntInt",A=get("RangePlayer3744"),B=range_owner(x,y)))
    limit=math("SelectFloat",A="2560000",B="640000",bPickA=math("BooleanOR",A=same_cell,B=same_room))
    return math("Greater_DoubleDouble",A=math("Vector_DistanceSquared",V1=position,V2=get("PlayerPosition")),B=limit)

def split_range(src,position):
    # K2 Select and BooleanOR evaluate all inputs. Bypass cell math and the
    # room lookup completely outside the only band where they affect range.
    squared=math("Vector_DistanceSquared",V1=position,V2=get("PlayerPosition"))
    distant,rest=branch(src,math("Greater_DoubleDouble",A=squared,B="2560000"))
    band,close=branch(rest,math("Greater_DoubleDouble",A=squared,B="640000"))
    far,near=branch(band,far_position(position))
    return join(distant,far),join(close,near)

def range_batch(src,group,components):
    # A ForEach macro reads the array for length and item access. Connecting
    # GetComponentsByClass directly also re-runs it at each use of the item.
    # Snapshot only for this synchronous loop, never across pawns or scans.
    key="RangeBatch"+group
    body,comp,done=loop(setvar(src,key,components),get(key))
    return body,comp,chain(done,arr("Clear",get(key)))

def range_contains(group,item):
    return pure("BlueprintSetLibrary","Set_Contains",TargetSet=get("RangeIndex"+group),ItemToFind=item)

def range_keep_unique(src,group,item):
    # Preserve first-seen order for the two groups that used Array_AddUnique.
    seen="RangeSeen"+group
    duplicate,new=branch(src,pure("BlueprintSetLibrary","Set_Contains",TargetSet=get(seen),ItemToFind=item))
    new=chain(new,fun("BlueprintSetLibrary","Set_Add",TargetSet=get(seen),NewItem=item))
    return join(duplicate,chain(new,arr("Add",get("Kept"+group),item)))

def range_index(src,group,restore_all):
    # During collection the index reflects Owned from the previous scan. All
    # collection is finished before reconciliation. Switch to Kept now, so
    # the very same index will match Owned when the original loop commits.
    index="RangeIndex"+group
    src=chain(src,fun("BlueprintSetLibrary","Set_Clear",TargetSet=get(index)))
    if group in trial_components:
        src=chain(src,fun("BlueprintSetLibrary","Set_Clear",TargetSet=get("RangeSeen"+group)))
    if restore_all:
        return src
    return chain(src,fun("BlueprintSetLibrary","Set_AddItems",TargetSet=get(index),NewItems=get("Kept"+group)))

def update_range(src):
    src=chain(src,fun(L.generated_class(bp).get_path_name(),"RefreshRange3744"))
    return setvar(src,"RangePlayer3744",range_owner(get("PlayerCellX"),get("PlayerCellY")))

def range_entry():
    return next(n for n in g.list_all_nodes() if isinstance(n,u.K2Node_FunctionEntry))

def range_read(key):
    return get(key,transit.get_path_name(),get("RangeTransit3744"))

event_page=g
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RefreshRange3744")
ready=setvar(range_entry(),"RangeReady3744","false")
ready=setvar(ready,"RangeFloor3744","0")
ready=chain(ready,fun("KismetArrayLibrary","Array_Resize",TargetArray=get("RangeOwners3744"),Size="50"))
ready,_=branch(ready,valid(get("RangeTransit3744")))
retry,unchanged=branch(ready,alltrue(neg(range_read("PlanReady")),
    math("EqualEqual_IntInt",A=range_read("Phase"),B="0"),
    math("InRange_IntInt",Value=get("Scan"),Min="1",Max="10",InclusiveMin="true",InclusiveMax="true")))
retry=chain(retry,fun(transit.get_path_name(),"ReadRoundPlan3744",self=get("RangeTransit3744")))
ready,_=branch(join(retry,unchanged),range_read("PlanReady"))
ready,_=branch(ready,math("EqualEqual_IntInt",A=result(arr("Length",range_read("PlanRoomOwners3744"))),B="50"))
crypt=alltrue(range_read("PlanStreaming"),math("EqualEqual_IntInt",A=range_read("Phase"),B="6"))
ruins=alltrue(neg(range_read("PlanStreaming")),math("EqualEqual_IntInt",A=range_read("Phase"),B="0"))
ready,_=branch(ready,math("BooleanOR",A=ruins,B=crypt))
ready=setvar(ready,"RangeFloor3744",math("SelectInt",A="25",B="0",bPickA=crypt))
ready=setvar(ready,"RangeOwners3744",range_read("PlanRoomOwners3744"))
setvar(ready,"RangeReady3744","true")

# The commandlet calls exactly the same predicates as the live scan.
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ProbeRange3744")
node=range_entry()
check=setvar(node,"PlayerPosition",result(node,"PlayerPoint"))
for axis in ("X","Y"):
    check=setvar(check,"PlayerCell"+axis,cell(get("PlayerPosition"),axis))
far,near=split_range(update_range(check),result(node,"OtherPoint"))
setvar(far,"RangeFar3744","true")
setvar(near,"RangeFar3744","false")
g=event_page
