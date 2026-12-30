"""Complete only the confirmed local NPC interaction when its panel closes."""


def adapt(edits, span):
    def put(line, code):
        assert not any(a <= line <= b for a, b in edits), line
        edits[line, line] = code

    assert 'native_close.add_graph_input_parameter' in span(63, 63)
    assert '"NpcInteractionAbilityClass"' in span(549, 549)
    assert '"NativeCourierSessionActive", "false"' in span(2426, 2426)
    assert 'SuspendNativeCourierContext' in span(2436, 2436)
    put(63, span(63, 63) + 'L.add_function_graph(bp, "CompleteCourierInteraction3745")\n')
    put(549, span(549, 549) + '''    "ClosingCourierAbility3745": L.get_object_reference_type(u.GameplayAbility),
    "ClosingCourierAmbiguous3745": L.get_basic_type_by_name("bool"),
''')
    # Suspend the registered destination and finish normal UI cleanup first.
    # Consume this session before EndAbility can synchronously notify listeners.
    put(2426, '''closing,already_closed = branch(source,get("NativeCourierSessionActive"))
closing = store(closing,"NativeCourierSessionActive","false")
source = join(already_closed,after(closing,call(native_panel_owner,"CompleteCourierInteraction3745")))
''')
    put(2436, COMPLETE + span(2436, 2436))


