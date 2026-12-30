# Inlined into the persistent local dungeon manager by death_graph.py.
# No polling after a living local pawn's Health attribute is bound.
def subscribe_round_health():
    gas="/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    asc="/Script/GameplayAbilities.AbilitySystemComponent"
    _,arm=branch((health_event,"then"),get("EndingRound3744"))
    _,arm=branch(arm,valid(get("HealthTask3744")))
    arm,_=branch(arm,valid(controller))
    arm,_=branch(arm,valid(pawn))
    arm,_=branch(arm,equal(value("Controller","K2_GetPawn",self=controller),pawn))
    known,missing=branch(arm,get("PlanReady"))
    loaded=after(missing,call(L.generated_class(bp).get_path_name(),"ReadRoundPlan3744"))
    loaded,_=branch(loaded,get("PlanReady"))
    component=value(gas,"GetAbilitySystemComponent",Actor=pawn)
    arm,_=branch(join(known,loaded),valid(component))
    all_attrs=call(asc,"GetAllAttributes",self=component)
    arm=store(arm,"Attributes",(all_attrs,"OutAttributes"))
    loop=g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    after(arm,loop,"Exec")
    wire(loop,"Array",get("Attributes"))
    attr=loop,"Array Element"
    check,_=branch((loop,"LoopBody"),value(gas,"IsValid",Attribute=attr))
    check,_=branch(check,value("KismetStringLibrary","EqualEqual_StrStr",
        A=value(gas,"GetDebugStringFromGameplayAttribute",Attribute=attr),B="DCAttributeSet.Health"))
    # Never interpret a new, uninitialised character or an unbound actor as dead.
    read=call(asc,"GetGameplayAttributeValue",self=component,Attribute=attr)
    check,_=branch(check,(read,"bFound"))
    check,_=branch(check,value("KismetMathLibrary","Greater_DoubleDouble",A=(read,"ReturnValue"),B="0"))
    _,check=branch(check,valid(get("HealthTask3744")))
    check=store(check,"RoundPawn3744",pawn)
    check=store(check,"RoundCharacter3744",value("GameplayStatics","GetPlayerCharacter",PlayerIndex="0"))
    check=store(check,"RoundController3744",controller)
    actions=[str(a) for a in g.list_available_nodes([]) if "waitforattributechanged" in str(a).lower()]
    assert len(actions)==1,actions
    listener=g.create_node_from_name(actions[0],u.Vector2D(),[])
    wire(listener,"TargetActor",get("RoundPawn3744"))
    wire(listener,"Attribute",attr)
    wire(listener,"OnlyTriggerOnce","false")
    bound=store(after(check,listener),"HealthTask3744",(listener,"AsyncTaskProxy"))
    bound,_=branch(bound,valid(get("HealthTask3744")))
    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))

    _,changed=branch((listener,"Changed"),get("EndingRound3744"))
    changed,_=branch(changed,value("KismetMathLibrary","Greater_DoubleDouble",A=(listener,"OldValue"),B="0"))
    changed,_=branch(changed,value("KismetMathLibrary","LessEqual_DoubleDouble",A=(listener,"NewValue"),B="0"))
    changed,_=branch(changed,valid(get("RoundController3744")))
    changed,_=branch(changed,equal(controller,get("RoundController3744")))
    # Some death callbacks have already relinquished possession. A different
    # possessed pawn, on the other hand, must never inherit this callback.
    check,detached=branch(changed,valid(pawn))
    check,_=branch(check,equal(pawn,get("RoundPawn3744")))
    dead=store(join(check,detached),"EndingRound3744","true")
    dead=store(dead,"FallStart3744",now())
    dead=store(dead,"FallStage3744","1")
    # Retire only our travel/exit checks. The game still owns the player's
    # death, animation, physics, possession and camera during the fall.
    dead=tick_enabled(dead,False)
    for proc in ("StreamCryptNeighbors","RepairRuinsKeepSeam","CheckFirstFloor"):
        dead=after(dead,call("KismetSystemLibrary","K2_ClearTimer",FunctionName=proc))
    saved=after(dead,call(L.generated_class(bp).get_path_name(),"RecordPlayerDeath3744",
        HealthBefore=(listener,"OldValue"),HealthAfter=(listener,"NewValue")))
    # Commit the death once even if presentation is interrupted. Only the
    # persistent manager owns this short timer, never the dying pawn.
    after(saved,call("KismetSystemLibrary","K2_SetTimer",FunctionName="WatchDeathFall3744",
                    Time="0.05",bLooping="true",bMaxOncePerFrame="true"))


def write_player_death():
    params=entry()[0]
    dead,_=branch(entry(),get("PlanReady"))
    dead,_=branch(dead,value("KismetMathLibrary","Greater_DoubleDouble",A=(params,"HealthBefore"),B="0"))
    dead,_=branch(dead,value("KismetMathLibrary","LessEqual_DoubleDouble",A=(params,"HealthAfter"),B="0"))
    make=call("GameplayStatics","CreateSaveGameObject",SaveGameClass=record_class.get_path_name())
    dead=store(after(dead,make),"DeathRecord3744",(make,"ReturnValue"))
    dead,_=branch(dead,valid(get("DeathRecord3744")))
    events=g.add_get_member_variable_node("Events",record_class.get_path_name())
    wire(events,"self",get("DeathRecord3744"))
    def num(p):
        return value("KismetStringLibrary","BuildString_Double",InDouble=(params,p))
    for item in ("DND3744.Death.1",get("PlanMatch"),get("PlanGeneration"),get("PlanDigest"),num("HealthBefore"),num("HealthAfter")):
        dead=after(dead,call("KismetArrayLibrary","Array_Add",TargetArray=(events,"Events"),NewItem=item))
    after(dead,call("GameplayStatics","SaveGameToSlot",SaveGameObject=get("DeathRecord3744"),
                    SlotName="DNDDeath3744",UserIndex="0"))


subscribe_round_health()
