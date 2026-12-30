"""Bind skill observers to the living round pawn and its existing sample timer."""
from pathlib import Path


def action_query_text(part):
    if part not in ("Activate", "Animating"):
        raise ValueError(part)
    # Root AnyTagsMatch, one entry in the UE tag dictionary. OwningTagQuery
    # also considers dynamically granted tags on this effect instance.
    return ('(OwningTagQuery=(TokenStreamVersion=0,TagDictionary=((TagName="State.Character.Act.Skill.'
            + part + '")),QueryTokenStream=(0,1,1,1,0)))')


def install(source):
    def before(anchor, code):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, code + "\n" + anchor)

    before('    "RoundPawn3744": L.get_object_reference_type(u.Pawn),', '''
    "WhirlwindSkill3745": L.get_object_reference_type(u.GameplayAbility),
    "WhirlwindWeapon3745": L.get_object_reference_type(u.GameplayAbility),
    "WhirlwindAnim3745": L.get_object_reference_type(u.AnimInstance),
    "WhirlwindQuiet3745": L.get_basic_type_by_name("bool"),
    "WhirlwindConflict3745": L.get_basic_type_by_name("bool"),''')
    before('    "RoundPawn3744": L.get_object_reference_type(u.Pawn),', '''
    "SkillActionSubject3745": L.get_object_reference_type(u.GameplayAbility),
    "SkillActionAnim3745": L.get_object_reference_type(u.AnimInstance),
    "SkillActionASC3745": L.get_object_reference_type(u.AbilitySystemComponent),
    "SkillActionMontage3745": L.get_object_reference_type(u.AnimMontage),
    "SkillActionConflict3745": L.get_basic_type_by_name("bool"),
    "SkillActionQuiet3745": L.get_basic_type_by_name("bool"),
    "SkillActionDetached3745": L.get_basic_type_by_name("bool"),
    "SkillActionBuffSeen3745": L.get_basic_type_by_name("bool"),
    "RogueActionStart3745": L.get_basic_type_by_name("real"),
    "RogueActionBound3745": L.get_basic_type_by_name("bool"),
    **{"Rogue"+part+"Query3745": L.get_struct_type(u.load_object(None,
        "/Script/GameplayAbilities.GameplayEffectQuery")) for part in ("Activate","Animating")},
    **{"Rogue"+part+"3745": L.get_struct_type(u.load_object(None,
        "/Script/GameplayAbilities.ActiveGameplayEffectHandle")) for part in ("Activate","Animating")},
    **{"Rogue"+part+"Seen3745": L.get_basic_type_by_name("bool") for part in ("Activate","Animating")},
    "SkillActionPending3745": L.get_array_type(L.get_basic_type_by_name("string")),''')
    # Record is created only by RequestDescent. Preserve the first floor's
    # skill observations without creating a save slot or changing its header.
    before('    for title, obj in (("Pawn", pawn), ("Controller", controller), ("PlayerState", (state, "PlayerState")), ("ASC", component)):', '''
    if stage == "ruins-leave":
        src = after(src,call("KismetArrayLibrary","Array_Append",
            TargetArray=(events,"Events"),SourceArray=get("SkillActionPending3745")))
        src = after(src,call("KismetArrayLibrary","Array_Clear",TargetArray=get("SkillActionPending3745")))''')
    before('health_event=eg.add_custom_event_node("AttachRoundHealth3744")', '''
for proc in ("WatchWhirlwind3745", "CaptureWhirlwind3745", "ResetWhirlwind3745", "FinishWhirlwind3745",
             "WatchSkillAction3745", "CaptureSkillAction3745", "ResetSkillAction3745",
             "BindRogueActions3745", "RetireRogueActions3745"):
    L.add_function_graph(bp,proc)
ww_finish = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FinishWhirlwind3745")
ww_finish.add_graph_input_parameter("Subject",L.get_object_reference_type(u.GameplayAbility))
''')
    before('    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))', '''
    bound=after(bound,call("KismetSystemLibrary","K2_SetTimer",FunctionName="WatchWhirlwind3745",
        Time="0.10",bLooping="true",bMaxOncePerFrame="true"))''')
    for flow, anchor in (("    dead", '    dead=store(dead,"FallStart3744",now())'),
                         ("end_retirement", 'end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))')):
        before(anchor, flow+'=after('+flow.strip()+',call("KismetSystemLibrary","K2_ClearTimer",FunctionName="WatchWhirlwind3745"))\n'+
               flow+'=after('+flow.strip()+',call(L.generated_class(bp).get_path_name(),"ResetWhirlwind3745"))\n'+
               flow+'=after('+flow.strip()+',call(L.generated_class(bp).get_path_name(),"ResetSkillAction3745"))')
    before('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
           Path(__file__).with_name("whirlwind_graph.py").read_text(encoding="utf-8"))
    # GetActiveEffects expects a const reference. Give it an actual typed
    # member and persist the two queries in the compiled manager's CDO.
    queries = {"Rogue"+part+"Query3745": action_query_text(part) for part in ("Activate","Animating")}
    before('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
           f'for query_name in {tuple(queries)!r}:\n    L.set_blueprint_variable_instance_editable(bp,query_name,True)')
    before('assert u.EditorAssetLibrary.save_loaded_asset(bp)', f'''
manager_defaults = u.get_default_object(L.generated_class(bp))
for query_name,query_text in {queries!r}.items():
    action_query=u.GameplayEffectQuery()
    action_query.import_text(query_text)
    assert 'State.Character.Act.Skill.' in action_query.export_text(), action_query.export_text()
    manager_defaults.set_editor_property(query_name,action_query)
    assert manager_defaults.get_editor_property(query_name).export_text()==action_query.export_text()
''')
    from skill_trace import install as install_skill_trace
    return install_skill_trace(source)


