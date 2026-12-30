"""Choose authored monster branches in an unloaded-to-visible D level transition.

Names are FName display strings (not export indices). qa/population/check.py
rebuilds these groups from the pinned D levels' component attachment trees.
A nested tuple is one whole branch. BP_GameObjectLinker is never a sampler.
"""
from itertools import combinations
import json
from pathlib import Path

# (group object suffix, draw count, candidates). Untouched group defaults draw
# once. Both bat groups serialize a distinct count of two. No proximity rules.
GROUPS = {
    "Bloodyfalls": [(1, 2, (63, 64, 65, 66)), (4, 1, (67, 68, 69, 70))],
    "ConectorDoubleBridge": [
        (1, 1, (19, 25)),
        (2, 1, (("BP_GameSpawner7_28", "BP_GameSpawner8_29"),
                ("BP_GameSpawner5_26", "BP_GameSpawner6_27")))],
    "Doomcage": [(0, 1, (104, 105, 106, 108))],
    "Drain": [(1, 1, (25, 49)), (2, 1, (26, 27))],  # statue or its decoy
    "Hellcrossbridge": [(0, 1, (41, 79))],
    "Hellwind": [(11, 1, (22, 23))],
    "InfernoColumns": [(0, 1, (36, 38))],
    "InfernoGate": [("BP_SingleGameSpawnerGroup_C_1", 1, (36, 37))],
    "Judgementroad": [(4, 1, (60, 61)), (5, 1, ((59, 91), (94, 95)))],
    "Obelisk": [(0, 2, (23, 25, 26, 27)), (1, 1, (18, 20, 21, 22))],
}


def _name(suffix, kind="BP_GameSpawner_C"):
    return f"{kind}_{suffix}" if isinstance(suffix, int) else suffix


def options(group):
    suffix, draw, candidates = group
    branches = [tuple(_name(member) for member in (x if isinstance(x, tuple) else (x,)))
                for x in candidates]
    members = [name for branch in branches for name in branch]
    assert 0 < draw < len(branches) and len(set(members)) == len(members)
    choices = [",".join(name for branch in chosen for name in branch)
               for chosen in combinations(branches, draw)]
    return _name(suffix, "BP_GameSpawnerGroup_C"), ",".join(members), ";".join(choices)


def catalog():
    markers = Path(__file__).resolve().parents[1] / "layout/inferno-markers.json"
    rooms = json.loads(markers.read_text(encoding="utf-8-sig"))
    return {rooms["Id_DungeonModule_" + room]["D"]["path"]:
            tuple(options(group) for group in groups) for room, groups in GROUPS.items()}


CATALOG = catalog()
PACKAGES = tuple(CATALOG)


def install(source):
    for anchor, addition in (
        ('    "IdentityPawnClass3744": L.get_class_reference_type(u.Actor),', _FIELDS),
        ('L.add_function_graph(bp, "ObserveActorIdentity3744")', _FUNCTIONS),
        ('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
         _BODY.replace("__GROUPS__", repr(CATALOG))),
    ):
        if source.count(anchor) != 1:
            raise ValueError("Unexpected manager boundary " + anchor)
        source = source.replace(anchor, addition + "\n" + anchor)
    return source


_FIELDS = """
    **{"Population"+field+"3745":L.get_array_type(L.get_basic_type_by_name("string"))
        for field in ("Keys", "Selections", "Keep")},
    "PopulationMarkers3745":L.get_array_type(L.get_object_reference_type(u.Actor)),
    "PopulationRemoved3745":L.get_basic_type_by_name("int"),
"""

_FUNCTIONS = """
for pop_name in ("FilterInfernoGroups3745", "ChooseInfernoGroup3745"):
    L.add_function_graph(bp, pop_name)
    pop_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, pop_name)
    pop_graph.add_graph_input_parameter("Stream", L.get_object_reference_type(u.LevelStreamingDynamic))
    pop_graph.add_graph_input_parameter("Path", L.get_basic_type_by_name("string"))
for pop_arg in ("GroupName","Members","Selections"):
    pop_graph.add_graph_input_parameter(pop_arg, L.get_basic_type_by_name("string"))
"""

