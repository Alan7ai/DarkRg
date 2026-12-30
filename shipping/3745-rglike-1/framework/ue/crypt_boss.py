"""Arm a one-shot filter between ULevel load and actor initialization."""
from pathlib import Path

CRYPT_D = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Center/DarkRitualRoom_01/Crypt_DarkRitualRoom_01_HR_D"


def install(source):
    from inferno_population import PACKAGES
    def insert(anchor, code, *, after=False):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        replacement = anchor + "\n" + code if after else code + "\n" + anchor
        source = source.replace(anchor, replacement)

    insert('    "BossSubject3745":L.get_object_reference_type(u.Actor),', '''
    "GroupStreams3745": L.get_array_type(L.get_object_reference_type(u.LevelStreamingDynamic)),
    "GroupPaths3745": L.get_array_type(L.get_basic_type_by_name("string")),
    "GroupDeadlines3745": L.get_array_type(L.get_basic_type_by_name("real")),
    "CryptChoice3745": L.get_basic_type_by_name("int"),
    "CryptGroupResult3745": L.get_basic_type_by_name("string"),
    "CryptGroupTerrain3745": L.get_basic_type_by_name("string"),
    "CryptGroupGround3745": L.get_basic_type_by_name("string"),''')
    insert('L.add_function_graph(bp, "ObserveActorIdentity3744")', '''
for method in ("HoldGroup3745","PollGroups3745","CheckGroup3745","FilterCryptGroup3745","ChooseCryptBoss3745"):
    L.add_function_graph(bp,method)
def group_params(method, fields):
    graph=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,method)
    for key,kind in fields:
        graph.add_graph_input_parameter(key,kind)
group_stream=L.get_object_reference_type(u.LevelStreamingDynamic)
group_base=[("Stream",group_stream),("Path",L.get_basic_type_by_name("string")),("Slot",L.get_basic_type_by_name("int"))]
group_params("HoldGroup3745",group_base)
group_params("CheckGroup3745",group_base+[("Arch",group_stream),("Scene",group_stream)])
group_params("FilterCryptGroup3745",[("Stream",group_stream)])
''')
    # Initial landing, retries and ordinary streaming all use the same gate.
    for edge in ("loaded","advance","draining"):
        insert(f'    {edge}=store(after({edge},stream),"Crypt"+layer,(stream,"ReturnValue"))',
               f'''    if layer=="D":
        {edge}=after({edge},call(L.generated_class(bp).get_path_name(),"HoldGroup3745",
            Stream=get("CryptD"),Path=get("PlanD"),Slot=get("PlanIndex")))''', after=True)
    insert('set_state(set_layer(accepted, "CryptLayerHandles", (load, "ReturnValue")), requested)',
           '''accepted=after(accepted,call(manager_class,"HoldGroup3745",Stream=(load,"ReturnValue"),
    Path=path,Slot=value("KismetMathLibrary","Divide_IntInt",A=index,B="4")))''')
    insert('failures = [toolate]', '''due=after(due,call(L.generated_class(bp).get_path_name(),"PollGroups3745"))''')
    insert('source=after(active,call(manager_class,"ChooseCryptModules",Location=position(get("Traveler"))))',
           '''active=after(active,call(manager_class,"PollGroups3745"))''')
    insert('handles = foreach(source, get("CryptLayerHandles"))',
           '''for field in ("GroupStreams3745","GroupPaths3745","GroupDeadlines3745"):
    source=after(source,call("KismetArrayLibrary","Array_Clear",TargetArray=get(field)))''')
    body=Path(__file__).with_name("crypt_boss_graph.py").read_text(encoding="utf-8")
    insert('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
           f"ritual_path={CRYPT_D!r}\ngroup_inferno_paths={tuple(PACKAGES)!r}\n"+body)
    return source
