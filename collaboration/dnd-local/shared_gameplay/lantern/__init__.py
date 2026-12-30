"""Install after actor_observer in the ordinary and roguelike transit managers."""

_DECL = '''
assert L.add_member_variable(bp,"GroundLanternClass3745",L.get_class_reference_type(u.Actor))
assert L.add_member_variable(bp,"GroundLanternLog3745",L.get_array_type(L.get_basic_type_by_name("string")))
L.add_function_graph(bp,"CheckGroundLanterns3745")
'''

_START = '''
    bound = after(bound,call("KismetSystemLibrary","K2_SetTimer",
        FunctionName="CheckGroundLanterns3745",Time="0.25",bLooping="true",bMaxOncePerFrame="true"))
'''

_RESET = '''
new_match = after(new_match,call("KismetArrayLibrary","Array_Clear",TargetArray=get("GroundLanternLog3745")))
'''

_BODY = '''
def build_ground_lantern3745():
    global g
    previous = g
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CheckGroundLanterns3745")
    flow,_ = branch(entry(),get("PlanReady"))
    _,flow = branch(flow,get("EndingRound3744"))
    flow,_ = branch(flow,value("KismetMathLibrary","BooleanOR",A=phase(0),B=phase(6)))
    player = value("GameplayStatics","GetPlayerPawn",PlayerIndex="0")
    flow,_ = branch(flow,valid(player))
    flow,_ = branch(flow,value("Actor","HasAuthority",self=player))
    # Resolve one class per manager. No hard reference to the game's script
    # package in the standalone editor and no actor or component cache.
    key = "GroundLanternClass3745"
    known,load = branch(flow,value("KismetSystemLibrary","IsValidClass",Class=get(key)))
    path = "/Game/DungeonCrawler/Core/Item/BP_LanternHolder.BP_LanternHolder_C"
    soft = value("KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",
        SoftClassPath=value("KismetSystemLibrary","MakeSoftClassPath",PathString=path))
    resolve = call("KismetSystemLibrary","LoadClassAsset_Blocking",AssetClass=soft)
    loaded,failed = branch(after(load,resolve),value("KismetSystemLibrary","IsValidClass",
        Class=(resolve,"ReturnValue")))
    after(failed,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="CheckGroundLanterns3745"))
    loaded = after(loaded,call("KismetSystemLibrary","SetClassPropertyByName",
        Object=current_manager(),PropertyName=key,Value=(resolve,"ReturnValue")))
    actors = call("GameplayStatics","GetAllActorsOfClass",ActorClass=get(key))
    holders = foreach(after(join(known,loaded),actors),(actors,"OutActors"))
    actor = holders,"Array Element"
    flow,_ = branch((holders,"LoopBody"),valid(actor))
    _,flow = branch(flow,external_hidden(actor))
    _,flow = branch(flow,valid(value("Actor","GetAttachParentActor",self=actor)))
    mesh = value("Actor","GetComponentByClass",self=actor,ComponentClass="/Script/Engine.SkeletalMeshComponent")
    flow,_ = branch(flow,valid(mesh))
    flow,_ = branch(flow,value("SceneComponent","IsVisible",self=mesh))

    def hidden(component):
        node = g.add_get_member_variable_node("bHiddenInGame","/Script/Engine.SceneComponent")
        wire(node,"self",component)
        return node,"bHiddenInGame"

    _,flow = branch(flow,hidden(mesh))
    # Cosmetic holders can have a second, decorative Niagara component.
    # The active flag of the decorative effect is unrelated to the flame.
    systems = value("Actor","K2_GetComponentsByClass",self=actor,ComponentClass="/Script/Engine.FXSystemComponent")
    flames = foreach(flow,systems)
    fx = flames,"Array Element"
    flow,_ = branch((flames,"LoopBody"),valid(fx))
    single = value("KismetMathLibrary","EqualEqual_IntInt",
                   A=value("KismetArrayLibrary","Array_Length",TargetArray=systems),B="1")
    flame = value("KismetStringLibrary","EqualEqual_StrStr",
                  A=value("KismetSystemLibrary","GetObjectName",Object=fx),B="FXSystem")
    flow,_ = branch(flow,value("KismetMathLibrary","BooleanOR",A=single,B=flame))
    burning = value("ActorComponent","IsActive",self=fx)
    lights = foreach(flow,value("Actor","K2_GetComponentsByClass",self=actor,
        ComponentClass="/Script/Engine.PointLightComponent"))
    light = lights,"Array Element"
    flow,_ = branch((lights,"LoopBody"),valid(light))
    prop = g.add_get_member_variable_node("Intensity","/Script/Engine.LightComponentBase")
    wire(prop,"self",light)
    intensity = prop,"Intensity"
    visible = value("SceneComponent","IsVisible",self=light)
    masked = hidden(light)
    # Keep a bounded pre-change sample including inactive/wet holders.
    history = "GroundLanternLog3745"
    sample,skip = branch(flow,get("PlanReady"))
    sample,full = branch(sample,value("KismetMathLibrary","Less_IntInt",
        A=value("KismetArrayLibrary","Array_Length",TargetArray=get(history)),B="96"))
    name = hallway_text("object",light)
    seen,sample = branch(sample,value("KismetArrayLibrary","Array_Contains",TargetArray=get(history),ItemToFind=name))
    sample = append(sample,history,name)
    fields = (("component",name),("burning",hallway_text("bool",burning)),
              ("intensity",hallway_text("real",intensity)),("visible",hallway_text("bool",visible)),
              ("hidden",hallway_text("bool",masked)))
    if "build_rgl_combat" in globals():
        row = crypt_actor_field("GroundLantern3745","time",hallway_text("real",now()))
        for k,v in fields:
            row = crypt_actor_field(row,k,v)
        logged = after(sample,call(L.generated_class(bp).get_path_name(),"QueueSkillTrace3745",Row=row))
    else:
        sample,missing = branch(sample,valid(get("IdentityRecord3744")))
        sample,wrong = branch(sample,plan_eq("IdentityMatch3744",get("PlanMatch")))
        logged = join(missing,wrong,identity_record(sample,"GroundLantern3745",identity_common() + fields))
    flow,_ = branch(join(skip,full,seen,logged),burning)
    flow,_ = branch(flow,value("KismetMathLibrary","Greater_DoubleDouble",A=intensity,B="0"))
    unhide,ok = branch(flow,masked)
    unhide = after(unhide,call("SceneComponent","SetHiddenInGame",self=light,
        NewHidden="false",bPropagateToChildren="false"))
    _,show = branch(join(unhide,ok),visible)
    after(show,call("SceneComponent","SetVisibility",self=light,
        bNewVisibility="true",bPropagateToChildren="false"))
    g = previous

build_ground_lantern3745()
'''


def patch_lantern(source: str) -> str:
    if "CheckGroundLanterns3745" in source:
        raise ValueError("duplicate lantern graph")
    for anchor, block in (
        ('\nassert L.compile_blueprint(bp)\n', _DECL),
        ('    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))', _START),
        ('    dead=store(dead,"FallStart3744",now())',
         '    dead=after(dead,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="CheckGroundLanterns3745"))\n'),
        ('end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))',
         'end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="CheckGroundLanterns3745"))\n'),
        ('new_match = after(new_match, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("IdentitySeen3744")))', _RESET),
        ('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]', _BODY),
    ):
        if source.count(anchor) != 1:
            raise ValueError(f"missing or ambiguous lantern insertion point {anchor!r}")
        source = source.replace(anchor, block + anchor)
    compile(source, "room_graph_3745_lantern.py", "exec")
    return source