COMPLETE = '''
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CompleteCourierInteraction3745")
def complete_courier_interaction():
    gas="/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    ability_api="/Script/GameplayAbilities.GameplayAbility"
    target=get("CourierJournalNativeActor")
    traveler=get("Traveler")
    controller=get("OriginalController")
    npc_class=get("NpcInteractionAbilityClass")
    def note(flow,stage):
        msg="DND_COURIER_ABILITY3745 stage="+stage
        for key,field in (("match","PlanMatch"),("visit","PlanVisit")):
            msg=value("KismetStringLibrary","Concat_StrStr",A=msg,B=" "+key+"=")
            msg=value("KismetStringLibrary","Concat_StrStr",A=msg,B=get(field))
        return after(flow,call("KismetSystemLibrary","PrintString",InString=msg,
                               bPrintToScreen="false",bPrintToLog="true"))

    # Neither an F request nor a previous room's widget constitutes an open.
    flow,unverified=branch(entry(),get("CourierJournalOpeningVerified"))
    conflict,flow=branch(flow,get("CourierJournalPairChanged"))
    flow,no_box=branch(flow,valid(get("CourierJournalStoredBox")))
    flow,no_target=branch(flow,valid(target))
    flow,other_target=branch(flow,equal(target,get("CourierTarget")))
    note(join(unverified,conflict,no_box,no_target,other_target),"unconfirmed-pair")
    flow,_=branch(flow,valid(traveler))
    flow,_=branch(flow,valid(controller))
    flow,_=branch(flow,equal(traveler,value("Controller","K2_GetPawn",self=controller)))
    flow,_=branch(flow,value("Actor","HasAuthority",self=traveler))
    first,second=branch(flow,phase(2))
    second,_=branch(second,phase(14))
    rooms=[]
    for path,visit,field in ((first,"1","Room"),(second,"2","CryptTransitRoom")):
        path,_=branch(path,value("KismetStringLibrary","EqualEqual_StrStr",A=get("PlanVisit"),B=visit))
        path,_=branch(path,valid(get(field)))
        level=value("LevelStreaming","GetLoadedLevel",self=get(field))
        path,_=branch(path,valid(level))
        path,_=branch(path,equal(value("Actor","GetLevel",self=target),level))
        rooms.append(path)
    flow,no_class=branch(join(*rooms),value("KismetSystemLibrary","IsValidClass",Class=npc_class))
    asc=value(gas,"GetAbilitySystemComponent",Actor=traveler)
    flow,no_asc=branch(flow,valid(asc))
    note(join(no_class,no_asc),"unavailable")

    # Snapshot the handles, then resolve the live primary instance. Never call
    # an ability on the class default object or interrupt ordinary GA_Interact.
    flow=reset_ref(flow,"ClosingCourierAbility3745")
    flow=store(flow,"ClosingCourierAmbiguous3745","false")
    handles=call("/Script/GameplayAbilities.AbilitySystemComponent","GetAllAbilities",self=asc)
    each=foreach(after(flow,handles),(handles,"OutAbilityHandles"))
    spec=call(gas,"GetGameplayAbilityFromSpecHandle",AbilitySystem=asc,AbilitySpecHandle=(each,"Array Element"))
    ability=spec,"ReturnValue"
    flow,_=branch((each,"LoopBody"),valid(ability))
    flow,_=branch(flow,value("KismetMathLibrary","ClassIsChildOf",
        TestClass=value("GameplayStatics","GetObjectClass",Object=ability),ParentClass=npc_class))
    flow,cdo=branch(flow,(spec,"bIsInstance"))
    flow,inactive=branch(flow,value(gas,"IsGameplayAbilityActive",GameplayAbility=ability))
    note(cdo,"definition-only")
    note(inactive,"already-ended")
    flow,_=branch(flow,equal(value(ability_api,"GetAvatarActorFromActorInfo",self=ability),traveler))
    flow,_=branch(flow,equal(value(ability_api,"GetAbilitySystemComponentFromActorInfo",self=ability),asc))

    # GAS copies the triggering event into CurrentEventData on PreActivate.
    # The courier event supplies its target via ContextHandle.HitResult.
    event=g.add_get_member_variable_node("CurrentEventData",ability_api)
    wire(event,"self",ability)
    payload=pin(event,"CurrentEventData",output=True)
    options=[str(n) for n in g.list_available_nodes([payload])
             if "breakgameplayeventdata" in str(n).lower().replace(" ","")]
    assert len(options)==1,options
    fields=g.create_node_from_name(options[0],u.Vector2D(),[payload])
    wire(fields,"GameplayEventData",(event,"CurrentEventData"))
    flow,other_event=branch(flow,value("/Script/GameplayTags.BlueprintGameplayTagLibrary",
        "EqualEqual_GameplayTag",A=(fields,"EventTag"),B='(TagName="Ability.NPC.Interact")'))
    context=fields,"ContextHandle"
    flow,no_hit=branch(flow,value(gas,"EffectContextHasHitResult",EffectContext=context))
    hit=value(gas,"EffectContextGetHitResult",EffectContext=context)
    flow,different=branch(flow,equal((call("GameplayStatics","BreakHitResult",Hit=hit),"HitActor"),target))
    note(other_event,"different-event")
    note(no_hit,"missing-hit")
    note(different,"different-hit")
    chosen=get("ClosingCourierAbility3745")
    duplicate,first=branch(flow,valid(chosen))
    store(duplicate,"ClosingCourierAmbiguous3745","true")
    store(first,"ClosingCourierAbility3745",ability)

    # Finish only after traversal, so GAS notifications cannot change the
    # ability list mid-search. A duplicate match fails closed.
    found,none=branch((each,"Completed"),valid(chosen))
    note(none,"no-match")
    multiple,found=branch(found,get("ClosingCourierAmbiguous3745"))
    reset_ref(note(multiple,"ambiguous"),"ClosingCourierAbility3745")
    active,inactive=branch(found,value(gas,"IsGameplayAbilityActive",GameplayAbility=chosen))
    active=note(active,"ending-local")
    done=after(active,call(ability_api,"K2_EndAbilityLocally",self=chosen))
    live,released=branch(done,valid(chosen))
    pending,ended=branch(live,value(gas,"IsGameplayAbilityActive",GameplayAbility=chosen))
    done=join(note(pending,"still-active"),note(join(ended,released),"ended-local"),inactive)
    reset_ref(done,"ClosingCourierAbility3745")

complete_courier_interaction()

'''
