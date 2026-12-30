"""Missing local notifications for verified original mechanism groups."""

_SECRET_GAS = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
_SECRET_ASC = "/Script/GameplayAbilities.AbilitySystemComponent"


def rgl_secret_read(suffix):
    return call("KismetArrayLibrary", "Array_Get", TargetArray=get("RglSecret" + suffix),
                Index=rr_arg("Index")), "Item"


def rgl_secret_write(flow, suffix, item):
    return after(flow, call("KismetArrayLibrary", "Array_Set", TargetArray=get("RglSecret" + suffix),
                            Index=rr_arg("Index"), Item=item, bSizeToFit="false"))


def rgl_secret_has(ability, tag):
    count = value(_SECRET_ASC, "GetGameplayTagCount", self=ability, GameplayTag='(TagName="' + tag + '")')
    return rr_math("Greater_IntInt", A=count, B="0")


def rgl_secret_door(flow, level, name, active, gate, receiver_query):
    gate_asc = value(_SECRET_GAS, "GetAbilitySystemComponent", Actor=gate)
    flow, _ = branch(flow, valid(gate_asc))
    expected = "Open" if active else "Close"
    covered, flow = branch(flow, rgl_secret_has(gate_asc, "State.Interactable." + expected))
    rgl_secret_note(covered, level, name, "native-door-response")
    if active:
        check, neutral = branch(flow, rr_same_string(receiver_query, "closed-open"))
        closed, _ = branch(check, rgl_secret_has(gate_asc, "State.Interactable.Close"))
        flow = join(closed, neutral)
    else:
        flow, _ = branch(flow, rgl_secret_has(gate_asc, "State.Interactable.Open"))
    mesh = value("Actor", "GetComponentByClass", self=gate,
                 ComponentClass="/Script/Engine.SkeletalMeshComponent")
    flow, _ = branch(flow, valid(mesh))
    anim = value("SkeletalMeshComponent", "GetAnimInstance", self=mesh)
    flow, _ = branch(flow, valid(anim))
    animating, flow = branch(flow, value("AnimInstance", "Montage_IsPlaying", self=anim))
    rgl_secret_note(animating, level, name, "native-door-in-progress")
    if globals().get("_SWITCH_WHOLE_MAP", False):
        rgl_secret_note(flow, level, name, "ordinary-door-awaiting-native")
        return
    sent = after(flow, call(_SECRET_GAS, "SendGameplayEventToActor", Actor=gate,
                            EventTag='(TagName="Ability.Props.' + expected + '")'))
    sent = rgl_secret_note(sent, level, name, "native-door-event-" + expected.lower())
    confirmed, pending = branch(sent, rgl_secret_has(gate_asc, "State.Interactable." + expected))
    rgl_secret_note(confirmed, level, name, "native-door-response-confirmed")
    rgl_secret_note(pending, level, name, "native-door-response-pending")


