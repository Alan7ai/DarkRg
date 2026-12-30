"""Shared graph authoring for contact with the dungeon's placed SpiderWeb trap."""
WEB = "/Game/DungeonCrawler/Props/Common/Trap/SpiderWeb/BP_SpiderWeb.BP_SpiderWeb_C"
GA = "/Game/DungeonCrawler/Props/Common/Trap/SpiderWeb/GameplayAbility/GA_SpiderWebActivate.GA_SpiderWebActivate_C"
HITBOX = "/Game/DungeonCrawler/Core/GameplayAbilitySystem/Component/BP_DCHitBox.BP_DCHitBox_C"
TAGS = ("Ability.Props.Activate", "State.Props.Activated", "State.Interactable.Deactivated",
        "State.ActorStatus.Debuff.ActionSpeed.SpiderWeb")
MARKER = 'L.add_function_graph(bp,"PollSpiderWeb3745")'


def install(source):
    if MARKER in source:
        if source.count(MARKER) != 1 or BODY not in source:
            raise ValueError("Partial or stale SpiderWeb graph")
        return source

    def before(anchor, block):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError("SpiderWeb expected a single " + anchor)
        source = source.replace(anchor, block + "\n" + anchor)

    before('    "IdentityPawnClass3744": L.get_class_reference_type(u.Actor),', '''
    "WebPrimed3745": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "WebKeep3745": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "WebQuery3745": L.get_basic_type_by_name("bool"),
    "WebClass3745": L.get_class_reference_type(u.Actor),
    "WebOverlap3745": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "WebPrevious3745": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "WebTouch3745": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "WebGranted3745": L.get_basic_type_by_name("bool"),
    "WebActive3745": L.get_basic_type_by_name("bool"),
    "WebSlow3745": L.get_basic_type_by_name("bool"),
    "WebNotes3745": L.get_basic_type_by_name("int"),''')
    before('L.add_function_graph(bp, "ObserveActorIdentity3744")', MARKER + '''
L.add_function_graph(bp,"PrimeSpiderWeb3745")
L.add_function_graph(bp,"NoteSpiderWeb3745")
web_editor=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"NoteSpiderWeb3745")
web_editor.add_graph_input_parameter("Subject",L.get_object_reference_type(u.Actor))
web_editor.add_graph_input_parameter("Stage",L.get_basic_type_by_name("string"))''')
    before('    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))',
           '''    bound=after(bound,call("KismetSystemLibrary","K2_SetTimer",FunctionName="PrimeSpiderWeb3745",
        Time="0.5",bLooping="true",bMaxOncePerFrame="true"))
    bound=after(bound,call("KismetSystemLibrary","K2_SetTimer",FunctionName="PollSpiderWeb3745",
        Time="0.05",bLooping="true",bMaxOncePerFrame="true"))''')
    for prefix, anchor in (("    dead", '    dead=store(dead,"FallStart3744",now())'),
                           ("end_retirement", 'end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))')):
        edge = prefix.strip()
        before(anchor, '\n'.join([prefix+'=after('+edge+',call("KismetSystemLibrary","K2_ClearTimer",FunctionName="PollSpiderWeb3745"))',
              prefix+'=after('+edge+',call("KismetSystemLibrary","K2_ClearTimer",FunctionName="PrimeSpiderWeb3745"))'] +
              [prefix+'=after('+edge+',call("KismetArrayLibrary","Array_Clear",TargetArray=get("'+field+'")))'
               for field in ("WebOverlap3745", "WebPrevious3745", "WebTouch3745", "WebKeep3745", "WebPrimed3745")]))
    before('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]', BODY)
    return source


