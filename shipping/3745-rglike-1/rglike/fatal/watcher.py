"""Author the mode-local listener for an independently observed damaging hit."""

from ue_input.author_input import Graph, function

ASSET = "/Game/DNDLocal/LowerFloor/BP_DNDRglHitWatch3745"
FINISH = "/Game/DNDLocal/LowerFloor/GE_DNDRglFinish3745"
MANAGER_CLASS = "/Game/DNDLocal/LowerFloor/BP_DNDRglRun3745.BP_DNDRglRun3745_C"
MANAGER_TAG = "DNDRglFatalLive3745"
HEALTH_ATTRIBUTE = "DCAttributeSet.Health"

GAS = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
ASC = "/Script/GameplayAbilities.AbilitySystemComponent"
ASYNC = "/Script/GameplayAbilities.AbilityAsync"
MATH = "KismetMathLibrary"
SYSTEM = "KismetSystemLibrary"

BIND = "RglBindFatal3745"
RELEASE = "RglReleaseFatal3745"
ATTACH = "RglAttachHitListeners3745"


def key(field):
    return "RglHit" + field + "3745"


def require(graph, flow, condition):
    return graph.branch(flow, condition)[0]


def ability(graph, actor):
    return graph.value(GAS, "GetAbilitySystemComponent", Actor=actor)


def math(graph, op, a, b, kind="Double"):
    if isinstance(a, str) and isinstance(b, tuple):
        # Type the polymorphic operator before assigning a literal operand.
        return graph.value(MATH, f"{op}_{kind}{kind}", B=b, A=a)
    return graph.value(MATH, f"{op}_{kind}{kind}", A=a, B=b)


def bound_owner(graph, flow):
    owner = graph.value("Actor", "GetOwner")
    flow = require(graph, flow, graph.valid(owner))
    flow = require(graph, flow, graph.value("Actor", "HasAuthority", self=owner))
    owner_class = graph.value("GameplayStatics", "GetObjectClass", Object=owner)
    soft = graph.value(SYSTEM, "Conv_ClassToSoftClassReference", Class=owner_class)
    path = graph.value(SYSTEM, "Conv_SoftClassReferenceToString", SoftClassReference=soft)
    flow = require(graph, flow, graph.value("KismetStringLibrary", "EqualEqual_StrStr", A=path, B=MANAGER_CLASS))
    return require(graph, flow, graph.value("Actor", "ActorHasTag", self=owner, Tag=MANAGER_TAG))


def living_pair(graph, flow, hero, enemy):
    flow = require(graph, flow, graph.value("Actor", "HasAuthority"))
    flow = bound_owner(graph, flow)
    for actor in (hero, enemy):
        flow = require(graph, flow, graph.valid(actor))
        flow = require(graph, flow, graph.value("Actor", "HasAuthority", self=actor))
    _, flow = graph.branch(flow, graph.same(hero, enemy))
    player = graph.value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    flow = require(graph, flow, graph.same(hero, player))
    for actor in (hero, enemy):
        component = ability(graph, actor)
        flow = require(graph, flow, graph.valid(component))
        death = graph.value(ASC, "GetGameplayTagCount", self=component, GameplayTag='(TagName="Mode.Death")')
        flow = require(graph, flow, math(graph, "EqualEqual", death, "0", "Int"))
    return flow


def armed(graph, flow):
    flow = require(graph, flow, graph.get(key("Live")))
    _, flow = graph.branch(flow, graph.get(key("Applying")))
    hero, enemy = graph.get(key("Hero")), graph.get(key("Enemy"))
    flow = living_pair(graph, flow, hero, enemy)
    for name, actor in (("Hero", hero), ("Enemy", enemy)):
        flow = require(graph, flow, graph.same(ability(graph, actor), graph.get(key(name + "ASC"))))
    return flow


def async_node(graph, name, **inputs):
    actions = [str(action) for action in graph.editor.list_available_nodes([]) if name in str(action).lower()]
    assert len(actions) == 1, actions
    node = graph.editor.create_node_from_name(actions[0], graph.u.Vector2D(), [])
    assert node, name
    for pin, data in inputs.items():
        graph.wire(node, pin, data)
    return node