def rgl_secret_sequence(flow, level, name, active, mode, target, expected_sequence, receiver_query):
    # DCLevelSequenceActor::ProcessSequence calls Play for the authored
    # Activate tag and PlayReverse for Deactivate. The tutorial host lacks
    # the server context required by that method. Use the same existing
    # player's native playback operation and the placed sequence bindings.
    one_use = rr_math("BooleanOR", A=rr_same_string(mode, "once"),
                      B=rr_same_string(mode, "once-activate-only"))
    object_path = value(_SECRET_SYSTEM, "GetPathName", Object=target)
    _, flow = branch(flow, value("KismetArrayLibrary", "Array_Contains",
                                TargetArray=get("RglSecretSpentTargets"), ItemToFind=object_path))
    if not active:
        _, flow = branch(flow, one_use)
    flow, scene = crypt_cast_widget(flow, target, u.LevelSequenceActor.static_class())
    flow, _ = branch(flow, valid(scene))
    scene_type = "/Script/LevelSequence.LevelSequenceActor"
    player_type = "/Script/MovieScene.MovieSceneSequencePlayer"
    sequence = value(scene_type, "GetSequence", self=scene)
    flow, _ = branch(flow, valid(sequence))
    flow, _ = branch(flow, rr_same_string(value(_SECRET_SYSTEM, "GetPathName", Object=sequence), expected_sequence))
    player = value(scene_type, "GetSequencePlayer", self=scene)
    flow, _ = branch(flow, valid(player))
    flow, _ = branch(flow, equal(value(player_type, "GetSequence", self=player), sequence))
    flow, _ = branch(flow, rr_math("Greater_IntInt", A=value(player_type, "GetFrameDuration", self=player), B="0"))
    if not globals().get("_SWITCH_WHOLE_MAP", False):
        flow = rr_run(flow, "RglRepairNativeSequenceBindings", SequenceActor=scene)

    def seconds(method):
        frame = value(player_type, method, self=player)
        return value("/Script/TimeManagement.TimeManagementBlueprintLibrary", "Conv_QualifiedFrameTimeToSeconds",
                     InFrameTime=frame)

    def at_end(method):
        difference = rr_math("Abs", A=rr_math("Subtract_DoubleDouble", A=seconds("GetCurrentTime"), B=seconds(method)))
        return rr_math("Less_DoubleDouble", A=difference, B="0.05")

    end = "GetEndTime" if active else "GetStartTime"
    other_end = "GetStartTime" if active else "GetEndTime"
    reversed_player = value(player_type, "IsReversed", self=player)
    playing, stationary = branch(flow, value(player_type, "IsPlaying", self=player))
    reverse, forward = branch(playing, reversed_player)
    covered, opposite = (forward, reverse) if active else (reverse, forward)
    paused, stationary = branch(stationary, value(player_type, "IsPaused", self=player))
    # A reversible receiver can pause at the endpoint of its last motion.
    # Require that endpoint and a change of direction to leave the pause.
    resume, preserve = branch(paused, rr_same_string(receiver_query, "resume-at-opposite-end"))
    resume, same_direction = branch(resume, reversed_player if active else rr_math("Not_PreBool", A=reversed_player))
    resume, middle = branch(resume, at_end(other_end))
    rgl_secret_note(join(preserve, same_direction, middle), level, name, "native-sequence-paused")
    resume = rgl_secret_note(resume, level, name, "native-sequence-resuming-at-end")
    complete, stationary = branch(stationary, at_end(end))
    responded = join(covered, complete)
    consume, responded = branch(responded, one_use)
    responded = join(append(consume, "RglSecretSpentTargets", object_path), responded)
    rgl_secret_note(responded, level, name, "native-sequence-response")
    if globals().get("_SWITCH_WHOLE_MAP", False):
        # The full map owns ordinary opening, closing and all binding work.
        # Only the proven Stables endpoint pause can reach Play/PlayReverse.
        rgl_secret_note(join(opposite, stationary), level, name, "ordinary-sequence-awaiting-native")
        start = resume
    else:
        consume, start = branch(join(opposite, stationary, resume), one_use)
        start = join(append(consume, "RglSecretSpentTargets", object_path), start)
    started = after(start, call(player_type, "Play" if active else "PlayReverse", self=player))
    started = after(started, call("Actor", "FlushNetDormancy", self=scene))
    started = rgl_secret_note(started, level, name, "native-sequence-" + ("play" if active else "reverse"))
    confirmed, pending = branch(started, value(player_type, "IsPlaying", self=player))
    rgl_secret_note(confirmed, level, name, "native-sequence-playback-confirmed")
    rgl_secret_note(pending, level, name, "native-sequence-playback-pending")


def rgl_secret_receiver(flow, level, active, linker_root, rule, actors):
    name, cls, root_name, sequence, mode, spawned_class, receiver_query = (
        rgl_secret_field(rule, index) for index in range(6, 13))
    flow, target, root = rgl_secret_object(flow, level, name, cls, root_name)
    flow, _ = branch(flow, equal(value("SceneComponent", "GetAttachParent", self=root), linker_root))
    door, scene = branch(flow, rr_same_string(sequence, "-"))
    placed, spawned = branch(door, rr_same_string(spawned_class, "-"))
    rgl_secret_door(placed, level, name, active, target, receiver_query)
    spawned, actual = rgl_secret_find_owned(spawned, level, target, spawned_class, actors)
    rgl_secret_door(spawned, level, name, active, actual, receiver_query)
    rgl_secret_sequence(scene, level, name, active, mode, target, sequence, receiver_query)


