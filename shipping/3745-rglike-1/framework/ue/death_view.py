"""Author the short, round-wide interval between lethal damage and lobby travel."""


def fall_elapsed(since):
    return value("KismetMathLibrary","Subtract_DoubleDouble",A=now(),B=get(since))


def fall_at_least(elapsed,seconds):
    return value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=elapsed,B=str(seconds))


def select_death_exit():
    # This graph also runs in the isolated editor tests. The head can come
    # to rest during a montage, so a playing death montage takes precedence.
    inputs=entry()[0]
    age=inputs,"Seconds"
    start=store(entry(),"FallReason3744","waiting")
    replaced,wait=branch(start,(inputs,"Replaced"))
    store(replaced,"FallReason3744","respawn")
    limit,wait=branch(wait,fall_at_least(age,3.25))
    store(limit,"FallReason3744","limit")
    _,wait=branch(wait,(inputs,"Playing"))
    wait,_=branch(wait,fall_at_least(age,1.35))
    moving,unobserved=branch(wait,(inputs,"HasMoved"))
    rest,_=branch(moving,fall_at_least((inputs,"QuietSeconds"),0.30))
    store(rest,"FallReason3744","settled")
    # Some characters use camera-only death, with no readable skeleton or
    # identifiable montage. Still leave the native sequence time to play.
    elapsed,_=branch(unobserved,fall_at_least(age,1.90))
    store(elapsed,"FallReason3744","native-window")


def sample_fall_position(source,point,kind):
    same,initial=branch(source,value("KismetStringLibrary","EqualEqual_StrStr",
                                    A=get("FallPointSource3744"),B=kind))
    initial=store(initial,"FallPointSource3744",kind)
    delta=value("KismetMathLibrary","Vector_Distance",V1=point,V2=get("FallPoint3744"))
    motion,quiet=branch(same,fall_at_least(delta,1.5))
    motion=store(motion,"FallMotion3744","true")
    changed=store(join(initial,motion),"FallLastMove3744",now())
    changed=store(changed,"FallPoint3744",point)
    return join(changed,quiet)


def watch_death_fall():
    api=L.generated_class(bp).get_path_name()
    camera=value("GameplayStatics","GetPlayerCameraManager",PlayerIndex="0")
    charcoal="(R=0.0,G=0.0,B=0.0,A=1.0)"
    def stage(n):
        return value("KismetMathLibrary","EqualEqual_IntInt",A=get("FallStage3744"),B=str(n))

    active,_=branch(entry(),get("EndingRound3744"))
    fading,watch=branch(active,stage(2))
    faded,_=branch(fading,fall_at_least(fall_elapsed("FallFadeStart3744"),0.30))
    watch,_=branch(watch,stage(1))
    subject=get("RoundCharacter3744")
    current=value("GameplayStatics","GetPlayerCharacter",PlayerIndex="0")
    # A temporarily unpossessed controller is normal during death. If the
    # tutorial has assigned a replacement character, leave immediately.
    replaced=value("KismetMathLibrary","BooleanAND",A=valid(current),
        B=value("KismetMathLibrary","NotEqual_ObjectObject",A=current,B=get("RoundPawn3744")))
    watch=store(watch,"FallPlaying3744","false")
    original,missing=branch(watch,valid(subject))
    montage=value("Character","GetCurrentMontage",self=subject)
    with_montage,absent=branch(original,valid(montage))
    name=value("KismetSystemLibrary","GetObjectName",Object=montage)
    tests=[value("KismetStringLibrary","Contains",SearchIn=name,Substring=part,bUseCase="false")
           for part in ("Death","Dying","_Die","_Dead")]
    death=tests[0]
    for candidate in tests[1:]:
        death=value("KismetMathLibrary","BooleanOR",A=death,B=candidate)
    playing,other=branch(with_montage,death)
    playing=store(playing,"FallPlaying3744","true")
    playing=store(playing,"FallMontage3744",name)
    mesh_node=g.add_get_member_variable_node("Mesh","/Script/Engine.Character")
    wire(mesh_node,"self",subject)
    mesh=mesh_node,"Mesh"
    skeleton,missing_mesh=branch(join(playing,other,absent),valid(mesh))
    head,no_head=branch(skeleton,value("SceneComponent","DoesSocketExist",self=mesh,InSocketName="head"))
    sampled=sample_fall_position(head,value("SceneComponent","GetSocketLocation",self=mesh,InSocketName="head"),"head")
    use_view,no_view=branch(join(missing,missing_mesh,no_head),valid(camera))
    view=sample_fall_position(use_view,value("PlayerCameraManager","GetCameraLocation",self=camera),"camera")
    chosen=after(join(sampled,view,no_view),call(api,"SelectDeathExit3744",
        Seconds=fall_elapsed("FallStart3744"),QuietSeconds=fall_elapsed("FallLastMove3744"),
        Playing=get("FallPlaying3744"),HasMoved=get("FallMotion3744"),Replaced=replaced))
    _,ready=branch(chosen,value("KismetStringLibrary","EqualEqual_StrStr",A=get("FallReason3744"),B="waiting"))
    ready=store(ready,"FallFadeStart3744",now())
    with_view,no_camera=branch(ready,valid(camera))
    cut,blend=branch(with_view,replaced)
    cut=after(cut,call("PlayerCameraManager","SetManualCameraFade",self=camera,
                       InFadeAmount="1",Color=charcoal,bInFadeAudio="false"))
    blend=store(blend,"FallStage3744","2")
    after(blend,call("PlayerCameraManager","StartCameraFade",self=camera,FromAlpha="0",ToAlpha="1",
                     Duration="0.23",Color=charcoal,bShouldFadeAudio="false",bHoldWhenFinished="true"))
    finish=store(join(faded,cut,no_camera),"FallStage3744","3")
    finish=after(finish,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="WatchDeathFall3744"))
    finish=after(finish,call(api,"RecordDeathView3744"))
    after(finish,call("GameplayStatics","OpenLevel",LevelName="/Game/DungeonCrawler/Maps/Lobby_P",bAbsolute="true"))


def record_death_view():
    # Keep presentation evidence independent of the authoritative death slot.
    start,_=branch(entry(),get("PlanReady"))
    make=call("GameplayStatics","CreateSaveGameObject",SaveGameClass=record_class.get_path_name())
    start=store(after(start,make),"DeathViewRecord3744",(make,"ReturnValue"))
    start,_=branch(start,valid(get("DeathViewRecord3744")))
    events=g.add_get_member_variable_node("Events",record_class.get_path_name())
    wire(events,"self",get("DeathViewRecord3744"))
    def stamp(t):
        return value("KismetStringLibrary","BuildString_Double",InDouble=t)
    for item in ("DND3744.DeathView.1",get("PlanMatch"),get("PlanGeneration"),get("PlanDigest"),
                 get("FallReason3744"),get("FallPointSource3744"),get("FallMontage3744"),
                 stamp(get("FallStart3744")),stamp(get("FallFadeStart3744")),stamp(now())):
        start=after(start,call("KismetArrayLibrary","Array_Add",TargetArray=(events,"Events"),NewItem=item))
    after(start,call("GameplayStatics","SaveGameToSlot",SaveGameObject=get("DeathViewRecord3744"),
                     SlotName="DNDDeathView3744",UserIndex="0"))
