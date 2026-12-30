"""Use only the player already owned by the Dominion D level's #66 actor."""

ROOM = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Center/Inferno_DemonOverseersDominion/Inferno_DemonOverseersDominion_D"
ACTOR = "/Game/DungeonCrawler/Core/Sequencer/BP_LevelSequenceActor.BP_LevelSequenceActor_C"
SEQUENCE = ROOM.removesuffix("_D") + "_Door.Inferno_DemonOverseersDominion_Door"
ATTEMPTS = 6


def install(source):
    def before(anchor, block):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, block + "\n" + anchor)

    before('    "IdentityPawnClass3744": L.get_class_reference_type(u.Actor),', '''
    "BossSceneTries3745": L.get_basic_type_by_name("int"),
    "BossSceneDone3745": L.get_basic_type_by_name("bool"),
    "BossSceneCount3745": L.get_basic_type_by_name("int"),
    "BossSceneActor3745": L.get_object_reference_type(u.LevelSequenceActor),''')
    before('L.add_function_graph(bp, "ObserveActorIdentity3744")',
           'L.add_function_graph(bp, "TriggerBossScene3745")')
    before('boss_reset=store(boss_reset,"BossDefeated3745","false")', '''
boss_reset=store(boss_reset,"BossSceneTries3745","0")
boss_reset=store(boss_reset,"BossSceneDone3745","false")
boss_reset=reset_ref(boss_reset,"BossSceneActor3745")''')
    before('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
           f'scene_room,scene_actor,scene_asset,scene_limit={ROOM!r},{ACTOR!r},{SEQUENCE!r},"{ATTEMPTS}"\n' + _BODY)
    return source


_BODY = '''
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"TriggerBossScene3745")
scene_type="/Script/LevelSequence.LevelSequenceActor"
player_type="/Script/MovieScene.MovieSceneSequencePlayer"
# The caller confirms the same live Boss pawn and ASC entering Mode.Death.
# ScanBossDoors also supplies bounded retries, with no independent timer.
scene,_=branch(entry(),get("BossDefeated3745"))
_,scene=branch(scene,get("BossSceneDone3745"))
_,scene=branch(scene,get("EndingRound3744"))
scene,_=branch(scene,phase(6))
for flag in ("InfernoActive3745","PlanReady","PlanStreaming"):
    scene,_=branch(scene,get(flag))
scene,_=branch(scene,value("Actor","HasAuthority"))
scene,_=branch(scene,plan_eq("ActivePlanDigest",get("PlanDigest")))
scene,_=branch(scene,plan_eq("BossRoom3745",scene_room))
scene,_=branch(scene,plan_eq("BossLowerD3745",scene_room))
_,scene=branch(scene,plan_eq("PlanMatch",""))
scene,_=branch(scene,plan_eq("BossKey3745",value("KismetStringLibrary","Concat_StrStr",
    A=get("PlanMatch"),B=get("BossRoom3745"))))
scene,_=branch(scene,crypt_bool("Less_IntInt",A=get("BossSceneTries3745"),B=scene_limit))
scene=store(scene,"BossSceneTries3745",crypt_bool("Add_IntInt",A=get("BossSceneTries3745"),B="1"))
scene=store(reset_ref(scene,"BossSceneActor3745"),"BossSceneCount3745","0")

# Match the exact stream slots selected by StreamPlanCell3744 (A,D,S,nav).
# Both D and S must be present because the level sequence also binds sound
# actors in S. Never identify an instance by a substring of its runtime path.
scene,missing=branch(scene,size_is(get("CryptLayerHandles"),100))
scene,bad_index=branch(scene,plan_between(get("BossLowerIndex3745"),"0","24"))
scene_wait=[missing,bad_index]
scene_handles=[]
for layer in ("1","2"):
    slot=crypt_bool("Add_IntInt",A=crypt_bool("Multiply_IntInt",A=get("BossLowerIndex3745"),B="4"),B=layer)
    stream=read_item("CryptLayerHandles",slot)
    scene_handles.append(stream)
    scene,absent=branch(scene,valid(stream))
    scene,hidden=branch(scene,value("LevelStreaming","IsLevelVisible",self=stream))
    retiring,scene=branch(scene,value("LevelStreaming","GetIsRequestingUnloadAndRemoval",self=stream))
    scene_wait.extend((absent,hidden,retiring))
scene_level=value("LevelStreaming","GetLoadedLevel",self=scene_handles[0])
scene,unloaded=branch(scene,valid(scene_level))
scene_wait.append(unloaded)
scene_scan=call("GameplayStatics","GetAllActorsOfClass",ActorClass=scene_type)
scene_loop=foreach(after(scene,scene_scan),(scene_scan,"OutActors"))
candidate=scene_loop,"Array Element"
inspect_scene,_=branch((scene_loop,"LoopBody"),valid(candidate))
inspect_scene,_=branch(inspect_scene,equal(value("Actor","GetLevel",self=candidate),scene_level))
inspect_scene,_=branch(inspect_scene,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(candidate)),B=scene_actor))
inspect_scene=boss_in_cell(inspect_scene,candidate)
inspect_scene,_=branch(inspect_scene,value("Actor","HasAuthority",self=candidate))
sequence_asset=value(scene_type,"GetSequence",self=candidate)
inspect_scene,_=branch(inspect_scene,valid(sequence_asset))
inspect_scene,_=branch(inspect_scene,value("KismetStringLibrary","EqualEqual_StrStr",
    A=hallway_text("object",sequence_asset),B=scene_asset))
inspect_scene=store(inspect_scene,"BossSceneCount3745",
    crypt_bool("Add_IntInt",A=get("BossSceneCount3745"),B="1"))
store(inspect_scene,"BossSceneActor3745",candidate)

scene,not_unique=branch((scene_loop,"Completed"),crypt_bool("EqualEqual_IntInt",
    A=get("BossSceneCount3745"),B="1"))
chosen=get("BossSceneActor3745")
scene,stale=branch(scene,valid(chosen))
scene_player=value(scene_type,"GetSequencePlayer",self=chosen)
scene,not_ready=branch(scene,valid(scene_player))
scene,unbound=branch(scene,equal(value(scene_type,"GetSequence",self=chosen),
    value(player_type,"GetSequence",self=scene_player)))
scene,empty=branch(scene,crypt_bool("Greater_IntInt",A=value(player_type,"GetFrameDuration",self=scene_player),B="0"))
scene_wait.extend((not_unique,stale,not_ready,unbound,empty))
waiting=reset_ref(join(*scene_wait),"BossSceneActor3745")
expired,_=branch(waiting,crypt_bool("EqualEqual_IntInt",A=get("BossSceneTries3745"),B=scene_limit))
ambiguous,unavailable=branch(expired,crypt_bool("Greater_IntInt",A=get("BossSceneCount3745"),B="1"))
boss_note(ambiguous,"scene-ambiguous",get("RoundPawn3744"))
boss_note(unavailable,"scene-unavailable",get("RoundPawn3744"))

# BP_LevelSequenceActor #7 receives the game-specific ObjectLink struct and
# calls DCLevelSequenceActor.ProcessSequence(Tag). The standalone editor
# lacks those types. Keep the placed player's existing bindings and settings.
# Consume before Play, including playback already handled by the original BP.
scene=store(scene,"BossSceneDone3745","true")
handled=[]
for state in ("IsPlaying","IsPaused","IsReversed"):
    other,scene=branch(scene,value(player_type,state,self=scene_player))
    handled.append(other)
def scene_seconds(method):
    return value("/Script/TimeManagement.TimeManagementBlueprintLibrary","Conv_QualifiedFrameTimeToSeconds",
        InFrameTime=value(player_type,method,self=scene_player))
scene,advanced=branch(scene,crypt_bool("EqualEqual_DoubleDouble",
    A=scene_seconds("GetCurrentTime"),B=scene_seconds("GetStartTime")))
scene,disabled=branch(scene,crypt_bool("Greater_DoubleDouble",A=value(player_type,"GetPlayRate",self=scene_player),B="0"))
kept=boss_note(join(*handled,advanced,disabled),"scene-preserved",chosen)
scene=after(scene,call(player_type,"Play",self=scene_player))
scene=after(scene,call("Actor","FlushNetDormancy",self=chosen))
playing,pending=branch(scene,value(player_type,"IsPlaying",self=scene_player))
reset_ref(join(kept,boss_note(playing,"scene-playing",chosen),boss_note(pending,"scene-requested",chosen)),
          "BossSceneActor3745")
'''


