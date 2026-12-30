"""Prepare both native potion chains and observe GAS without granting a buff."""


def resources():
    base = "Data/Generated/V2/"
    yield base + "Item/ItemAbility/Id_ItemAbility_DrinkPotionActivate"
    yield base + "Item/ItemEffect/Id_ItemEffect_DrinkPotionActivateState"
    for prefix in ("", "Magic"):
        name = prefix + "ProtectionPotion"
        yield f"FX/GameplayCue/GC_Character_{prefix}Protection_Potion"
        yield f"ActorStatus/Buff/{name}/{name}_UIData"
        yield f"ActorStatus/Buff/{name}/GE_{name}"
        yield base + f"Item/ItemEffect/Id_ItemEffect_{name}Consume"
        yield base + f"MovementModifier/MovementModifier/Id_MovementModifier_{name}Consume"
        for grade in range(1, 8):
            yield base + f"ActorStatus/StatusEffect/Id_ActorStatusEffect_{name}ConsumeShield_{grade}001"
            yield base + f"Item/ItemAbility/Id_ItemAbility_{name}Consume_{grade}001"


def object_path(package):
    name = package.rsplit("/", 1)[1]
    suffix = "_C" if name.startswith(("GC_", "GE_")) else ""
    return f"/Game/DungeonCrawler/{package}.{name}{suffix}"


def install(source):
    if "# SharedPotionProtection3745" in source:
        return source

    def before(anchor, addition):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Protection anchor count {source.count(anchor)} for {anchor!r}")
        source = source.replace(anchor, addition + "\n" + anchor)

    # subscribe_round_health is emitted before the later floor graph helpers.
    # Move their definitions intact. Do not move the event, graph or its context.
    for fn in ("foreach", "hallway_text", "crypt_actor_field", "reset_ref"):
        start = source.index("\ndef " + fn + "(") + 1
        stop = source.index("\n\n", start)
        body = source[start:stop]
        source = source[:start] + source[stop:]
        before("def subscribe_round_health():", body + "\n")

    before('    "HealthTask3744": L.get_object_reference_type(u.AbilityAsync),', '''
    # SharedPotionProtection3745
    "ProtectionResources3745": L.get_array_type(L.get_object_reference_type(u.Object)),
    **{k+"Trace3745": L.get_object_reference_type(u.AbilityAsync) for k in
       ("PhysicalShield","MagicalShield","MaxPhysicalShield","MaxMagicalShield",
        "PotionUse","PotionConsume","PhysicalPotion","MagicalPotion",
        "DrinkStart","DrinkEnd","DrinkSuccess")},''')
    before('health_event=eg.add_custom_event_node("AttachRoundHealth3744")',
           'L.add_function_graph(bp,"PrepareProtection3745")')
    before('    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))',
           '    bound=after(bound,call(L.generated_class(bp).get_path_name(),"PrepareProtection3745"))')
    before('    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"StopSkillEffects3745")',
           _PREPARE.replace("POTION_PATHS", repr("|".join(map(object_path, resources())))))
    before('end_retirement=after(end_retirement,call(L.generated_class(bp).get_path_name(),"StopSkillEffects3745"))',
           _RETIRE)
    # The shared first-floor record is the only slot archived by both modes.
    # Keep its size limit, identity and flush policy, and leave other rows gated.
    gate = '    _,source = branch(source,get("SkillTraceClosed3745"))\n    keep,create = branch(source,valid(get("SkillTraceRecord3745")))'
    if source.count(gate) != 1:
        raise ValueError("Protection trace queue gate changed")
    source = source.replace(gate, _QUEUE + '\n    keep,create = branch(source,valid(get("SkillTraceRecord3745")))')
    before('    for suffix in ("Hide","Rupture"):', _EFFECT)
    before('    applied_nodes=[str(a) for a in g.list_available_nodes([]) if "waitgameplayeffectappliedtoactor" in str(a).lower()]',
           _SHIELDS)
    return source


