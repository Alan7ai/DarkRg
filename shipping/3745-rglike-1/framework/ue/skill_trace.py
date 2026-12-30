"""Persist first-floor skill and damage observations independently of travel."""


def install(source):
    def replace(anchor, replacement):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, replacement)

    def before(anchor, addition):
        replace(anchor, addition + "\n" + anchor)

    before('    "SkillActionPending3745": L.get_array_type(L.get_basic_type_by_name("string")),', '''
    "SkillTraceRecord3745": L.get_object_reference_type(record_class),
    "SkillTraceSlot3745": L.get_basic_type_by_name("string"),
    "SkillTraceClosed3745": L.get_basic_type_by_name("bool"),
    "SkillTraceScheduled3745": L.get_basic_type_by_name("bool"),
    "SkillTraceSavedCount3745": L.get_basic_type_by_name("int"),
    "SkillTraceDamageCount3745": L.get_basic_type_by_name("int"),
    "SkillTraceHitAt3745": L.get_basic_type_by_name("real"),
    "SkillTraceHitSeen3745": L.get_basic_type_by_name("bool"),
    "SkillTraceHitEffects3745": L.get_basic_type_by_name("int"),
    "SkillTraceEffects3745": L.get_object_reference_type(u.AbilityAsync),
    "SkillTraceNextDamage3745": L.get_basic_type_by_name("real"),''')
    before('health_event=eg.add_custom_event_node("AttachRoundHealth3744")', '''
for proc in ("QueueSkillTrace3745", "ObserveSkillTraceHealth3745", "FlushSkillTrace3745"):
    L.add_function_graph(bp,proc)
u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"QueueSkillTrace3745").add_graph_input_parameter(
    "Row",L.get_basic_type_by_name("string"))
skill_damage = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveSkillTraceHealth3745")
for field in ("HealthBefore","HealthAfter"):
    skill_damage.add_graph_input_parameter(field,L.get_basic_type_by_name("real"))
''')

    # Watchers keep their existing buffers and transit records. The new trace
    # stops only after the successful move off the first floor.
    replace('        write,buffer = branch(flow,valid(get("Record")))\n'
            '        row = crypt_actor_field(stage,"time",hallway_text("real",now()))\n'
            '        row = crypt_actor_field(row,"object",hallway_text("object",obj))', '''
        row = crypt_actor_field(stage,"time",hallway_text("real",now()))
        row = crypt_actor_field(row,"object",hallway_text("object",obj))
        closed,trace = branch(flow,get("SkillTraceClosed3745"))
        trace = run(trace,"QueueSkillTrace3745",
            Row=value("KismetStringLibrary","Concat_StrStr",A=field+"=",B=row))
        write,buffer = branch(join(closed,trace),valid(get("Record")))'''.lstrip('\n'))
    before('arrived = record_stage(arrived, "room-arrive")', '''
arrived=store(arrived,"SkillTraceClosed3745","true")
arrived=after(arrived,call(L.generated_class(bp).get_path_name(),"StopSkillEffects3745"))
arrived=after(arrived,call(L.generated_class(bp).get_path_name(),"FlushSkillTrace3745"))''')
    before('    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))', '''
    # This task only observes the already selected local pawn. A same-frame
    # effect is a candidate for investigation, not proof of the damage cause.
    bound=after(bound,call(L.generated_class(bp).get_path_name(),"AttachSkillEffects3745"))
    attach,_=branch((skill_effect_entry,"then"),get("PlanReady"))
    _,attach=branch(attach,get("SkillTraceClosed3745"))
    _,attach=branch(attach,get("EndingRound3744"))
    _,attach=branch(attach,valid(get("SkillTraceEffects3745")))
    attach,_=branch(attach,valid(get("RoundPawn3744")))
    applied_nodes=[str(a) for a in g.list_available_nodes([]) if "waitgameplayeffectappliedtoactor" in str(a).lower()]
    assert len(applied_nodes)==1,applied_nodes
    applied=g.create_node_from_name(applied_nodes[0],u.Vector2D(),[])
    wire(applied,"TargetActor",get("RoundPawn3744"))
    wire(applied,"TriggerOnce","false")
    wire(applied,"ListenForPeriodicEffect","true")
    store(after(attach,applied),"SkillTraceEffects3745",(applied,"AsyncTaskProxy"))
    _,observe=branch((applied,"OnApplied"),get("SkillTraceClosed3745"))
    observe,_=branch(observe,get("PlanReady"))
    observe=after(observe,call(L.generated_class(bp).get_path_name(),"ObserveSkillEffect3745",
        Spec=(applied,"SpecHandle")))
''')
    before('health_event=eg.add_custom_event_node("AttachRoundHealth3744")', '''
L.add_function_graph(bp,"StopSkillEffects3745")
skill_effect_entry=eg.add_custom_event_node("AttachSkillEffects3745")
L.add_function_graph(bp,"ObserveSkillEffect3745")
u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveSkillEffect3745").add_graph_input_parameter(
    "Spec",L.get_struct_type(u.load_object(None,"/Script/GameplayAbilities.GameplayEffectSpecHandle")))
''')
    replace('    _,changed=branch((listener,"Changed"),get("EndingRound3744"))', '''
    observed=after((listener,"Changed"),call(L.generated_class(bp).get_path_name(),"ObserveSkillTraceHealth3745",
        HealthBefore=(listener,"OldValue"),HealthAfter=(listener,"NewValue")))
    _,changed=branch(observed,get("EndingRound3744"))'''.lstrip('\n'))
    # Keep writes out of the native death and exit conditions. Flush existing
    # observations before the controller sees the death receipt or the world ends.
    before('    saved=after(dead,call(L.generated_class(bp).get_path_name(),"RecordPlayerDeath3744",', '''
    dead=after(dead,call(L.generated_class(bp).get_path_name(),"FlushSkillTrace3745"))''')
    before('end_retirement=after(end_retirement,call(L.generated_class(bp).get_path_name(),"ResetSkillAction3745"))', '''
end_retirement=after(end_retirement,call(L.generated_class(bp).get_path_name(),"StopSkillEffects3745"))
end_retirement=after(end_retirement,call(L.generated_class(bp).get_path_name(),"FlushSkillTrace3745"))''')
    before('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]', _BODY)
    return source