def verify_inferno_scene(probe, actors, read, literals):
    """Run the shipping gate on a transient manager without touching the plan fixture."""
    import unreal as u
    from range_check import set_field

    nodes = read("TriggerBossScene3745")
    assert {ROOM, ACTOR, SEQUENCE} <= set(literals(nodes, "B"))
    assert {"scene-preserved", "scene-ambiguous", "scene-unavailable", "scene-playing",
            "scene-requested"} <= set(literals(nodes, "Stage"))
    temp = actors.spawn_actor_from_class(probe.get_class(), u.Vector(0, 0, 0), transient=True)
    assert temp
    system = u.get_default_object(u.load_class(None, "/Script/Engine.KismetSystemLibrary"))

    def assign(key, data):
        if isinstance(data, str):
            system.call_method("SetStringPropertyByName", (temp, key, data))
            assert temp.get_editor_property(key) == data
        else:
            set_field(temp, key, data)

    def trigger(expected):
        temp.call_method("TriggerBossScene3745", ())
        assert temp.get_editor_property("BossSceneTries3745") == expected
        assert temp.get_editor_property("BossSceneActor3745") is None

    try:
        state = dict(PlanMatch="isolated", BossKey3745="isolated" + ROOM, BossRoom3745=ROOM,
                     BossLowerD3745=ROOM, Phase=6, BossDefeated3745=True, InfernoActive3745=True,
                     PlanReady=True, PlanStreaming=True, BossSceneDone3745=False, EndingRound3744=False,
                     ActivePlanDigest="fixture", PlanDigest="fixture")
        for key, data in state.items():
            assign(key, data)
        for key, data in state.items():
            assign(key, not data if isinstance(data, bool) else (0 if isinstance(data, int) else "wrong"))
            trigger(0)
            assign(key, data)
        for attempt in range(1, ATTEMPTS + 3):
            trigger(min(attempt, ATTEMPTS))
            assert not temp.get_editor_property("BossSceneDone3745")
        u.log("3745 verified Inferno scene scope, consumed gate and capped missing-level retries")
    finally:
        actors.destroy_actor(temp)
