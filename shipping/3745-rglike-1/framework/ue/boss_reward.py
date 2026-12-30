"""Attach per-room boss observation to the existing local transit manager."""
from pathlib import Path


def install(source):
    def before(anchor, block):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, block + "\n" + anchor)

    before('    "IdentityPawnClass3744": L.get_class_reference_type(u.Actor),', '''
    **{"Boss"+x+"3745":L.get_basic_type_by_name("string") for x in
       ("RuinsD","LowerD","Room","Key")},
    **{"Boss"+x+"3745":L.get_struct_type(u.Vector.static_struct()) for x in
       ("RuinsCenter","LowerCenter","Origin")},
    "BossSubject3745":L.get_object_reference_type(u.Actor),
    "BossAbility3745":L.get_object_reference_type(u.AbilitySystemComponent),
    "BossDoorBase3745":L.get_class_reference_type(u.Actor),
    "BossDefeated3745":L.get_basic_type_by_name("bool"),
    "BossLowerIndex3745":L.get_basic_type_by_name("int"),
    "BossNextSearch3745":L.get_basic_type_by_name("real"),
    "BossNotes3745":L.get_basic_type_by_name("int"),
    "BossDoorsSeen3745":L.get_array_type(L.get_basic_type_by_name("string")),''')
    before('L.add_function_graph(bp, "ObserveActorIdentity3744")', '''
for proc in ("PollBossReward3745", "FindBossSubject3745", "CheckBossLife3745",
             "GrantBossReward3745", "ScanBossDoors3745", "NoteBossReward3745"):
    L.add_function_graph(bp,proc)
for proc in ("CheckBossLife3745", "GrantBossReward3745", "NoteBossReward3745"):
    boss_fn=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,proc)
    boss_fn.add_graph_input_parameter("Subject",L.get_object_reference_type(u.Actor))
boss_fn.add_graph_input_parameter("Stage",L.get_basic_type_by_name("string"))
''')
    # Use the same transformed world origin that gets passed to LoadLevelInstance.
    # LowerCenter is replaced by the Inferno plan when the second visit is sealed.
    before('source=after(source,call("KismetArrayLibrary","Array_Clear",TargetArray=get("PlanRedNames")))', '''
source=store(source,"BossRuinsD3745","")
source=store(source,"BossLowerD3745","")''')
    before('source=crypt_set_item(source,"PlanRoomOwners3744",cell,get("PlanIndex"))', '''
boss_row,ordinary_row=branch(source,crypt_bool("EqualEqual_IntInt",A=get("PlanBoss"),B="1"))
boss_above,boss_below=branch(boss_row,crypt_bool("Less_IntInt",A=idx,B="29"))
def cache_boss_room(flow,floor):
    if floor=="Lower":
        flow=store(flow,"BossLowerIndex3745",get("PlanIndex"))
    flow=store(flow,"Boss"+floor+"D3745",get("PlanD"))
    return store(flow,"Boss"+floor+"Center3745",
        value("KismetMathLibrary","MakeVector",X=get("PlanX"),Y=get("PlanY"),Z=get("PlanZ")))
source=join(ordinary_row,cache_boss_room(boss_above,"Ruins"),cache_boss_room(boss_below,"Lower"))
''')
    before('    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))', '''
    bound=after(bound,call("KismetSystemLibrary","K2_SetTimer",FunctionName="PollBossReward3745",
        Time="0.25",bLooping="true",bMaxOncePerFrame="true"))''')
    for flow,anchor in (("    dead",'    dead=store(dead,"FallStart3744",now())'),
                        ("end_retirement",'end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))')):
        before(anchor,flow+'=after('+flow.strip()+',call("KismetSystemLibrary","K2_ClearTimer",FunctionName="PollBossReward3745"))')
    before('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
           Path(__file__).with_name("boss_graph.py").read_text(encoding="utf-8"))
    return source