BODY = '''
def web_note(flow,stage,actor):
    return after(flow,call(manager_class,"NoteSpiderWeb3745",Subject=actor,Stage=stage))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"NoteSpiderWeb3745")
web_log=entry()
if "build_rgl_combat" not in globals():
    web_log,_=branch(web_log,valid(get("IdentityRecord3744")))
    web_log,_=branch(web_log,plan_eq("IdentityMatch3744",get("PlanMatch")))
web_log,_=branch(web_log,crypt_bool("Less_IntInt",A=get("WebNotes3745"),B="40"))
web_log=store(web_log,"WebNotes3745",crypt_bool("Add_IntInt",A=get("WebNotes3745"),B="1"))
web_pawn_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=get("RoundPawn3744"))
web_log,_=branch(web_log,valid(web_pawn_asc))
web_fields=(("stage",(entry()[0],"Stage")),("actor",hallway_text("object",(entry()[0],"Subject"))),
    ("slow",hallway_text("bool",boss_tag(web_pawn_asc,"State.ActorStatus.Debuff.ActionSpeed.SpiderWeb"))))
if "build_rgl_combat" in globals():
    web_row=crypt_actor_field("SpiderWeb3745","time",hallway_text("real",now()))
    for web_key,web_value in web_fields:
        web_row=crypt_actor_field(web_row,web_key,web_value)
    after(web_log,call(manager_class,"QueueSkillTrace3745",Row=web_row))
else:
    identity_record(web_log,"SpiderWeb3745",identity_common()+web_fields)

# The native BeginPlay dispatch belongs before the first Aura overlap.
# Resolve only an already loaded fixed-web class, never scan Actor or load a web.
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PrimeSpiderWeb3745")
web_flow,_=branch(entry(),get("PlanReady"))
_,web_flow=branch(web_flow,get("EndingRound3744"))
web_pawn=get("RoundPawn3744")
web_flow,_=branch(web_flow,valid(web_pawn))
web_flow,_=branch(web_flow,equal(web_pawn,value("GameplayStatics","GetPlayerPawn",PlayerIndex="0")))
web_flow,_=branch(web_flow,value("Actor","HasAuthority",self=web_pawn))
web_player_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=web_pawn)
web_flow,_=branch(web_flow,valid(web_player_asc))
_,web_flow=branch(web_flow,boss_tag(web_player_asc,"Mode.Death"))
web_flow=after(web_flow,call("KismetArrayLibrary","Array_Clear",TargetArray=get("WebKeep3745")))
web_path=value("KismetSystemLibrary","MakeSoftClassPath",PathString="@WEB@")
web_soft=value("KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",SoftClassPath=web_path)
web_class=value("KismetSystemLibrary","Conv_SoftClassReferenceToClass",SoftClass=web_soft)
web_flow,web_unloaded=branch(web_flow,value("KismetSystemLibrary","IsValidClass",Class=web_class))
after(web_unloaded,call("KismetArrayLibrary","Array_Clear",TargetArray=get("WebPrimed3745")))
web_flow,_=branch(web_flow,crypt_bool("ClassIsChildOf",TestClass=web_class,ParentClass="/Script/Engine.Actor"))
web_flow=after(web_flow,call("KismetSystemLibrary","SetClassPropertyByName",
    Object=current_manager(),PropertyName="WebClass3745",Value=web_class))
web_typed=get("WebClass3745")
web_flow,_=branch(web_flow,value("KismetSystemLibrary","IsValidClass",Class=web_typed))
web_flow,_=branch(web_flow,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(web_typed),B="@WEB@"))
web_all=call("GameplayStatics","GetAllActorsOfClass",ActorClass=web_typed)
web_each=foreach(after(web_flow,web_all),(web_all,"OutActors"))
web_actor=web_each,"Array Element"
web_check,_=branch((web_each,"LoopBody"),valid(web_actor))
web_check,_=branch(web_check,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(web_actor)),B="@WEB@"))
web_known,web_check=branch(web_check,crypt_actor_contains("WebPrimed3745",web_actor))
append(web_known,"WebKeep3745",web_actor)
_,web_check=branch(web_check,crypt_actor_contains("WebKeep3745",web_actor))
web_check,_=branch(web_check,value("Actor","HasAuthority",self=web_actor))
web_check,_=branch(web_check,value("Actor","GetActorEnableCollision",self=web_actor))
web_check,_=branch(web_check,crypt_bool("LessEqual_DoubleDouble",A=value("Actor","GetDistanceTo",
    self=web_pawn,OtherActor=web_actor),B="2200"))
web_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=web_actor)
web_check,_=branch(web_check,valid(web_asc))
_,web_check=branch(web_check,boss_tag(web_asc,"State.Interactable.Deactivated"))
web_check=store(web_check,"WebQuery3745","false")
web_parts=foreach(web_check,value("Actor","K2_GetComponentsByClass",self=web_actor,
    ComponentClass="/Script/Engine.PrimitiveComponent"))
web_part=web_parts,"Array Element"
web_check,_=branch((web_parts,"LoopBody"),valid(web_part))
web_check,_=branch(web_check,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(web_part)),B="@HITBOX@"))
web_check,_=branch(web_check,value("PrimitiveComponent","K2_IsQueryCollisionEnabled",self=web_part))
store(web_check,"WebQuery3745","true")
web_check,_=branch((web_parts,"Completed"),get("WebQuery3745"))
web_check=store(store(web_check,"WebGranted3745","false"),"WebActive3745","false")
web_handles=call(boss_asc,"GetAllAbilities",self=web_asc)
web_list=foreach(after(web_check,web_handles),(web_handles,"OutAbilityHandles"))
web_spec=call(boss_gas,"GetGameplayAbilityFromSpecHandle",AbilitySystem=web_asc,
    AbilitySpecHandle=(web_list,"Array Element"))
web_ga=web_spec,"ReturnValue"
web_check,_=branch((web_list,"LoopBody"),valid(web_actor))
web_check,_=branch(web_check,valid(web_asc))
web_check,_=branch(web_check,valid(web_ga))
web_check,_=branch(web_check,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(web_ga)),B="@GA@"))
web_check=store(web_check,"WebGranted3745","true")
web_inst,_=branch(web_check,(web_spec,"bIsInstance"))
web_active,_=branch(web_inst,value(boss_gas,"IsGameplayAbilityActive",GameplayAbility=web_ga))
store(web_active,"WebActive3745","true")
# No grant yet can mean deferred actor setup. Wait until its own grant exists.
# State.Props.Activated is a requirement of the native hit, not a spent trap.
web_check,_=branch((web_list,"Completed"),get("WebGranted3745"))
web_check,_=branch(web_check,valid(web_actor))
web_check=append(web_check,"WebKeep3745",web_actor)
web_native,web_idle=branch(web_check,get("WebActive3745"))
web_note(web_native,"native-active",web_actor)
web_check=web_note(web_idle,"prime",web_actor)
after(web_check,call(boss_gas,"SendGameplayEventToActor",Actor=web_actor,EventTag='(TagName="Ability.Props.Activate")'))
web_swept=store((web_each,"Completed"),"WebPrimed3745",get("WebKeep3745"))
after(web_swept,call("KismetArrayLibrary","Array_Clear",TargetArray=get("WebKeep3745")))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PollSpiderWeb3745")
web_flow,_=branch(entry(),get("PlanReady"))
_,web_flow=branch(web_flow,get("EndingRound3744"))
web_pawn=get("RoundPawn3744")
web_flow,_=branch(web_flow,valid(web_pawn))
web_flow,_=branch(web_flow,equal(web_pawn,value("GameplayStatics","GetPlayerPawn",PlayerIndex="0")))
web_flow,_=branch(web_flow,value("Actor","HasAuthority",self=web_pawn))
web_player_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=web_pawn)
web_flow,_=branch(web_flow,valid(web_player_asc))
_,web_flow=branch(web_flow,boss_tag(web_player_asc,"Mode.Death"))
web_slow,web_normal=branch(web_flow,boss_tag(web_player_asc,"State.ActorStatus.Debuff.ActionSpeed.SpiderWeb"))
web_still,web_begin=branch(web_slow,get("WebSlow3745"))
web_end,web_clear=branch(web_normal,get("WebSlow3745"))
web_begin=web_note(store(web_begin,"WebSlow3745","true"),"slow-start",web_pawn)
web_end=web_note(store(web_end,"WebSlow3745","false"),"slow-end",web_pawn)
web_flow=join(web_still,web_begin,web_end,web_clear)
web_capsule=value("Actor","GetComponentByClass",self=web_pawn,ComponentClass="/Script/Engine.CapsuleComponent")
web_flow,_=branch(web_flow,valid(web_capsule))
# Snapshot once before native events can destroy a web and change the overlap list.
web_contacts=call("PrimitiveComponent","GetOverlappingActors",self=web_capsule)
web_flow=store(web_flow,"WebOverlap3745",(web_contacts,"OverlappingActors"))
web_flow=after(web_flow,call("KismetArrayLibrary","Array_Clear",TargetArray=get("WebTouch3745")))
web_each=foreach(web_flow,get("WebOverlap3745"))
web_actor=web_each,"Array Element"
web_check,_=branch((web_each,"LoopBody"),valid(web_actor))
web_check,web_other=branch(web_check,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(web_actor)),B="@WEB@"))
if "web_observe_area" in globals():
    web_observe_area(web_other,web_actor)
web_check,_=branch(web_check,value("Actor","HasAuthority",self=web_actor))
web_check,_=branch(web_check,value("Actor","GetActorEnableCollision",self=web_actor))
web_parts=foreach(web_check,value("Actor","K2_GetComponentsByClass",self=web_actor,
    ComponentClass="/Script/Engine.PrimitiveComponent"))
web_part=web_parts,"Array Element"
web_check,_=branch((web_parts,"LoopBody"),valid(web_part))
web_check,_=branch(web_check,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(web_part)),B="@HITBOX@"))
web_check,_=branch(web_check,value("PrimitiveComponent","K2_IsQueryCollisionEnabled",self=web_part))
web_check,_=branch(web_check,value("PrimitiveComponent","IsOverlappingComponent",self=web_part,OtherComp=web_capsule))
_,web_check=branch(web_check,crypt_actor_contains("WebTouch3745",web_actor))
web_check=append(web_check,"WebTouch3745",web_actor)
_,web_check=branch(web_check,crypt_actor_contains("WebPrevious3745",web_actor))
web_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=web_actor)
web_check,web_missing=branch(web_check,valid(web_asc))
web_note(web_missing,"no-asc",web_actor)
_,web_check=branch(web_check,boss_tag(web_asc,"State.Interactable.Deactivated"))
web_armed,web_otherwise=branch(web_check,boss_tag(web_asc,"State.Props.Activated"))
web_note(web_armed,"native-state",web_actor)
web_note(web_otherwise,"contact",web_actor)
web_done=store((web_each,"Completed"),"WebPrevious3745",get("WebTouch3745"))
after(web_done,call("KismetArrayLibrary","Array_Clear",TargetArray=get("WebOverlap3745")))
'''.replace("@WEB@", WEB).replace("@GA@", GA).replace("@HITBOX@", HITBOX)