# One load per bound local pawn, never on a hit or the use action. The manager
# owns the UObject references. No GE handles or potion state survive travel.
_PREPARE = '''
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PrepareProtection3745")
    refs=get("ProtectionResources3745")
    prepare=after(entry(),call("KismetArrayLibrary","Array_Clear",TargetArray=refs))
    paths=value("KismetStringLibrary","ParseIntoArray",SourceString=POTION_PATHS,
        Delimiter="|",CullEmptyStrings="true")
    items=foreach(prepare,paths)
    path=items,"Array Element"
    system="KismetSystemLibrary"
    soft=value(system,"MakeSoftObjectPath",PathString=path)
    load=call(system,"LoadAsset_Blocking",Asset=value(system,"Conv_SoftObjPathToSoftObjRef",SoftObjectPath=soft))
    ok,missing=branch(after((items,"LoopBody"),load),valid((load,"ReturnValue")))
    after(ok,call("KismetArrayLibrary","Array_Add",TargetArray=refs,NewItem=(load,"ReturnValue")))
    row=crypt_actor_field("Protection3745=missing","path",path)
    after(missing,call(manager,"QueueSkillTrace3745",Row=row))
    loaded=value("KismetArrayLibrary","Array_Length",TargetArray=refs)
    row=crypt_actor_field("Protection3745=prepared","count",value("KismetStringLibrary","Conv_IntToString",InInt=loaded))
    after((items,"Completed"),call(manager,"QueueSkillTrace3745",Row=row))
'''

_RETIRE = '''
for protection_channel in ("PhysicalShield","MagicalShield","MaxPhysicalShield","MaxMagicalShield",
                           "PotionUse","PotionConsume","PhysicalPotion","MagicalPotion",
                           "DrinkStart","DrinkEnd","DrinkSuccess"):
    protection_task=protection_channel+"Trace3745"
    protection_active,protection_absent=branch(end_retirement,valid(get(protection_task)))
    protection_stopped=after(protection_active,call("/Script/GameplayAbilities.AbilityAsync","EndAction",
        self=get(protection_task)))
    end_retirement=join(protection_absent,reset_ref(protection_stopped,protection_task))
'''

_QUEUE = '''
    closed,opened=branch(source,get("SkillTraceClosed3745"))
    # Only bounded world interactions may continue beyond the first-floor skill trace.
    world_rows=[opened]
    for prefix in ("Protection3745=","GroundLantern3745","SpiderWeb3745","MonsterWeb3745"):
        matching,closed=branch(closed,value("KismetStringLibrary","StartsWith",
            SourceString=(entry()[0],"Row"),InPrefix=prefix))
        world_rows.append(matching)
    source=join(*world_rows)
'''