def rgl_secret_find_owned(flow, level, marker, expected_class, actors):
    flow = store(reset_ref(flow, "RglSecretMatchedActor"), "RglSecretMatchedCount", "0")
    loop = foreach(flow, actors)
    candidate = loop, "Array Element"
    match, _ = branch((loop, "LoopBody"), valid(candidate))
    match, _ = branch(match, equal(value("Actor", "GetLevel", self=candidate), level))
    match, _ = branch(match, equal(value("Actor", "GetOwner", self=candidate), marker))
    candidate_class = value("GameplayStatics", "GetObjectClass", Object=candidate)
    path = value(_SECRET_SYSTEM, "Conv_SoftClassReferenceToString",
                 SoftClassReference=value(_SECRET_SYSTEM, "Conv_ClassToSoftClassReference", Class=candidate_class))
    match, _ = branch(match, rr_same_string(path, expected_class))
    match = store(match, "RglSecretMatchedCount", rr_math("Add_IntInt", A=get("RglSecretMatchedCount"), B="1"))
    store(match, "RglSecretMatchedActor", candidate)
    matched, _ = branch((loop, "Completed"), rr_math("EqualEqual_IntInt", A=get("RglSecretMatchedCount"), B="1"))
    return matched, get("RglSecretMatchedActor")


def rgl_secret_observe(flow, level, rule, actors):
    marker_name, marker_class, component, lever_class, linker_name = (
        rgl_secret_field(rule, index) for index in range(1, 6))
    flow, marker, marker_root = rgl_secret_object(flow, level, marker_name, marker_class, component)
    flow, _, linker_root = rgl_secret_object(flow, level, linker_name, "BP_GameObjectLinker_C", "DefaultSceneRoot")
    parent_name, parent_cls, parent_component = (rgl_secret_field(rule, index) for index in range(13, 16))
    direct, nested = branch(flow, rr_same_string(parent_name, "-"))
    marker_parent = value("SceneComponent", "GetAttachParent", self=marker_root)
    direct, _ = branch(direct, equal(marker_parent, linker_root))
    nested, _, group_root = rgl_secret_object(nested, level, parent_name, parent_cls, parent_component)
    nested, _ = branch(nested, equal(marker_parent, group_root))
    group_parent = value("SceneComponent", "GetAttachParent", self=group_root)
    nested, _ = branch(nested, equal(group_parent, linker_root))
    flow = join(direct, nested)
    starter, placed = branch(flow, rr_same_string(marker_class, "BP_GameSpawner_C"))
    matched, lever = rgl_secret_find_owned(starter, level, marker, lever_class, actors)
    placed = store(placed, "RglSecretMatchedActor", marker)
    matched = join(matched, placed)
    ability = value(_SECRET_GAS, "GetAbilitySystemComponent", Actor=lever)
    matched, _ = branch(matched, valid(ability))
    active = rgl_secret_has(ability, "State.Interactable.Activated")
    mode = rgl_secret_field(rule, 10)
    one_direction = value(_SECRET_STRING, "EndsWith", SourceString=mode, InSuffix="activate-only")
    idle = rr_math("BooleanOR",
        A=rgl_secret_has(ability, "State.Interactable.Deactivated"),
        B=rr_math("BooleanAND", A=one_direction, B=rr_math("Not_PreBool", A=active)))
    matched, _ = branch(matched, rr_math("BooleanXOR", A=active, B=idle))
    state = rr_math("SelectInt", A="2", B="1", bPickA=active)
    path = value(_SECRET_SYSTEM, "GetPathName", Object=lever)
    known, first = branch(matched, rr_same_string(rgl_secret_read("ActorPath"), path))
    first = rgl_secret_write(first, "ActorPath", path)
    first = rgl_secret_write(first, "Direction", "0")
    rgl_secret_write(first, "Seen", state)
    stable, changed = branch(known, rr_math("EqualEqual_IntInt", A=rgl_secret_read("Seen"), B=state))
    changed = rgl_secret_write(changed, "Seen", state)
    changed = rgl_secret_write(changed, "Direction", state)
    short_lived = value(_SECRET_STRING, "EndsWith", SourceString=lever_class, InSuffix=".BP_PressurePlate_C")
    delay = rr_math("SelectFloat", A="0.05", B="0.50", bPickA=short_lived)
    changed = rgl_secret_write(changed, "Due", rr_math("Add_DoubleDouble", A=now(), B=delay))
    rgl_secret_note(changed, level, marker_name, "lever-state-changed")
    stable, _ = branch(stable, rr_math("EqualEqual_IntInt", A=rgl_secret_read("Direction"), B=state))
    stable, _ = branch(stable, rr_math("GreaterEqual_DoubleDouble", A=now(), B=rgl_secret_read("Due")))
    stable = rgl_secret_write(stable, "Direction", "0")
    on, off = branch(stable, active)
    _, off = branch(off, one_direction)
    rgl_secret_receiver(on, level, True, linker_root, rule, actors)
    rgl_secret_receiver(off, level, False, linker_root, rule, actors)