def reset(graph, flow):
    # Disable callbacks before canceling either proxy.
    flow = graph.set(flow, key("Live"), "false")
    flow = graph.set(flow, key("Pending"), "false")
    flow = graph.set(flow, key("Applying"), "false")
    for field in ("HealthTask", "EffectTask"):
        task = graph.get(key(field))
        valid, absent = graph.branch(flow, graph.valid(task))
        ended = graph.run(valid, ASYNC, "EndAction", self=task)
        flow = graph.set(graph.join(ended, absent), key(field))
    for field in ("Hero", "Enemy", "HeroASC", "EnemyASC", "Health"):
        flow = graph.set(flow, key(field))


def bind(graph, owner):
    entry = graph.entry()
    hero, enemy, health = ((entry[0], name) for name in ("Hero", "Enemy", "Health"))
    flow = graph.run(entry, owner, RELEASE)
    flow = living_pair(graph, flow, hero, enemy)
    flow = require(graph, flow, graph.value(GAS, "IsValid", Attribute=health))
    health_name = graph.value(GAS, "GetDebugStringFromGameplayAttribute", Attribute=health)
    flow = require(graph, flow, graph.value("KismetStringLibrary", "EqualEqual_StrStr",
                                           A=health_name, B=HEALTH_ATTRIBUTE))
    for actor in (hero, enemy):
        attr = graph.call(ASC, "GetGameplayAttributeValue", self=ability(graph, actor), Attribute=health)
        flow = require(graph, flow, (attr, "bFound"))
        flow = require(graph, flow, math(graph, "Greater", (attr, "ReturnValue"), "0"))
    for field, data in (("Hero", hero), ("Enemy", enemy), ("Health", health),
                        ("HeroASC", ability(graph, hero)), ("EnemyASC", ability(graph, enemy))):
        flow = graph.set(flow, key(field), data)
    for field in ("Count", "OriginalDamage", "Supplement"):
        flow = graph.set(flow, key(field), "0")
    graph.run(flow, owner, ATTACH)


def health_changed(graph, listener):
    flow = armed(graph, (listener, "Changed"))
    # Every new change invalidates the previous sample. Only a surviving fall
    # can pair with the confirmation; a native death has already resolved.
    flow = graph.set(flow, key("Pending"), "false")
    old, new = (listener, "OldValue"), (listener, "NewValue")
    flow = require(graph, flow, math(graph, "Greater", new, "0"))
    flow = require(graph, flow, math(graph, "Greater", old, new))
    frame = graph.value(SYSTEM, "GetFrameCount")
    flow = graph.set(flow, key("Frame"), frame)
    flow = graph.set(flow, key("After"), new)
    flow = graph.set(flow, key("Damage"), math(graph, "Subtract", old, new))
    graph.set(flow, key("Pending"), "true")


def effect_applied(graph, listener, finish_class):
    flow = armed(graph, (listener, "OnApplied"))
    flow = require(graph, flow, graph.get(key("Pending")))
    # A second notification for the same initial periodic tick cannot reuse
    # this sample; an unrelated effect also consumes it on first sight.
    flow = graph.set(flow, key("Pending"), "false")
    flow = require(graph, flow, math(graph, "EqualEqual", graph.get(key("Frame")),
                                    graph.value(SYSTEM, "GetFrameCount"), "Int64"))
    flow = require(graph, flow, graph.same((listener, "Source"), graph.get(key("Hero"))))
    spec = listener, "SpecHandle"
    context_node = graph.call(GAS, "GetEffectContext", SpecHandle=spec)
    context = context_node, "ReturnValue"
    flow = graph.after(flow, context_node)
    with_hit, no_hit = graph.branch(flow, graph.value(GAS, "EffectContextHasHitResult", EffectContext=context))
    impact = graph.call("GameplayStatics", "BreakHitResult",
                        Hit=graph.value(GAS, "EffectContextGetHitResult", EffectContext=context))
    enemy = graph.get(key("Enemy"))
    with_hit = require(graph, with_hit, graph.same((impact, "HitActor"), enemy))
    flow = graph.join(with_hit, no_hit)
    target, source = graph.get(key("EnemyASC")), graph.get(key("HeroASC"))
    health = graph.get(key("Health"))
    current = graph.call(ASC, "GetGameplayAttributeValue", self=target, Attribute=health)
    flow = require(graph, flow, (current, "bFound"))
    flow = require(graph, flow, math(graph, "EqualEqual", (current, "ReturnValue"), graph.get(key("After"))))
    delta_node = graph.call(GAS, "GetModifiedAttributeMagnitude", SpecHandle=spec, Attribute=health)
    flow = graph.after(flow, delta_node)
    delta = delta_node, "ReturnValue"
    flow = require(graph, flow, math(graph, "Less", delta, "0"))
    damage = graph.get(key("Damage"))
    flow = require(graph, flow, graph.value(MATH, "NearlyEqual_FloatFloat", A=damage,
                                          B=math(graph, "Subtract", "0", delta), ErrorTolerance="0.001"))
    flow = require(graph, flow, math(graph, "Less", damage, "9999"))
    extra = math(graph, "Subtract", "9999", damage)
    outgoing = graph.value(ASC, "MakeOutgoingSpec", self=source,
                           GameplayEffectClass=finish_class, Level="1", Context=context)
    magnitude = graph.call(GAS, "AssignSetByCallerMagnitude", SpecHandle=outgoing,
                           DataName="RglFatalDelta", Magnitude=math(graph, "Subtract", "0", extra))
    flow = graph.set(flow, key("OriginalDamage"), damage)
    flow = graph.set(flow, key("Supplement"), extra)
    flow = graph.set(flow, key("Count"), math(graph, "Add", graph.get(key("Count")), "1", "Int"))
    flow = graph.set(flow, key("Applying"), "true")
    flow = graph.after(flow, magnitude)
    flow = graph.run(flow, ASC, "BP_ApplyGameplayEffectSpecToTarget", self=source,
                     SpecHandle=(magnitude, "ReturnValue"), Target=target)
    graph.set(flow, key("Applying"), "false")