_BODY = '''
def build_first_floor_skill_trace():
    global g
    previous_graph = g
    manager = L.generated_class(bp).get_path_name()
    def rows():
        events = g.add_get_member_variable_node("Events", record_class.get_path_name())
        wire(events,"self",get("SkillTraceRecord3745"))
        return events,"Events"

    def add(flow, events, row):
        return after(flow,call("KismetArrayLibrary","Array_Add",TargetArray=events,NewItem=row))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"QueueSkillTrace3745")
    source,_ = branch(entry(),get("PlanReady"))
    _,source = branch(source,get("SkillTraceClosed3745"))
    keep,create = branch(source,valid(get("SkillTraceRecord3745")))
    make = call("GameplayStatics","CreateSaveGameObject",SaveGameClass=record_class.get_path_name())
    create = store(after(create,make),"SkillTraceRecord3745",(make,"ReturnValue"))
    create,_ = branch(create,valid(get("SkillTraceRecord3745")))
    create = store(create,"SkillTraceSlot3745",value("KismetStringLibrary","Concat_StrStr",
        A="DNDFirstFloorSkill3745_",B=get("PlanMatch")))
    events = rows()
    for header in ("DNDSKILL3745.1",get("PlanMatch"),get("PlanGeneration"),get("PlanDigest")):
        create = add(create,events,header)
    length = value("KismetArrayLibrary","Array_Length",TargetArray=events)
    full,append = branch(join(keep,create),value("KismetMathLibrary","GreaterEqual_IntInt",A=length,B="516"))
    queued = add(append,events,(entry()[0],"Row"))
    _,schedule = branch(join(queued,full),get("SkillTraceScheduled3745"))
    schedule,_ = branch(schedule,value("KismetMathLibrary","Greater_IntInt",A=length,B=get("SkillTraceSavedCount3745")))
    schedule = store(schedule,"SkillTraceScheduled3745","true")
    after(schedule,call("KismetSystemLibrary","K2_SetTimer",FunctionName="FlushSkillTrace3745",
        Time="0.75",bLooping="false"))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveSkillTraceHealth3745")
    _,source = branch(entry(),get("EndingRound3744"))
    _,source = branch(source,get("SkillTraceClosed3745"))
    source,_ = branch(source,get("PlanReady"))
    previous, current = (entry()[0],"HealthBefore"),(entry()[0],"HealthAfter")
    source,_ = branch(source,value("KismetMathLibrary","Greater_DoubleDouble",A=previous,B="0"))
    source,_ = branch(source,value("KismetMathLibrary","Greater_DoubleDouble",A=previous,B=current))
    source,_ = branch(source,valid(get("RoundController3744")))
    source,_ = branch(source,equal(get("RoundController3744"),
        value("GameplayStatics","GetPlayerController",PlayerIndex="0")))
    pawn = value("GameplayStatics","GetPlayerPawn",PlayerIndex="0")
    owned,detached = branch(source,valid(pawn))
    owned,_ = branch(owned,equal(pawn,get("RoundPawn3744")))
    lethal,damage = branch(join(owned,detached),
        value("KismetMathLibrary","LessEqual_DoubleDouble",A=current,B="0"))
    damage,_ = branch(damage,value("KismetMathLibrary","Less_IntInt",A=get("SkillTraceDamageCount3745"),B="127"))
    damage,_ = branch(damage,value("KismetMathLibrary","GreaterEqual_DoubleDouble",
        A=now(),B=get("SkillTraceNextDamage3745")))
    damage = store(damage,"SkillTraceNextDamage3745",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="0.50"))
    damage = store(damage,"SkillTraceDamageCount3745",value("KismetMathLibrary","Add_IntInt",
        A=get("SkillTraceDamageCount3745"),B="1"))
    row = crypt_actor_field("SkillHealth3745=damage","time",hallway_text("real",now()))
    row = crypt_actor_field(row,"before",hallway_text("real",previous))
    row = crypt_actor_field(row,"after",hallway_text("real",current))
    row = crypt_actor_field(row,"pawn",hallway_text("object",get("RoundPawn3744")))
    damage=store(join(lethal,damage),"SkillTraceHitAt3745",now())
    damage=store(damage,"SkillTraceHitSeen3745","true")
    damage=store(damage,"SkillTraceHitEffects3745","0")
    after(damage,call(manager,"QueueSkillTrace3745",Row=row))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"StopSkillEffects3745")
    stop,_=branch(entry(),valid(get("SkillTraceEffects3745")))
    stop=after(stop,call("/Script/GameplayAbilities.AbilityAsync","EndAction",self=get("SkillTraceEffects3745")))
    reset_ref(stop,"SkillTraceEffects3745")

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveSkillEffect3745")
    api="/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    spec=entry()[0],"Spec"
    granted=call(api,"GetGrantedTags",SpecHandle=spec)
    flow=after(entry(),granted)
    for suffix in ("Hide","Rupture"):
        yes,no=branch(flow,value("/Script/GameplayTags.BlueprintGameplayTagLibrary","HasTag",
            TagContainer=(granted,"ReturnValue"),Tag='(TagName="State.ActorStatus.Buff.'+suffix+'")',bExactMatch="true"))
        buff=crypt_actor_field("SkillAction3745=granted","time",hallway_text("real",now()))
        buff=crypt_actor_field(buff,"object",suffix)
        flow=join(no,after(yes,call(manager,"QueueSkillTrace3745",Row=buff)))
    flow,_=branch(flow,get("SkillTraceHitSeen3745"))
    flow,_=branch(flow,value("KismetMathLibrary","EqualEqual_DoubleDouble",A=now(),B=get("SkillTraceHitAt3745")))
    flow,_=branch(flow,value("KismetMathLibrary","Less_IntInt",A=get("SkillTraceHitEffects3745"),B="4"))
    flow=store(flow,"SkillTraceHitEffects3745",value("KismetMathLibrary","Add_IntInt",
        A=get("SkillTraceHitEffects3745"),B="1"))
    info=call(api,"GetEffectContext",SpecHandle=spec)
    effect=call(api,"GetGameplayEffectFromSpecHandle",Handle=spec)
    flow=after(after(flow,info),effect)
    row=crypt_actor_field("SkillHealth3745=coincident","time",hallway_text("real",now()))
    row=crypt_actor_field(row,"effect",hallway_text("object",(effect,"ReturnValue")))
    for label,method in (("instigator","EffectContextGetInstigatorActor"),("causer","EffectContextGetEffectCauser")):
        obj=value(api,method,EffectContext=(info,"ReturnValue"))
        row=crypt_actor_field(row,label,hallway_text("object",obj))
    queued=after(flow,call(manager,"QueueSkillTrace3745",Row=row))
    # GAS may broadcast OnApplied after the fatal attribute callback. The
    # controller archives the slot as soon as it receives the death receipt.
    # Persist these last few rows immediately, without delaying that receipt.
    fatal,_=branch(queued,get("EndingRound3744"))
    after(fatal,call(manager,"FlushSkillTrace3745"))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FlushSkillTrace3745")
    source,_ = branch(entry(),valid(get("SkillTraceRecord3745")))
    queued,idle = branch(source,get("SkillTraceScheduled3745"))
    queued = after(queued,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="FlushSkillTrace3745"))
    queued = store(queued,"SkillTraceScheduled3745","false")
    count = value("KismetArrayLibrary","Array_Length",TargetArray=rows())
    dirty,_ = branch(join(queued,idle),value("KismetMathLibrary","Greater_IntInt",A=count,B=get("SkillTraceSavedCount3745")))
    dirty,_ = branch(dirty,value("KismetMathLibrary","Greater_IntInt",A=count,B="4"))
    save = call("GameplayStatics","SaveGameToSlot",SaveGameObject=get("SkillTraceRecord3745"),
        SlotName=get("SkillTraceSlot3745"),UserIndex="0")
    saved,_ = branch(after(dirty,save),(save,"ReturnValue"))
    store(saved,"SkillTraceSavedCount3745",count)
    g = previous_graph


build_first_floor_skill_trace()
'''
