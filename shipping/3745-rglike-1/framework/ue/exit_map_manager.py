"""Extend the existing HUD mount with this round's read-only exit locations."""


def attach_exit_maps(source):
    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise RuntimeError(f"Exit map hook changed: {old}")
        source = source.replace(old, new)

    replace('    "PlanRecord": L.get_object_reference_type(record_class),', '''
    "ExitRecord3745": L.get_object_reference_type(record_class),
    "ExitRows3745": L.get_array_type(L.get_basic_type_by_name("string")),
    "PlanRecord": L.get_object_reference_type(record_class),''')
    replace('L.add_function_graph(bp,"ReadRoundPlan3744")', '''
L.add_function_graph(bp,"ReadRoundPlan3744")
L.add_function_graph(bp,"ReadExitMap3745")
L.add_function_graph(bp,"UpdateRuinsMap3745")''')
    # Both lower-floor views carry the same round identity. The optional map
    # slot never changes PlanReady or participates in the descent/seal check.
    replace('after(indexed,call(manager_class,"IndexPlan3744"))', '''
indexed=after(indexed,call(manager_class,"IndexPlan3744"))
after(indexed,call(manager_class,"ReadExitMap3745"))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ReadExitMap3745")
source=after(entry(),call("KismetArrayLibrary","Array_Clear",TargetArray=get("ExitRows3745")))
source=reset_ref(source,"ExitRecord3745")
source,_=branch(source,get("PlanReady"))
exists=call("GameplayStatics","DoesSaveGameExist",SlotName="DNDExitMap3745",UserIndex="0")
source,_=branch(after(source,exists),(exists,"ReturnValue"))
read=call("GameplayStatics","LoadGameFromSlot",SlotName="DNDExitMap3745",UserIndex="0")
source,_=branch(after(source,read),valid((read,"ReturnValue")))
source=after(source,call("KismetSystemLibrary","SetObjectPropertyByName",
    Object=current_manager(),PropertyName="ExitRecord3745",Value=(read,"ReturnValue")))
source,_=branch(source,valid(get("ExitRecord3745")))
events=g.add_get_member_variable_node("Events",record_class.get_path_name())
wire(events,"self",get("ExitRecord3745"))
fields=events,"Events"
source,_=branch(source,plan_between(length(fields),"5","154"))
for index,expected in enumerate(("DNDEXITS3745.1",get("PlanMatch"),get("PlanGeneration"),get("PlanDigest"))):
    source,_=branch(source,value("KismetStringLibrary","EqualEqual_StrStr",A=item(fields,str(index)),B=expected))
store(source,"ExitRows3745",fields)
''')
    # Ruins has no active lower-floor tick. Keep the native map, player
    # marker, fog, room labels and input. The transparent surface reuses
    # the existing bounds, HUD ownership, clipping and teardown paths.
    replace('after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",', '''
begin_ready=after(begin_ready,call("KismetSystemLibrary","K2_SetTimer",
    FunctionName="UpdateRuinsMap3745",Time="0.05",bLooping="true",bMaxOncePerFrame="true"))
after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",''')
    replace('start = tick_enabled(start, True)', '''
start = after(start,call(L.generated_class(bp).get_path_name(),"CloseCryptMaps"))
start = tick_enabled(start, True)''')
    replace('end_restored_gc = after(end_retirement,', '''
end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="UpdateRuinsMap3745"))
end_restored_gc = after(end_retirement,''')

    # The transit identity does not exist until RequestDescent. Do not set
    # Traveler or OriginalController merely to draw the Ruins icons.
    start = source.index('g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "MountCryptMap")')
    stop = source.index('g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptMaps")', start)
    mount = source[start:stop]
    mount = mount.replace('get("OriginalController")', 'value("GameplayStatics","GetPlayerController",PlayerIndex="0")')
    mount = mount.replace('get("Traveler")', 'value("GameplayStatics","GetPlayerPawn",PlayerIndex="0")')
    source = source[:start] + mount + source[stop:]
    replace('''g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptMaps")
source, _ = branch(entry(), get("CryptStarted"))''', '''
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"UpdateRuinsMap3745")
ruins,away=branch(entry(),phase(0))
finished,_=branch(away,get("PlanStreaming"))
after(finished,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="UpdateRuinsMap3745"))
_,ruins=branch(ruins,get("EndingRound3744"))
ruins,_=branch(ruins,get("PlanReady"))
ruins,_=branch(ruins,value("KismetMathLibrary","Greater_IntInt",
    A=value("KismetArrayLibrary","Array_Length",TargetArray=get("ExitRows3745")),B="4"))
after(ruins,call(manager_class,"UpdateCryptMaps"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptMaps")
ruins,source = branch(entry(), phase(0))
source, _ = branch(source, get("CryptStarted"))''')
    replace('tick_enabled(closed, False)\nboth_mounted =', '''tick_enabled(closed, False)
ruins,_=branch(ruins,valid(player))
ruins,_=branch(ruins,equal(player,get("RoundPawn3744")))
ruins,_=branch(ruins,equal(value("GameplayStatics","GetPlayerController",PlayerIndex="0"),get("RoundController3744")))
owned=join(owned,ruins)
both_mounted =''')
    # Limit class scans even when the native full map isn't constructed yet.
    replace('bind, skip = branch(mounted, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("CryptMapNextBind")))\nbind = join(bind, seeking)',
            '''bind, skip = branch(join(mounted,seeking), value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("CryptMapNextBind")))''')
    return source