g = rr_graph("RglPollNativeRoomLinks")
source, _ = branch(entry(), get("RglActive3745"))
source, _ = branch(source, rr_state(_RR_READY))
source, _ = branch(source, rr_field("StillLive"))
_, source = branch(source, rr_field("Closing"))
_, source = branch(source, rr_field("BossStage"))
_, source = branch(source, get("EndingRound3744"))
token = rr_field("Token")
_, source = branch(source, rr_same_string(token, ""))
source, _ = branch(source, rr_same_string(token, get("RglNonce3745")))
matching = []
for paths, rows in _RGL_SECRET_WATCH.items():
    picked, source = branch(source, rr_same_string(rr_field("PathD"), paths[1]))
    picked, _ = branch(picked, rr_same_string(rr_field("PathA"), paths[0]))
    picked, _ = branch(picked, rr_same_string(rr_field("PathS"), paths[2]))
    picked = store(picked, "MapSwitchTypes3745", switch_spawned_types(rows))
    matching.append(store(picked, "RglSecretWatchRows", ";".join(rows)))
same_room, new_room = branch(join(*matching), rr_same_string(token, get("RglSecretWatchToken")))
new_room = store(new_room, "RglSecretWatchToken", token)
new_room = store(new_room, "RglSecretNextPoll", "0")
new_room = after(new_room, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("RglSecretSpentTargets")))
rows = value(_SECRET_STRING, "ParseIntoArray", SourceString=get("RglSecretWatchRows"), Delimiter=";")
count = value("KismetArrayLibrary", "Array_Length", TargetArray=rows)
for _secret_suffix, _ in _RGL_SECRET_WATCH_FIELDS:
    new_room = after(new_room, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("RglSecret" + _secret_suffix)))
    new_room = after(new_room, call("KismetArrayLibrary", "Array_Resize",
                                    TargetArray=get("RglSecret" + _secret_suffix), Size=count))
source, _ = branch(join(same_room, new_room),
                   rr_math("GreaterEqual_DoubleDouble", A=now(), B=get("RglSecretNextPoll")))
source = store(source, "RglSecretNextPoll", rr_math("Add_DoubleDouble", A=now(), B="0.20"))
# The original senders share a scan but each retains its own state.
loop = foreach(switch_candidates(source), rows)
rule = value(_SECRET_STRING, "ParseIntoArray", SourceString=(loop, "Array Element"), Delimiter="|")
is_a, is_d = branch((loop, "LoopBody"), rr_same_string(rgl_secret_field(rule, 0), "A"))
for layer, flow in (("A", is_a), ("D", is_d)):
    flow, level = rr_live_stream(flow, rr_field(layer))
    flow, _ = branch(flow, equal(level, rr_field("ReadyLevel" + layer)))
    rr_run(flow, "RglPollSecretRule", Actors=get("MapSwitchActors3745"), RoomLevel=level, Rule=rule, Index=(loop, "Array Index"))
clear_switch_actors(reset_ref((loop, "Completed"), "RglSecretMatchedActor"))

g = rr_graph("RglPollSecretRule")
rgl_secret_observe(entry(), rr_arg("RoomLevel"), rr_arg("Rule"), rr_arg("Actors"))