_BODY = """
def build_inferno_population():
    global g
    def arg(name):
        return entry()[0], name

    def split(text, separator):
        return value("KismetStringLibrary","ParseIntoArray",SourceString=text,
                     Delimiter=separator,CullEmptyStrings="true")

    def clear_markers(flow):
        return after(flow,call("KismetArrayLibrary","Array_Clear",TargetArray=get("PopulationMarkers3745")))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FilterInfernoGroups3745")
    flow,_ = branch(entry(), get("InfernoActive3745"))
    flow,_ = branch(flow, get("PlanReady"))
    flow,_ = branch(flow, value("Actor","HasAuthority"))
    flow,_ = branch(flow, valid(arg("Stream")))
    flow,_ = branch(flow, value("LevelStreaming","IsLevelLoaded",self=arg("Stream")))
    _,flow = branch(flow, value("LevelStreaming","IsLevelVisible",self=arg("Stream")))
    instance=value("LevelStreaming","GetLoadedLevel",self=arg("Stream"))
    flow,_=branch(flow,valid(instance))
    flow,_=branch(flow,value("KismetStringLibrary","StartsWith",
        SourceString=hallway_text("object",instance),InPrefix=journal_join_text(arg("Path"),"_LevelInstance_")))
    for package, groups in __GROUPS__.items():
        match,flow = branch(flow,value("KismetStringLibrary","EqualEqual_StrStr",A=arg("Path"),B=package))
        for name, members, selections in groups:
            match=after(match,call(manager_class,"ChooseInfernoGroup3745",Stream=arg("Stream"),
                Path=arg("Path"),GroupName=name,Members=members,Selections=selections))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ChooseInfernoGroup3745")
    level=value("LevelStreaming","GetLoadedLevel",self=arg("Stream"))
    # Resolve all members of this exact group before changing even one marker.
    # No scan of active floors, live pawns or summoned creatures.
    flow=clear_markers(entry())
    flow=store(flow,"PopulationRemoved3745","0")
    flow=after(flow,call("KismetArrayLibrary","Array_Clear",TargetArray=get("PopulationKeep3745")))
    group=panel_find(level,journal_join_text(".",arg("GroupName")))
    flow,no_group=branch(flow,valid(group))
    flow,bad_group=branch(flow,equal(panel_outer(group),level))
    members=split(arg("Members"),",")
    rows=foreach(flow,members)
    obj=panel_find(level,journal_join_text(".",(rows,"Array Element")))
    check,_=branch((rows,"LoopBody"),valid(obj))
    check,typed=cargo_chest_cast(check,obj,spawner_class)
    check,_=branch(check,equal(crypt_current_level(typed),level))
    check,_=branch(check,value("KismetStringLibrary","EqualEqual_StrStr",
        A=value("KismetSystemLibrary","GetObjectName",Object=typed),B=(rows,"Array Element")))
    check,_=branch(check,value("Actor","HasAuthority",self=typed))
    # A child group (including BP_SubGroup) can contain a whole encounter.
    # Require the same parent, either directly or through that one child.
    parent=value("Actor","GetAttachParentActor",self=typed)
    check,_=branch(check,valid(parent))
    direct,nested=branch(check,equal(parent,group))
    nested,_=branch(nested,equal(crypt_current_level(parent),level))
    nested,_=branch(nested,equal(value("Actor","GetAttachParentActor",self=parent),group))
    append(join(direct,nested),"PopulationMarkers3745",typed)
    flow,incomplete=branch((rows,"Completed"),crypt_bool("EqualEqual_IntInt",
        A=floor1_count("PopulationMarkers3745"),B=value("KismetArrayLibrary","Array_Length",TargetArray=members)))

    # Cache the draw, never actor references. A landing retry on a new stream
    # keeps the same outcome for this match, room package and parent group.
    key=journal_join_text(get("PlanMatch"),"/",get("PlanDigest"),"/",arg("Path"),".",arg("GroupName"))
    cached,fresh=branch(flow,crypt_actor_contains("PopulationKeys3745",key))
    choices=split(arg("Selections"),";")
    draw=crypt_bool("RandomInteger",Max=value("KismetArrayLibrary","Array_Length",TargetArray=choices))
    chosen=call("KismetArrayLibrary","Array_Get",TargetArray=choices,Index=draw),"Item"
    fresh=append(fresh,"PopulationSelections3745",chosen)
    fresh=append(fresh,"PopulationKeys3745",key)
    index=value("KismetArrayLibrary","Array_Find",TargetArray=get("PopulationKeys3745"),ItemToFind=key)
    selected=read_item("PopulationSelections3745",index)
    flow=store(join(cached,fresh),"PopulationKeep3745",split(selected,","))
    markers=foreach(flow,get("PopulationMarkers3745"))
    marker=markers,"Array Element"
    check,_=branch((markers,"LoopBody"),valid(marker))
    name=value("KismetSystemLibrary","GetObjectName",Object=marker)
    _,exclude=branch(check,crypt_actor_contains("PopulationKeep3745",name))
    exclude=after(exclude,call("Actor","K2_DestroyActor",self=marker))
    _,removed=branch(exclude,valid(marker))
    store(removed,"PopulationRemoved3745",crypt_bool("Add_IntInt",A=get("PopulationRemoved3745"),B="1"))

    note=join(no_group,bad_group,incomplete,(markers,"Completed"))
    note=clear_markers(note)
    note,_=branch(note,valid(get("IdentityRecord3744")))
    note,_=branch(note,plan_eq("IdentityMatch3744",get("PlanMatch")))
    identity_record(note,"InfernoPopulation3745",identity_common()+(
        ("level",hallway_text("object",level)),("group",arg("GroupName")),
        ("members",arg("Members")),
        ("keep",value("KismetStringLibrary","JoinStringArray",SourceArray=get("PopulationKeep3745"),Separator=",")),
        ("removed",identity_int(get("PopulationRemoved3745"))),
    ))

build_inferno_population()
"""
