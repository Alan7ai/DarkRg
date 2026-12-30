"""Check an ordinary dungeon guard on its first lifecycle registration."""


def insert_before(source, anchor, addition):
    if source.count(anchor) != 1:
        raise ValueError(f"Expected one guard registration anchor: {anchor!r}")
    return source.replace(anchor, addition + anchor)


def wire_range_registration(source):
    return insert_before(source, '    eligible=chain(eligible,arr("AddUnique",get("Controllers"),ai))', '''\
    shield,other_monster=branch(eligible,pure("KismetStringLibrary","StartsWith",
        SourceString=class_path(pawn),
        InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/"))
    shield,transit_missing=branch(shield,valid(get("RangeTransit3744")))
    queued=chain(shield,fun(transit.get_path_name(),"QueueSpawnGuardShield3745",
        self=get("RangeTransit3744"),Subject=pawn))
    eligible=join(queued,other_monster,transit_missing)
''')


def install(source):
    return insert_before(
        insert_before(source, '\nassert L.compile_blueprint(bp)\n', _DECLARE),
        'assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
        _BODY,
    )


_DECLARE = '''
assert L.add_member_variable(bp,"SpawnGuardPending3745",L.get_array_type(L.get_object_reference_type(u.Pawn)))
assert L.add_member_variable(bp,"SpawnGuardDeadlines3745",L.get_array_type(L.get_basic_type_by_name("real")))
assert L.add_member_variable(bp,"SpawnGuardPollCount3745",L.get_basic_type_by_name("int"))
L.add_function_graph(bp,"QueueSpawnGuardShield3745")
spawn_guard_queue = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"QueueSpawnGuardShield3745")
spawn_guard_queue.add_graph_input_parameter("Subject",L.get_object_reference_type(u.Pawn))
L.add_function_graph(bp,"PollSpawnGuardShields3745")
'''


_BODY = '''
def schedule_spawn_guard_poll(source):
    return after(source,call("KismetSystemLibrary","K2_SetTimer",
        FunctionName="PollSpawnGuardShields3745",Time="0.25",bLooping="false"))


def spawn_guard_length():
    return value("KismetArrayLibrary","Array_Length",TargetArray=get("SpawnGuardPending3745"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"QueueSpawnGuardShield3745")
guard = entry()[0],"Subject"
queued,_ = branch(entry(),valid(guard))
_,queued = branch(queued,get("EndingRound3744"))
_,queued = branch(queued,value("KismetArrayLibrary","Array_Contains",
    TargetArray=get("SpawnGuardPending3745"),ItemToFind=guard))
queued = after(queued,call(manager_class,"CheckSpawnGuardShield3745",Subject=guard))
_,queued = branch(queued,get("SpawnGuardShieldReady3745"))
first,others = branch(queued,value("KismetMathLibrary","EqualEqual_IntInt",A=spawn_guard_length(),B="0"))
first = schedule_spawn_guard_poll(first)
queued = append(join(first,others),"SpawnGuardPending3745",guard)
append(queued,"SpawnGuardDeadlines3745",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="3.0"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PollSpawnGuardShields3745")
ending,poll = branch(entry(),get("EndingRound3744"))
for field in ("SpawnGuardPending3745","SpawnGuardDeadlines3745"):
    ending = after(ending,call("KismetArrayLibrary","Array_Clear",TargetArray=get(field)))
poll = store(poll,"SpawnGuardPollCount3745",spawn_guard_length())
# Iterate the live arrays backwards so removal cannot shift a pending earlier index.
last = value("KismetMathLibrary","Subtract_IntInt",A=get("SpawnGuardPollCount3745"),B="1")
pending = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop")
wire(pending,"FirstIndex","0")
wire(pending,"LastIndex",last)
after(poll,pending,"execute")
index = value("KismetMathLibrary","Subtract_IntInt",A=last,B=(pending,"Index"))
guard = call("KismetArrayLibrary","Array_Get",TargetArray=get("SpawnGuardPending3745"),Index=index),"Item"
deadline = call("KismetArrayLibrary","Array_Get",TargetArray=get("SpawnGuardDeadlines3745"),Index=index),"Item"
present,invalid = branch((pending,"LoopBody"),valid(guard))
present,expired = branch(present,value("KismetMathLibrary","Less_DoubleDouble",A=now(),B=deadline))
present = after(present,call(manager_class,"CheckSpawnGuardShield3745",Subject=guard))
ready,_ = branch(present,get("SpawnGuardShieldReady3745"))
remove = join(ready,invalid,expired)
for field in ("SpawnGuardPending3745","SpawnGuardDeadlines3745"):
    remove = after(remove,call("KismetArrayLibrary","Array_Remove",TargetArray=get(field),IndexToRemove=index))
more,_ = branch((pending,"Completed"),value("KismetMathLibrary","Greater_IntInt",A=spawn_guard_length(),B="0"))
schedule_spawn_guard_poll(more)
'''