def author(u):
    """Create the watcher after authoring the independent finish effect."""
    lib = u.BlueprintEditorLibrary
    finish_class = u.EditorAssetLibrary.load_blueprint_class(FINISH)
    assert finish_class, FINISH
    bp = lib.create_blueprint_asset_with_parent(ASSET, u.Actor)
    assert bp, ASSET
    ref, basic = lib.get_object_reference_type, lib.get_basic_type_by_name
    health = lib.get_struct_type(u.GameplayAttribute.static_struct())
    fields = {
        **{name: ref(u.Actor) for name in ("Hero", "Enemy")},
        **{name: ref(u.AbilitySystemComponent) for name in ("HeroASC", "EnemyASC")},
        **{name: ref(u.AbilityAsync) for name in ("HealthTask", "EffectTask")},
        **{name: basic("bool") for name in ("Live", "Pending", "Applying")},
        **{name: basic("real") for name in ("After", "Damage", "OriginalDamage", "Supplement")},
        "Health": health, "Frame": basic("int64"), "Count": basic("int"),
    }
    for name, kind in fields.items():
        assert lib.add_member_variable(bp, key(name), kind), name
    function(bp, BIND, Hero=ref(u.Actor), Enemy=ref(u.Actor), Health=health)
    function(bp, RELEASE)
    events = Graph(bp, "EventGraph")
    attach = events.editor.add_custom_event_node(ATTACH)
    assert attach
    assert lib.compile_blueprint(bp)
    generated = lib.generated_class(bp)
    owner = generated.get_path_name()
    bind(Graph(bp, BIND), owner)
    release = Graph(bp, RELEASE)
    reset(release, release.entry())

    end = lib.add_event_override(bp, "ReceiveEndPlay", u.IntPoint(0, 0))
    assert end
    events.run((end, "then"), owner, RELEASE)
    enemy = events.get(key("Enemy"))
    changed = async_node(events, "waitforattributechanged", TargetActor=enemy,
                         Attribute=events.get(key("Health")), OnlyTriggerOnce="false")
    applied = async_node(events, "waitgameplayeffectappliedtoactor", TargetActor=enemy,
                         TriggerOnce="false", ListenForPeriodicEffect="true")
    flow = events.set(events.after((attach, "then"), changed), key("HealthTask"), (changed, "AsyncTaskProxy"))
    flow = require(events, flow, events.valid(events.get(key("HealthTask"))))
    flow = events.set(events.after(flow, applied), key("EffectTask"), (applied, "AsyncTaskProxy"))
    flow = require(events, flow, events.valid(events.get(key("EffectTask"))))
    events.set(flow, key("Live"), "true")
    health_changed(events, changed)
    effect_applied(events, applied, finish_class.get_path_name())
    assert lib.compile_blueprint(bp), [str(lib.get_node_title(n)) for n in events.editor.list_nodes_with_errors()]
    assert u.EditorAssetLibrary.save_loaded_asset(bp)
    return lib.generated_class(bp)
