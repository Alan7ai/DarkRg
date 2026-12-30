"""Hand off the existing positive-to-zero listener when its source is replaced.

Use the original attach path for both the health observer and the skill effect
observer. No synthetic health deltas, resets or manufactured death results.
"""
def build_rgl_health_review():
    global g
    g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RglReviewHealth3745")
    owner=L.generated_class(bp).get_path_name()
    asc="/Script/GameplayAbilities.AbilitySystemComponent"
    gas="/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    maths="KismetMathLibrary"
    pc=get("RoundController3744")
    hero=get("RoundPawn3744")
    source=get("RglHealthSource3745")
    task=get("HealthTask3744")
    component=value(gas,"GetAbilitySystemComponent",Actor=hero)
    checking,_=branch(entry(),get("RglHealthBound3745"))
    _,checking=branch(checking,get("RglHealthReviewBusy3745"))
    checking,_=branch(checking,valid(hero))
    # In the usual case there is nothing to copy or replay.
    live,missing=branch(checking,valid(component))
    same,replaced=branch(live,equal(component,source))
    listening,retired=branch(same,valid(task))
    retry,_=branch(listening,get("RglHealthChanging3745"))
    store(missing,"RglHealthChanging3745","true")
    recover=store(join(replaced,retired,retry),"RglHealthChanging3745","true")
    for test in (get("PlanReady"),value("Actor","HasAuthority"),valid(pc),
                 equal(pc,value("GameplayStatics","GetPlayerController",PlayerIndex="0")),
                 value("Controller","IsLocalController",self=pc),
                 equal(hero,value("Controller","K2_GetPawn",self=pc))):
        recover,_=branch(recover,test)
    for part in ("Match","Generation","Digest"):
        _,recover=branch(recover,plan_eq("Plan"+part,""))
        recover,_=branch(recover,plan_eq("Plan"+part,get("AbandonPlan"+part+"3745")))
    read=call(asc,"GetGameplayAttributeValue",self=component,Attribute=get("RglHealthAttribute3745"))
    recover,_=branch(recover,(read,"bFound"))
    recover,_=branch(recover,value(maths,"Greater_DoubleDouble",A=(read,"ReturnValue"),B="0"))
    deaths=value(asc,"GetGameplayTagCount",self=component,GameplayTag='(TagName="Mode.Death")')
    recover,_=branch(recover,value(maths,"EqualEqual_IntInt",A=deaths,B="0"))
    recover=store(recover,"RglHealthReviewBusy3745","true")
    intact,changed=branch(recover,equal(source,component))
    current,expired=branch(intact,valid(task))
    attach=join(changed,expired)
    for name in ("HealthTask3744","SkillTraceEffects3745"):
        old,absent=branch(attach,valid(get(name)))
        old=after(old,call("/Script/GameplayAbilities.AbilityAsync","EndAction",self=get(name)))
        attach=reset_ref(join(old,absent),name)
    attach=after(attach,call(owner,"AttachRoundHealth3744"))
    failed=[]
    for test in (valid(task),valid(component),equal(source,component)):
        attach,refused=branch(attach,test)
        failed.append(refused)
    attach=after(attach,call(owner,"RglRecord3745",Step="health-rebound"))
    resume=join(current,attach)
    # The original claim ledger is the only source of earned upgrades.
    claims=value("KismetArrayLibrary","Array_Length",TargetArray=get("RglTraitClaims3745"))
    audit,empty=branch(resume,value(maths,"Greater_IntInt",A=claims,B="0"))
    audit=after(audit,call(owner,"AuditRglTraits3745"))
    audited,waiting=branch(audit,get("RglTraitAuditPassed3745"))
    done=store(join(empty,audited),"RglHealthChanging3745","false")
    store(join(done,waiting,*failed),"RglHealthReviewBusy3745","false")

build_rgl_health_review()
