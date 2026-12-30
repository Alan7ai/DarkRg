# Inlined in the local manager. Exact names from research/evidence/asset-index.tsv.
# The skill route and the weapon action have separate GAS instances.
def build_whirlwind_observer():
    global g
    previous_graph = g
    weapons = ("Bardiche", "BattleAxe", "DoubleAxe", "FellingAxe", "Glaive",
               "Quarterstaff", "WarMaul", "Zweihander")
    weapon_classes = tuple("GA_"+w+"Whirlwind_C" for w in weapons)
    montages = ("AM_Barbarian_Whirlwind_TwoHand", "AM_WP_FellingAxe_Whirlwind") + tuple(
        "AM_"+w+"_Whirlwind" for w in ("Bardiche", "BattleAxe", "DoubleAxe", "FellingAxe",
                                       "Quaterstaff", "WarMaul", "Zweihander"))
    gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    api = "/Script/GameplayAbilities.GameplayAbility"
    module = L.generated_class(bp).get_path_name()
    skill, weapon = "WhirlwindSkill3745", "WhirlwindWeapon3745"
    observer, quiet, conflict = "WhirlwindAnim3745", "WhirlwindQuiet3745", "WhirlwindConflict3745"

    def run(flow, proc, **args):
        return after(flow,call(module,proc,**args))

    def contains_name(name, options):
        # '|' is illegal inside UObject names. Delimit both sides for an
        # exact membership test without evaluating a pure pin for every name.
        token = value("KismetStringLibrary","Concat_StrStr",A="|",B=name)
        token = value("KismetStringLibrary","Concat_StrStr",A=token,B="|")
        return value("KismetStringLibrary","Contains",SearchIn="|"+"|".join(options)+"|",
                     Substring=token,bUseCase="true")

    def note(flow, stage, obj, field="Whirlwind3745"):
        write,buffer = branch(flow,valid(get("Record")))
        row = crypt_actor_field(stage,"time",hallway_text("real",now()))
        row = crypt_actor_field(row,"object",hallway_text("object",obj))
        pending = get("SkillActionPending3745")
        full,buffer = branch(buffer,value("KismetMathLibrary","GreaterEqual_IntInt",
            A=value("KismetArrayLibrary","Array_Length",TargetArray=pending),B="512"))
        buffered = after(buffer,call("KismetArrayLibrary","Array_Add",TargetArray=pending,
            NewItem=value("KismetStringLibrary","Concat_StrStr",A=field+"=",B=row)))
        return join(full,buffered,floor1_record(write,field,row))

    def local(flow):
        pawn, pc = get("RoundCharacter3744"), get("RoundController3744")
        mesh_node = g.add_get_member_variable_node("Mesh","/Script/Engine.Character")
        wire(mesh_node,"self",pawn)
        mesh = mesh_node,"Mesh"
        anim = value("SkeletalMeshComponent","GetAnimInstance",self=mesh)
        asc = value(gas,"GetAbilitySystemComponent",Actor=pawn)
        failures = []
        for check in (value("KismetMathLibrary","Not_PreBool",A=get("EndingRound3744")),
                      valid(pawn),valid(pc),equal(pawn,get("RoundPawn3744")),
                      equal(pawn,value("Controller","K2_GetPawn",self=pc)),
                      value("Controller","IsLocalController",self=pc),
                      value("Actor","HasAuthority",self=pawn),valid(mesh),valid(anim),valid(asc)):
            flow,reject = branch(flow,check)
            failures.append(reject)
        return flow,join(*failures),pawn,anim,asc

    def live(flow, obj, pawn, asc):
        flow,_ = branch(flow,value(gas,"IsGameplayAbilityActive",GameplayAbility=obj))
        flow,_ = branch(flow,equal(value(api,"GetAvatarActorFromActorInfo",self=obj),pawn))
        flow,_ = branch(flow,equal(value(api,"GetAbilitySystemComponentFromActorInfo",self=obj),asc))
        return flow

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ResetWhirlwind3745")
    reset = store(entry(),quiet,"false")
    reset = store(reset,conflict,"false")
    for field in (skill,weapon,observer):
        reset = reset_ref(reset,field)

    # Snapshot only while the player is visibly performing the action.
    # Never invoke GAS while traversing the list and never act on a CDO.
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CaptureWhirlwind3745")
    pawn = get("RoundCharacter3744")
    asc = value(gas,"GetAbilitySystemComponent",Actor=pawn)
    gather = reset_ref(reset_ref(entry(),skill),weapon)
    handles = call("/Script/GameplayAbilities.AbilitySystemComponent","GetAllAbilities",self=asc)
    each = foreach(after(gather,handles),(handles,"OutAbilityHandles"))
    spec = call(gas,"GetGameplayAbilityFromSpecHandle",AbilitySystem=asc,AbilitySpecHandle=(each,"Array Element"))
    obj = spec,"ReturnValue"
    gather,_ = branch((each,"LoopBody"),(spec,"bIsInstance"))
    gather,_ = branch(gather,valid(obj))
    kind = value("KismetSystemLibrary","GetClassDisplayName",
                 Class=value("GameplayStatics","GetObjectClass",Object=obj))
    gather,_ = branch(gather,contains_name(kind,weapon_classes+("GA_Whirlwind_C",)))
    gather = live(gather,obj,pawn,asc)
    route,attack = branch(gather,value("KismetStringLibrary","EqualEqual_StrStr",A=kind,B="GA_Whirlwind_C"))
    for flow,field in ((route,skill),(attack,weapon)):
        duplicate,unique = branch(flow,valid(get(field)))
        store(duplicate,conflict,"true")
        store(unique,field,obj)

    # Weapon completion may synchronously complete the route, change the
    # avatar or start another montage. Revalidate separately on each call.
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FinishWhirlwind3745")
    obj = entry()[0],"Subject"
    finish,_,pawn,anim,asc = local(entry())
    finish,_ = branch(finish,equal(anim,get(observer)))
    _,finish = branch(finish,value("AnimInstance","IsAnyMontagePlaying",self=anim))
    finish,_ = branch(finish,valid(obj))
    finish,_ = branch(finish,value("KismetMathLibrary","BooleanOR",
        A=equal(obj,get(weapon)),B=equal(obj,get(skill))))
    finish = live(finish,obj,pawn,asc)
    finish = note(finish,"ending-local",obj)
    finished = after(finish,call(api,"K2_EndAbilityLocally",self=obj))
    alive,removed = branch(finished,valid(obj))
    active,ended = branch(alive,value(gas,"IsGameplayAbilityActive",GameplayAbility=obj))
    note(active,"still-active",obj)
    note(join(ended,removed),"ended-local",obj)

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"WatchWhirlwind3745")
    flow,invalid,pawn,anim,asc = local(entry())
    montage = value("Character","GetCurrentMontage",self=pawn)
    # Reuse the timer and the local pawn check. No new work on idle frames
    # beyond checking for a tracked instance. Only capture traverses specs.
    sample,skip = branch(flow,value("KismetMathLibrary","BooleanOR",
        A=valid(get("SkillActionMontage3745")),B=valid(montage)))
    flow = join(skip,run(sample,"WatchSkillAction3745"))
    reset,invalid = branch(invalid,valid(get("SkillActionMontage3745")))
    invalid = join(invalid,run(reset,"ResetSkillAction3745"))
    playing,idle = branch(flow,valid(montage))
    name = value("KismetSystemLibrary","GetObjectName",Object=montage)
    spin,other = branch(playing,contains_name(name,montages))
    seen,start = branch(spin,valid(get(observer)))
    same,changed = branch(seen,equal(anim,get(observer)))
    start = store(note(start,"playing",montage),observer,anim)
    run(store(join(same,start),quiet,"false"),"CaptureWhirlwind3745")

    # Character.GetCurrentMontage can become null at blend-out start.
    # Require complete retirement from this exact AnimInstance and a second
    # idle sample for the native callbacks. No fixed cast duration.
    idle,_ = branch(idle,valid(get(observer)))
    idle,replaced = branch(idle,equal(anim,get(observer)))
    blending,idle = branch(idle,value("AnimInstance","IsAnyMontagePlaying",self=anim))
    store(blending,quiet,"false")
    done,first = branch(idle,get(quiet))
    store(first,quiet,"true")
    ambiguous,done = branch(done,get(conflict))
    done = note(done,"animation-ended",get(weapon))
    done = run(done,"FinishWhirlwind3745",Subject=get(weapon))
    done = run(done,"FinishWhirlwind3745",Subject=get(skill))
    abort,_ = branch(join(invalid,other,changed,replaced,ambiguous),valid(get(observer)))
    run(join(done,note(abort,"discarded",get(observer))),"ResetWhirlwind3745")

    # Only the GA which GAS itself associates with the observed montage can
    # enter this path. In particular the DualStrike item grant is not an attack.
    # See qa/skill-catalog/catalog.json for native classes and status tags.
    dedicated = {
        "AM_Skill_TumblingB": ("GA_Tumbling_C",),
        "AM_Skill_DualStrike": ("GA_DualStrike_Route_C",),
        "AM_Skill_PommelStrike_RightHand": ("GA_Item_PommelStrike_C",),
        **{"AM_"+shield+"_Slam": ("GA_"+shield+"_ShieldSlam_C",)
           for shield in ("HeaterShield","Buckler","LanternShield","RoundShield","Pavise")},
    }
    delayed = {
        "AM_Rogue_Base_Instant": ("Rupture","CutThroat","WeakpointAttack","Hide"),
        "AM_Fighter_Base_Instant": ("VictoryStrike","AchillesStrike","AdrenalineRush","PerfectBlock"),
        "AM_Barbarian_Base_Instant": ("BloodExchange","RecklessAttack","WarSacrifice"),
        "AM_Cleric_Base_Instant": ("DivineProtection","Smite"),
        "AM_Ranger_Base_Instant": ("ForcefulShot","PenetratingShot","QuickFire","TrueShot"),
        "AM_Wizard_Base_Instant": ("ArcaneShield","BlowofCorruption","IntenseFocus"),
    }
    allowed = {**dedicated, **{key:tuple("GA_"+name+"_C" for name in names)
                                for key,names in delayed.items()}}
    subject, actor_anim = "SkillActionSubject3745", "SkillActionAnim3745"
    owner, observed = "SkillActionASC3745", "SkillActionMontage3745"
    duplicate, ready = "SkillActionConflict3745", "SkillActionQuiet3745"
    detached, armed = "SkillActionDetached3745", "SkillActionBuffSeen3745"

    def log_action(flow,stage,obj):
        return note(flow,stage,obj,"SkillAction3745")

    def class_name(obj):
        return value("KismetSystemLibrary","GetClassDisplayName",
                     Class=value("GameplayStatics","GetObjectClass",Object=obj))

    def is_name(name,expected):
        return value("KismetStringLibrary","EqualEqual_StrStr",A=name,B=expected)

    def has_buff(suffix):
        count = value("/Script/GameplayAbilities.AbilitySystemComponent","GetGameplayTagCount",
                      self=get(owner),GameplayTag='(TagName="State.ActorStatus.Buff.'+suffix+'")')
        return value("KismetMathLibrary","Greater_IntInt",A=count,B="0")

    def hide_active():
        result = has_buff("Hide")
        for residual in ("Invisible.Cloaking","Invisible.Perfect","Stealth.Steps"):
            result = value("KismetMathLibrary","BooleanOR",A=result,B=has_buff(residual))
        return result

    # These buffs outlive the cast. The native waiting GA owns the hit / stealth
    # callbacks; ending it here would also destroy those callbacks. The V2 skill
    # data grants two separate GE_Inf_TagOnly effects for the action itself.
    # Bind exact handles while the observed activation is fresh. A shared tag
    # count alone never authorizes removing an effect.
    asc_api = "/Script/GameplayAbilities.AbilitySystemComponent"
    waiting = sum(delayed.values(),())
    legacy = ("CutThroat","WeakpointAttack","VictoryStrike")

    def match_buff(src,obj):
        # Exact class / tag pairs. A different buff (even on a skill sharing
        # the same montage) cannot qualify this cast. No stance or form skills.
        kind = class_name(obj)
        present,absent = [],[]
        for suffix in waiting:
            selected,src = branch(src,is_name(kind,"GA_"+suffix+"_C"))
            tag = "ArcaneShield.State" if suffix == "ArcaneShield" else suffix
            yes,no = branch(selected,hide_active() if suffix == "Hide" else has_buff(tag))
            present.append(yes)
            absent.append(no)
        return join(*present),join(*absent),src
    parts = ("Animating", "Activate")
    bound = "RogueActionBound3745"
    started = "RogueActionStart3745"

    def action_tag(part):
        return '(TagName="State.Character.Act.Skill.' + part + '")'

    def action_count(part):
        return value(asc_api,"GetGameplayTagCount",self=get(owner),GameplayTag=action_tag(part))

    def only_one(x):
        return value("KismetMathLibrary","EqualEqual_IntInt",A=x,B="1")

    def same_handle(a,b):
        return value(gas,"EqualEqual_ActiveGameplayEffectHandle",A=a,B=b)

    def handle_name(part):
        return "Rogue"+part+"3745"

    def seen_name(part):
        return "Rogue"+part+"Seen3745"

    def inspect_action(src,part,bind):
        rejects = []

        def require(pin,test):
            ok,failed = branch(pin,test)
            rejects.append(failed)
            return ok

        # An already released action needs no intervention. A later or
        # ambiguous replacement may never be borrowed from a different cast.
        absent,check = branch(src,value("KismetMathLibrary","EqualEqual_IntInt",A=action_count(part),B="0"))
        check = require(check,only_one(action_count(part)))
        if not bind:
            check = require(check,get(seen_name(part)))
        lookup = call(asc_api,"GetActiveEffects",self=get(owner),Query=get("Rogue"+part+"Query3745"))
        found = lookup,"ReturnValue"
        check = require(after(check,lookup),only_one(value("KismetArrayLibrary","Array_Length",TargetArray=found)))
        handle = call("KismetArrayLibrary","Array_Get",TargetArray=found,Index="0"),"Item"
        if not bind:
            check = require(check,same_handle(handle,get(handle_name(part))))
        definition = value(gas,"GetGameplayEffectFromActiveEffectHandle",ActiveHandle=handle)
        check = require(check,valid(definition))
        check = require(check,is_name(class_name(definition),"GE_Inf_TagOnly_C"))
        stacks = call(gas,"GetActiveGameplayEffectStackCount",ActiveHandle=handle)
        check = require(after(check,stacks),only_one((stacks,"ReturnValue")))
        if bind:
            start = call(gas,"GetActiveGameplayEffectStartTime",ActiveHandle=handle)
            check = after(check,start)
            age = value("KismetMathLibrary","Subtract_DoubleDouble",A=now(),B=(start,"ReturnValue"))
            check = require(check,value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=age,B="0"))
            check = require(check,value("KismetMathLibrary","LessEqual_DoubleDouble",A=age,B="0.4"))
            check = store(check,handle_name(part),handle)
            check = store(check,seen_name(part),"true")
        else:
            absent = store(absent,seen_name(part),"false")
        return join(absent,check),join(*rejects)

    def separate_actions(src):
        both,one = branch(src,value("KismetMathLibrary","BooleanAND",
            A=get(seen_name(parts[0])),B=get(seen_name(parts[1]))))
        same,distinct = branch(both,same_handle(get(handle_name(parts[0])),get(handle_name(parts[1]))))
        return join(one,distinct),same

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"BindRogueActions3745")
    flow = entry()
    for part in parts:
        flow = store(flow,seen_name(part),"false")
    age = value("KismetMathLibrary","Subtract_DoubleDouble",A=now(),B=get(started))
    flow,late = branch(flow,value("KismetMathLibrary","LessEqual_DoubleDouble",A=age,B="0.4"))
    rejects = [late]
    for part in parts:
        flow,failed = inspect_action(flow,part,True)
        rejects.append(failed)
    flow,same = separate_actions(flow)
    valid_pair,none = branch(flow,value("KismetMathLibrary","BooleanOR",
        A=get(seen_name(parts[0])),B=get(seen_name(parts[1]))))
    log_action(store(valid_pair,bound,"true"),"cast-bound",get(subject))
    log_action(none,"cast-no-action",get(subject))
    log_action(join(same,*rejects),"cast-ambiguous",get(subject))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RetireRogueActions3745")
    # Caller has rechecked the live ability, actor, component and two idle
    # samples. Preflight both handles before either can be released.
    flow,_ = branch(entry(),get(bound))
    flow = store(flow,bound,"false")
    rejects = []
    for part in parts:
        flow,failed = inspect_action(flow,part,False)
        rejects.append(failed)
    log_action(join(*rejects),"cast-changed",get(subject))
    for part in parts:
        remove,skip = branch(flow,get(seen_name(part)))
        # Removing one effect may synchronously end the GA, move the avatar
        # or begin another action. Never follow it into a different activation.
        remove,_,pawn,anim,asc = local(remove)
        remove,_ = branch(remove,valid(get(subject)))
        remove,_ = branch(remove,equal(anim,get(actor_anim)))
        remove,_ = branch(remove,equal(asc,get(owner)))
        remove = live(remove,get(subject),pawn,asc)
        _,remove = branch(remove,valid(value("Character","GetCurrentMontage",self=pawn)))
        _,remove = branch(remove,value("AnimInstance","IsAnyMontagePlaying",self=anim))
        remove,_,_ = match_buff(remove,get(subject))
        remove,_ = branch(remove,only_one(action_count(part)))
        # The first removal can synchronously replace or stack the other GE.
        remove,_ = inspect_action(remove,part,False)
        remove,_ = branch(remove,get(seen_name(part)))
        drop = call(asc_api,"RemoveActiveGameplayEffect",self=get(owner),
                    Handle=get(handle_name(part)),StacksToRemove="1")
        done,failed = branch(after(remove,drop),(drop,"ReturnValue"))
        log_action(failed,"cast-remove-failed",get(subject))
        flow = join(skip,log_action(done,"released-"+part.lower(),get(subject)))
    log_action(flow,"cast-retired",get(subject))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ResetSkillAction3745")
    reset = entry()
    for field in (subject,actor_anim,owner,observed):
        reset = reset_ref(reset,field)
    for field in (duplicate,ready,detached,armed,bound):
        reset = store(reset,field,"false")

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CaptureSkillAction3745")
    asc = get(owner)
    handles = call("/Script/GameplayAbilities.AbilitySystemComponent","GetAllAbilities",self=asc)
    each = foreach(after(entry(),handles),(handles,"OutAbilityHandles"))
    spec = call(gas,"GetGameplayAbilityFromSpecHandle",AbilitySystem=asc,AbilitySpecHandle=(each,"Array Element"))
    obj = spec,"ReturnValue"
    gather,_ = branch((each,"LoopBody"),(spec,"bIsInstance"))
    gather,_ = branch(gather,valid(obj))
    gather,_ = branch(gather,contains_name(class_name(obj),sum(allowed.values(),())))
    gather = live(gather,obj,get("RoundCharacter3744"),asc)
    gather,_ = branch(gather,equal(value(api,"GetCurrentMontage",self=obj),get(observed)))
    name = value("KismetSystemLibrary","GetObjectName",Object=get(observed))
    matches = []
    for montage_name,classes in allowed.items():
        candidate,gather = branch(gather,is_name(name,montage_name))
        accepted,_ = branch(candidate,contains_name(class_name(obj),classes))
        matches.append(accepted)
    multiple,unique = branch(join(*matches),valid(get(subject)))
    store(multiple,duplicate,"true")
    store(unique,subject,obj)

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"WatchSkillAction3745")
    flow,invalid,pawn,anim,asc = local(entry())
    montage = value("Character","GetCurrentMontage",self=pawn)
    tracking,start = branch(flow,valid(get(observed)))
    start,_ = branch(start,valid(montage))
    name = value("KismetSystemLibrary","GetObjectName",Object=montage)
    start,_ = branch(start,contains_name(name,tuple(allowed)))
    start = store(store(store(start,observed,montage),actor_anim,anim),owner,asc)
    start = run(start,"CaptureSkillAction3745")
    start,miss = branch(start,valid(get(subject)))
    conflict,start = branch(start,get(duplicate))
    log_action(miss,"unmatched",montage)
    log_action(conflict,"ambiguous",montage)
    start = log_action(log_action(start,"playing",montage),"captured",get(subject))
    start = store(start,started,now())

    # A miss or ambiguity remains inert until that montage leaves the pawn.
    # Do not rescan the whole ASC at 10 Hz or pick up a later activation.
    tracking,replaced = branch(tracking,equal(get(actor_anim),anim))
    tracking,changed = branch(tracking,equal(get(owner),asc))
    tracking,missing = branch(tracking,valid(get(subject)))
    ambiguous,tracking = branch(tracking,get(duplicate))
    _,retired = branch(join(missing,ambiguous),equal(montage,get(observed)))
    obj = get(subject)
    tracking,native = branch(tracking,value(gas,"IsGameplayAbilityActive",GameplayAbility=obj))
    native = log_action(native,"ended-native",obj)
    flow = join(tracking,start)
    flow,foreign = branch(flow,equal(value(api,"GetAvatarActorFromActorInfo",self=obj),pawn))
    flow,wrong = branch(flow,equal(value(api,"GetAbilitySystemComponentFromActorInfo",self=obj),asc))
    current = value(api,"GetCurrentMontage",self=obj)
    attached,released = branch(flow,valid(current))
    attached,switched = branch(attached,equal(current,get(observed)))
    recast,attached = branch(attached,get(detached))
    flow = join(attached,store(released,detached,"true"))

    # Once the specific buff is live, wait only for the physical cast to
    # retire. Do not require a successful attack before permitting attack.
    active_buff,gone,flow = match_buff(flow,obj)
    seen,first = branch(active_buff,get(armed))
    first = store(log_action(first,"buff-active",obj),armed,"true")
    first = run(first,"BindRogueActions3745")
    # Keep the original post-consumption fallback for the three old skills
    # only if there was no handle to release. Never end a live waiting buff.
    old = contains_name(class_name(obj),tuple("GA_"+x+"_C" for x in legacy))
    fallback = value("KismetMathLibrary","BooleanAND",A=old,
        B=value("KismetMathLibrary","Not_PreBool",A=get(bound)))
    pending,cast = branch(join(seen,first),fallback)
    store(pending,ready,"false")
    actor_playing,idle = branch(cast,valid(montage))
    own,other = branch(actor_playing,equal(montage,get(observed)))
    blend,idle = branch(idle,value("AnimInstance","IsAnyMontagePlaying",self=anim))
    store(join(own,blend),ready,"false")
    check,first = branch(idle,get(ready))
    store(first,ready,"true")
    check = run(check,"RetireRogueActions3745")
    expired,unseen = branch(gone,get(armed))
    consumed,expired = branch(expired,fallback)
    unseen,_ = branch(unseen,get(detached))
    run(join(check,log_action(other,"different-action",obj),log_action(expired,"effect-ended",obj),
             log_action(unseen,"buff-unobserved",obj)),"ResetSkillAction3745")

    action,interrupted = branch(flow,value("KismetMathLibrary","BooleanOR",
        A=value("KismetMathLibrary","Not_PreBool",A=valid(montage)),B=equal(montage,get(observed))))
    flow,busy = branch(join(action,consumed),get(detached))
    playing,idle = branch(flow,value("AnimInstance","IsAnyMontagePlaying",self=anim))
    store(join(busy,playing),ready,"false")
    finish,first = branch(idle,get(ready))
    store(first,ready,"true")
    finish = log_action(finish,"action-retired",obj)
    finish = log_action(finish,"ending-local",obj)
    finish = after(finish,call(api,"K2_EndAbilityLocally",self=obj))
    alive,removed = branch(finish,valid(obj))
    active,ended = branch(alive,value(gas,"IsGameplayAbilityActive",GameplayAbility=obj))
    failed = log_action(active,"still-active",obj)
    done = log_action(join(ended,removed),"ended-local",obj)
    abort,_ = branch(join(invalid,replaced,changed,foreign,wrong,switched,recast,interrupted),
                     valid(get(observed)))
    run(join(done,failed,native,retired,log_action(abort,"discarded",get(observed))),
        "ResetSkillAction3745")
    g = previous_graph


build_whirlwind_observer()