def verify_whirlwind(read, literals, connected):
    """Check the reopened manager's actual compiled graphs and input pins."""
    watch = read("WatchWhirlwind3745")
    capture = read("CaptureWhirlwind3745")
    finish = read("FinishWhirlwind3745")
    reset = read("ResetWhirlwind3745")
    assert all((watch, capture, finish, reset))
    assert any("|AM_BattleAxe_Whirlwind|" in s and "|AM_Barbarian_Whirlwind_TwoHand|" in s
               for s in literals(watch, "SearchIn"))
    assert any("|GA_BattleAxeWhirlwind_C|" in s and "|GA_Whirlwind_C|" in s
               for s in literals(capture, "SearchIn"))
    assert connected(watch, "WhirlwindAnim3745") and connected(watch, "Subject")
    for key in ("WhirlwindSkill3745", "WhirlwindWeapon3745", "AbilitySpecHandle", "GameplayAbility"):
        assert connected(capture, key), key
    assert connected(finish, "GameplayAbility")
    assert {"ending-local", "ended-local", "still-active"}.issubset(literals(finish, "A"))
    for key in ("WhirlwindQuiet3745", "WhirlwindConflict3745"):
        assert "false" in [value.lower() for value in literals(reset, key)], key

    observe = read("WatchSkillAction3745")
    collect = read("CaptureSkillAction3745")
    clear = read("ResetSkillAction3745")
    for key in ("AbilitySpecHandle","GameplayAbility","SkillActionSubject3745"):
        assert connected(collect,key), key
    assert any("|GA_Rupture_C|" in s and "|GA_Hide_C|" in s and "|GA_Tumbling_C|" in s
               and "|GA_DualStrike_ItemAbility_C|" not in s for s in literals(collect,"SearchIn"))
    assert any("|AM_Rogue_Base_Instant|" in s and "|AM_Skill_TumblingB|" in s
               for s in literals(observe,"SearchIn"))
    assert {"buff-active","buff-unobserved","ended-native","ended-local","still-active"} <= set(literals(observe,"A"))
    for suffix in ("Rupture","CutThroat","WeakpointAttack","VictoryStrike","Hide",
                   "Invisible.Cloaking","Invisible.Perfect","Stealth.Steps"):
        assert any("State.ActorStatus.Buff."+suffix in tag for tag in literals(observe,"GameplayTag")), suffix
    for key in ("SkillActionQuiet3745","SkillActionBuffSeen3745","SkillActionDetached3745",
                "SkillActionConflict3745"):
        assert "false" in [value.lower() for value in literals(clear,key)], key
