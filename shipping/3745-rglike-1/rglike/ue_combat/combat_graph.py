"""Blueprint author fragments for the isolated Roguelike room observer."""
from pathlib import Path

MODULE_ROOT = "/Game/DungeonCrawler/Maps/Dungeon/Modules/"
RGL_CRYPT_BOSS_PATH = MODULE_ROOT + "Crypt/Center/DarkRitualRoom_01/Crypt_DarkRitualRoom_01_HR_D"
RGL_FINAL_BOSS_PATH = (MODULE_ROOT + "Inferno/Center/Inferno_DemonOverseersDominion/"
                       "Inferno_DemonOverseersDominion_D")
BOSS_ROOMS = {
    MODULE_ROOT + "Ruins/Ruins_Barbican_01/Ruins_Barbican_01_D": ("SpectralKnight",),
    MODULE_ROOT + "Ruins/Ruins_GreatHall_01_Destroyed/Ruins_GreatHall_01_Destroyed_D": ("Banshee",),
    RGL_FINAL_BOSS_PATH: ("DemonOverseer",),
}
CRYPT_BOSSES = ("GhostKing", "SkeletonWarlord", "Lich")


def fields_source():
    return '''
    **{"RglCombat"+field:L.get_basic_type_by_name("bool") for field in (
        "Active","BossStage","Cleared","ReadySeen","BossBound","BossDead","BossAmbiguous",
        "CryptPrepared","CryptFailed","Sealed")},
    **{"RglCombat"+field:L.get_basic_type_by_name("int") for field in (
        "Observed","Dead","Pending","Required","Unresolved","Late","CryptChoice","BossSlot","Recovered")},
    **{"RglCombat"+field:L.get_basic_type_by_name("real") for field in (
        "ReadyAt","LastChange","FaultSince","CryptProbeAt")},
    **{"RglCombat"+field:L.get_basic_type_by_name("string") for field in (
        "Token","RoomPath","CryptBoss","CryptGround","FaultCandidate","Fault")},
    **{"RglCombat"+field:L.get_array_type(L.get_object_reference_type(u.Actor)) for field in (
        "Baseline","Owned","Persistent","Considered","Alive","Killed","LateActors","CryptTraceIgnore","SafeBases")},
    "RglCombatAliveASCs":L.get_array_type(L.get_object_reference_type(u.AbilitySystemComponent)),
    **{"RglCombat"+field:L.get_array_type(L.get_basic_type_by_name("int")) for field in (
        "KilledSlots","PendingSlots","OutsideSlots","SafeSlots","ReturnedSlots")},
    "RglCombatSafeLocations":L.get_array_type(L.get_struct_type(u.Vector.static_struct())),
    "RglCombatCheckAfter":L.get_array_type(L.get_basic_type_by_name("real")),
    "RglCombatOrigin":L.get_struct_type(u.Vector.static_struct()),
    "RglCombatStream":L.get_object_reference_type(u.LevelStreamingDynamic),
    # Level lacks BlueprintType in UE 5.8. Keep the object identity for
    # EqualEqual_ObjectObject without coercing the reference to an int.
    "RglCombatPersistentLevel":L.get_object_reference_type(u.Object),
    "RglCombatPawn":L.get_object_reference_type(u.Pawn),
    "RglCombatBoss":L.get_object_reference_type(u.Actor),
    "RglCombatBossASC":L.get_object_reference_type(u.AbilitySystemComponent),
'''


def declarations_source():
    return '''
rgl_combat_types = {
    "string":L.get_basic_type_by_name("string"),
    "int":L.get_basic_type_by_name("int"),
    "bool":L.get_basic_type_by_name("bool"),
    "real":L.get_basic_type_by_name("real"),
    "vector":L.get_struct_type(u.Vector.static_struct()),
    "stream":L.get_object_reference_type(u.LevelStreamingDynamic),
    "actor":L.get_object_reference_type(u.Actor),
}
for rgl_combat_fn,rgl_combat_inputs in (
    ("BeginRGLCombat", (("Token","string"),("Origin","vector"),("Stream","stream"),
                        ("RoomPath","string"),("BossStage","bool"))),
    ("EndRGLCombat", (("RemovePersistent","bool"),)),
    ("SealRGLCombat", (("Token","string"),)),
    ("PollRGLCombat", ()),
    ("RglCombatDiscover", ()),
    ("RglCombatCheckLife", (("Subject","actor"),)),
    ("RglCombatCheckBoss", (("Subject","actor"),)),
    ("RglCombatObserveCell", (("Subject","actor"),("Slot","int"))),
    ("RglCombatReturnNeeded", ()),
    ("RglCombatReturnTarget", (("Subject","actor"),("Slot","int"))),
    ("RglCombatCheckLate", (("Subject","actor"),)),
    ("RglCombatTrackFault", (("Reason","string"),("Grace","real"))),
    ("PrepareRglCryptBoss", ()),
):
    L.add_function_graph(bp,rgl_combat_fn)
    rgl_combat_editor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,rgl_combat_fn)
    for rgl_combat_name,rgl_combat_kind in rgl_combat_inputs:
        rgl_combat_editor.add_graph_input_parameter(rgl_combat_name,rgl_combat_types[rgl_combat_kind])
'''


def body_source():
    return (Path(__file__).with_name("combat_body.py").read_text(encoding="utf-8")
            .replace("__RGL_CRYPT_PATH__", repr(RGL_CRYPT_BOSS_PATH))
            .replace("__RGL_CRYPT_BOSSES__", repr(CRYPT_BOSSES))
            .replace("__RGL_BOSS_ROOMS__", repr(BOSS_ROOMS)))


def install(source):
    """Install at baseline author anchors after the room fields are available."""
    for anchor, addition in (
        ('    "IdentityPawnClass3744": L.get_class_reference_type(u.Actor),', fields_source()),
        ('L.add_function_graph(bp, "ObserveActorIdentity3744")', declarations_source()),
        ('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
         body_source()),
    ):
        if source.count(anchor) != 1:
            raise ValueError(f"Expected one combat graph boundary: {anchor}")
        source = source.replace(anchor, addition + "\n" + anchor)
    compile(source, "rgl_combat_manager.py", "exec")
    return source
