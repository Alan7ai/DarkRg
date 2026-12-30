"""Native Dominion sequence handoff within the boss-loot Blueprint builder."""

BODY = '''

    # The Dominion's linked sequence owns the moving walls, lights and S-layer sound.
    g = graph("StartFinalVaultScene")
    flow, _ = branch(confirmed_death(checked_room(entry())), field("Final"))
    _, flow = branch(flow, field("SceneDone"))
    flow, _ = branch(flow, deadline("NativeUntil"))
    flow, _ = branch(flow, quantity("Less_IntInt", A=field("SceneAttempts"), B="6"))
    flow = put(flow, "SceneAttempts", quantity("Add_IntInt", A=field("SceneAttempts"), B="1"))
    flow = put(reset_ref(flow, key("SceneActor")), "SceneCount", "0")
    sound_stream = get("RglRoomS")
    flow, no_sound = branch(flow, valid(sound_stream))
    flow, hidden = branch(flow, value("LevelStreaming", "IsLevelVisible", self=sound_stream))
    removing, flow = branch(flow, value("LevelStreaming", "GetIsRequestingUnloadAndRemoval", self=sound_stream))
    flow, unloaded = branch(flow, valid(value("LevelStreaming", "GetLoadedLevel", self=sound_stream)))

    sequence_actor = "/Script/LevelSequence.LevelSequenceActor"
    sequence_player = "/Script/MovieScene.MovieSceneSequencePlayer"
    scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=sequence_actor)
    scenes = foreach(after(flow, scan), (scan, "OutActors"))
    scene = scenes, "Array Element"
    match, _ = branch((scenes, "LoopBody"), valid(scene))
    match, _ = branch(match, equal(value("Actor", "GetLevel", self=scene), loaded()))
    match, _ = branch(match, value("Actor", "HasAuthority", self=scene))
    match, _ = branch(match, same(class_path(scene), __RGL_FINAL_SCENE_CLASS__))
    asset = value(sequence_actor, "GetSequence", self=scene)
    match, _ = branch(match, valid(asset))
    match, _ = branch(match, same(value(system, "GetPathName", Object=asset), __RGL_FINAL_SEQUENCE__))
    match = put(match, "SceneCount", quantity("Add_IntInt", A=field("SceneCount"), B="1"))
    put(match, "SceneActor", scene)

    flow, nonunique = branch((scenes, "Completed"), is_int(field("SceneCount"), "1"))
    chosen = field("SceneActor")
    flow, stale = branch(flow, valid(chosen))
    player = value(sequence_actor, "GetSequencePlayer", self=chosen)
    flow, unready = branch(flow, valid(player))
    flow, mismatched = branch(flow, equal(value(sequence_actor, "GetSequence", self=chosen),
                                          value(sequence_player, "GetSequence", self=player)))
    flow, empty = branch(flow, quantity("Greater_IntInt", A=value(sequence_player, "GetFrameDuration", self=player), B="0"))
    waiting = reset_ref(join(no_sound, hidden, removing, unloaded, nonunique, stale, unready, mismatched, empty),
                        key("SceneActor"))
    exhausted, _ = branch(waiting, is_int(field("SceneAttempts"), "6"))
    note(exhausted, "final-scene-unavailable")

    # Keep the actor's bindings and native playback settings. Replay only the
    # missing authority-side start, once, while the original player is untouched.
    flow = put(flow, "SceneDone", "true")
    native_playback = []
    for state in ("IsPlaying", "IsPaused", "IsReversed"):
        keep, flow = branch(flow, value(sequence_player, state, self=player))
        native_playback.append(keep)

    def scene_time(method):
        return value("/Script/TimeManagement.TimeManagementBlueprintLibrary", "Conv_QualifiedFrameTimeToSeconds",
                     InFrameTime=value(sequence_player, method, self=player))

    flow, progressed = branch(flow, quantity("EqualEqual_DoubleDouble", A=scene_time("GetCurrentTime"),
                                              B=scene_time("GetStartTime")))
    flow, disabled = branch(flow, quantity("Greater_DoubleDouble",
                                           A=value(sequence_player, "GetPlayRate", self=player), B="0"))
    preserved = note(join(*native_playback, progressed, disabled), "final-scene-preserved")
    started = after(flow, call(sequence_player, "Play", self=player))
    started = after(started, call("Actor", "FlushNetDormancy", self=chosen))
    playing, pending = branch(started, value(sequence_player, "IsPlaying", self=player))
    reset_ref(join(preserved, note(playing, "final-scene-playing"), note(pending, "final-scene-requested")),
              key("SceneActor"))
'''