_SHIELDS = '''
    def protection_note(edge,stage,fields):
        _,edge=branch(edge,get("EndingRound3744"))
        edge,_=branch(edge,equal(value("GameplayStatics","GetPlayerPawn",PlayerIndex="0"),get("RoundPawn3744")))
        row=crypt_actor_field("Protection3745="+stage,"time",hallway_text("real",now()))
        for label,text in fields:
            row=crypt_actor_field(row,label,text)
        after(edge,call(L.generated_class(bp).get_path_name(),"QueueSkillTrace3745",Row=row))

    shield_attrs=foreach(attach,get("Attributes"))
    shield_attr=shield_attrs,"Array Element"
    shield_check,_=branch((shield_attrs,"LoopBody"),value(gas,"IsValid",Attribute=shield_attr))
    for channel in ("PhysicalShield","MagicalShield","MaxPhysicalShield","MaxMagicalShield"):
        task=channel+"Trace3745"
        listen,shield_check=branch(shield_check,value("KismetStringLibrary","EqualEqual_StrStr",
            A=value(gas,"GetDebugStringFromGameplayAttribute",Attribute=shield_attr),B="DCAttributeSet."+channel))
        _,listen=branch(listen,valid(get(task)))
        reader=g.create_node_from_name(actions[0],u.Vector2D(),[])
        wire(reader,"TargetActor",get("RoundPawn3744"))
        wire(reader,"Attribute",shield_attr)
        wire(reader,"OnlyTriggerOnce","false")
        store(after(listen,reader),task,(reader,"AsyncTaskProxy"))
        protection_note((reader,"Changed"),channel,[("before",hallway_text("real",(reader,"OldValue"))),
            ("after",hallway_text("real",(reader,"NewValue")))])
    attach=shield_attrs,"Completed"
    available=[str(a) for a in g.list_available_nodes([])]
    def potion_wait(key):
        matches=[a for a in available if key in a.lower().replace(" ","")]
        assert len(matches)==1,(key,matches)
        task_node=g.create_node_from_name(matches[0],u.Vector2D(),[])
        wire(task_node,"TargetActor",get("RoundPawn3744"))
        return task_node
    for label,tag in (("PotionUse","State.Character.Act.Item.Consume"),
                      ("PhysicalPotion","State.ActorStatus.Buff.Protection.Potion"),
                      ("MagicalPotion","State.ActorStatus.Buff.MagicProtection.Potion")):
        watch=potion_wait("waitgameplaytagcountchangedonactor")
        wire(watch,"Tag",'(TagName="'+tag+'")')
        attach=store(after(attach,watch),label+"Trace3745",(watch,"AsyncTaskProxy"))
        protection_note((watch,"TagCountChanged"),label,
            [("count",value("KismetStringLibrary","Conv_IntToString",InInt=(watch,"TagCount")))])
    # GA_PotionConsumeBase sends success to the avatar, with the item ID tag
    # in the event payload. Do not infer success from an animation ending.
    for label,event_tag in (("PotionConsume","Ability.Player.Act.Item.Consume"),
                            ("DrinkStart","Event.Item.Consume.Start"),
                            ("DrinkEnd","Event.Item.Consume.End"),
                            ("DrinkSuccess","State.Character.Act.Drink.Success")):
        consume=potion_wait("waitgameplayeventtoactor")
        wire(consume,"EventTag",'(TagName="'+event_tag+'")')
        wire(consume,"OnlyTriggerOnce","false")
        wire(consume,"OnlyMatchExact","true")
        attach=store(after(attach,consume),label+"Trace3745",(consume,"AsyncTaskProxy"))
        drink_fields=[]
        if label=="DrinkSuccess":
            drink_payload=pin(consume,"Payload",output=True)
            breaks=[str(n) for n in g.list_available_nodes([drink_payload])
                    if "breakgameplayeventdata" in str(n).lower().replace(" ","")]
            assert len(breaks)==1,breaks
            drink_data=g.create_node_from_name(breaks[0],u.Vector2D(),[drink_payload])
            wire(drink_data,"GameplayEventData",(consume,"Payload"))
            drink_fields.append(("instigatorTags",value("/Script/GameplayTags.BlueprintGameplayTagLibrary",
                "GetDebugStringFromGameplayTagContainer",TagContainer=(drink_data,"InstigatorTags"))))
        protection_note((consume,"EventReceived"),"Consume" if label=="PotionConsume" else label,drink_fields)
'''

_EFFECT = '''
    potion=call(api,"GetGameplayEffectFromSpecHandle",Handle=spec)
    flow=after(flow,potion)
    effect_path=hallway_text("object",(potion,"ReturnValue"))
    matched,other=branch(flow,value("KismetStringLibrary","Contains",SearchIn=effect_path,
        Substring="ProtectionPotion",bUseCase="true"))
    row=crypt_actor_field("Protection3745=applied","time",hallway_text("real",now()))
    row=crypt_actor_field(row,"effect",effect_path)
    flow=join(other,after(matched,call(manager,"QueueSkillTrace3745",Row=row)))
'''
