"""Hand the downward stair clock to Crypt before its first streamed level."""


def adapt(edits, span):
    def put(first, last, source):
        assert not any(a <= last and b >= first for a, b in edits), (first, last)
        edits[first, last] = source.rstrip() + "\n"

    seen = ("CryptDownEarlySeen3745", "CryptDownApproachSeen3745",
            "CryptDownReadySeen3745", "CryptDownLateSeen3745")
    put(484, 484, span(484, 484) +
        '    "RuinsDownManagerClass3745": L.get_class_reference_type(u.Actor),\n' + "".join(
        f'    "{name}": L.get_array_type(L.get_object_reference_type(u.Actor)),\n'
        for name in seen))
    put(3797, 3797, f'''for name in {seen!r}:
    source=after(source,call("KismetArrayLibrary","Array_Clear",TargetArray=get(name)))
''' + span(3797, 3797))
    put(641, 641, span(641, 641) + 'L.add_function_graph(bp,"RetireRuinsDownScan3745")\n')
    # State 4 is reached only after the two stable unload observations and a
    # successful checkpoint. The first Crypt LoadLevelInstance follows here.
    put(3483, 3483, span(3483, 3483) + '''
loaded=after(loaded,call(manager_class,"RetireRuinsDownScan3745"))
''')
    put(4583, 4583, '''
# The old stairs actor uses IsValidClass before each of its independent
# class scans. Clear only DownClass, leaving EscapeClass and all tick states
# alone. A soft reference avoids a cyclic import with the bootstrap package.
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RetireRuinsDownScan3745")
retire,_=branch(entry(),floor1_state_is(4))
old_path=value("KismetSystemLibrary","MakeSoftClassPath",
    PathString="/Game/DNDLocal/LowerFloor/BP_DNDStairs3723.BP_DNDStairs3723_C")
old_load=call("KismetSystemLibrary","LoadClassAsset_Blocking",AssetClass=value(
    "KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",SoftClassPath=old_path))
old_class=old_load,"ReturnValue"
retire,missing_class=branch(after(retire,old_load),value("KismetSystemLibrary","IsValidClass",Class=old_class))
retire=after(retire,call("KismetSystemLibrary","SetClassPropertyByName",Object=current_manager(),
    PropertyName="RuinsDownManagerClass3745",Value=old_class))
old_scan=call("GameplayStatics","GetActorOfClass",ActorClass=get("RuinsDownManagerClass3745"))
old_manager=old_scan,"ReturnValue"
retire,missing_actor=branch(after(retire,old_scan),valid(old_manager))
retire=after(retire,call("KismetSystemLibrary","SetClassPropertyByName",
    Object=old_manager,PropertyName="DownClass"))
for edge,state in ((retire,"reset"),(missing_class,"missing-class"),(missing_actor,"missing-instance")):
    recorded,_=branch(edge,valid(get("Record")))
    floor1_record(recorded,"RuinsDownScan3745",state)

def stair_snapshot3745(stair,box,player):
    center=value("SceneComponent","K2_GetComponentLocation",self=box)
    return journal_join_text(hallway_text("object",stair),
        "|time=",hallway_text("real",now()),
        "|deadline=",hallway_text("real",get("CryptStairDeadline")),
        "|pawn=",hallway_text("vector",position(player)),
        "|actor=",hallway_text("vector",position(stair)),
        "|box=",hallway_text("vector",center),
        "|extent=",hallway_text("vector",value("BoxComponent","GetScaledBoxExtent",self=box)),
        "|profile=",value("KismetStringLibrary","Conv_NameToString",InName=value(
            "PrimitiveComponent","GetCollisionProfileName",self=box)),
        "|query=",hallway_text("bool",value("PrimitiveComponent","K2_IsQueryCollisionEnabled",self=box)))

''' + span(4583, 4583))
    put(4752, 4752, span(4752, 4752) + '''
placed=floor1_record(placed,"CryptDownStairScheduled",stair_snapshot3745(down_stair,box,get("Traveler")))
''')
    # Move only the clock check below the early observations. A ready signal
    # requires the actual OpenExit profile and query collision. Neither an
    # observation nor proximity can authorize EnterCryptTransit.
    put(5456, 5457, '_,active=branch(active,get("InfernoActive3745"))')
    put(5465, 5465, span(5465, 5465) + 'contact=stair_gate(contact,component_is_box(box))')
    put(5470, 5487, '''
snapshot=stair_snapshot3745(down_stair,box,player)
def observe_stair_once(edge,seen,field):
    known,first=branch(edge,value("KismetArrayLibrary","Array_Contains",TargetArray=get(seen),ItemToFind=down_stair))
    first=append(first,seen,down_stair)
    return join(known,floor1_record(first,field,snapshot))

profile_open=value("KismetMathLibrary","EqualEqual_NameName",A=profile,B="DCCharacterOverlap")
usable=value("KismetMathLibrary","BooleanAND",A=queriable,B=profile_open)
in_range=value("KismetMathLibrary","LessEqual_DoubleDouble",A=distance,B="350.0")
contact,early=branch(contact,value("KismetMathLibrary","GreaterEqual_DoubleDouble",
                                  A=now(),B=get("CryptStairDeadline")))
opened,early=branch(early,usable)
opened=observe_stair_once(opened,"CryptDownEarlySeen3745","CryptDownStairEarlyOpen")
approach,_=branch(join(opened,early),in_range)
observe_stair_once(approach,"CryptDownApproachSeen3745","CryptDownStairBeforeDeadline")

near,far=branch(contact,in_range)
known,observe=branch(near,value("KismetArrayLibrary","Array_Contains",
    TargetArray=get("CryptDownStairProbeSeen"),ItemToFind=down_stair))
observe=append(observe,"CryptDownStairProbeSeen",down_stair)
saved,unsaved=floor1_save(floor1_record(observe,"CryptDownStairNearProbe",snapshot))
contact,closed=branch(join(far,known,saved,unsaved),usable)
late,_=branch(closed,value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=now(),
    B=value("KismetMathLibrary","Add_DoubleDouble",A=get("CryptStairDeadline"),B="1.0")))
observe_stair_once(late,"CryptDownLateSeen3745","CryptDownStairStillClosed")
contact=observe_stair_once(contact,"CryptDownReadySeen3745","CryptDownStairReady")
''')
