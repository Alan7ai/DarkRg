"""Install the native boss-vault handoffs on RGL only."""
from pathlib import Path

from .combat_graph import BOSS_ROOMS, RGL_CRYPT_BOSS_PATH, RGL_FINAL_BOSS_PATH
from ue_treasure.final_scene_body import BODY as FINAL_SCENE_BODY
from ue_boundary.rgl_ruins_gate import MATCH_RADIUS, RUINS_GATES

RUINS_ROOMS = tuple(path for path in BOSS_ROOMS if "/Ruins/" in path)
DOOR_BASE = ("/Game/DungeonCrawler/Props/Common/Door/BossReward/"
             "BP_BossRewardDoorBase.BP_BossRewardDoorBase_C")
HOARD_CLASS = "/Game/DungeonCrawler/Props/Common/Hoard/BP_Hoard01_N.BP_Hoard01_N_C"
FINAL_SCENE_CLASS = "/Game/DungeonCrawler/Core/Sequencer/BP_LevelSequenceActor.BP_LevelSequenceActor_C"
FINAL_SEQUENCE = RGL_FINAL_BOSS_PATH.removesuffix("_D") + "_Door.Inferno_DemonOverseersDominion_Door"


FIELDS = '''
    "RglLootToken":L.get_basic_type_by_name("string"),
    **{"RglLoot"+key:L.get_basic_type_by_name("real") for key in ("Next","NativeUntil","DoorGrace")},
    **{"RglLoot"+key:L.get_basic_type_by_name("int") for key in ("HoardScans","HoardCount")},
    **{"RglLoot"+key:L.get_basic_type_by_name("bool") for key in (
        "Crypt","Final","DoorBaselineReady","HoardBaselineReady","HoardBound","HoardConsumed","HoardOff","DoorBusy",
        "SceneDone")},
    **{"RglLoot"+key:L.get_basic_type_by_name("int") for key in ("SceneAttempts","SceneCount")},
    "RglLootSceneActor":L.get_object_reference_type(u.LevelSequenceActor),
    **{"RglLoot"+key:L.get_class_reference_type(u.Actor) for key in ("DoorClass","HoardClass")},
    **{"RglLoot"+key:L.get_array_type(L.get_object_reference_type(u.Actor)) for key in (
        "DoorBaseline","HoardBaseline","DoorReported")},
    **{"RglLoot"+key:L.get_object_reference_type(u.Actor) for key in ("Hoard","HoardCandidate","OpenedDoor")},
    "RglLootHoardASC":L.get_object_reference_type(u.AbilitySystemComponent),
'''

DECLARATIONS = '''
for loot_proc in ("RglArmBossLoot", "RglPollBossLoot", "RglResetBossLoot", "RglFindBossHoard", "RglStartFinalVaultScene",
                  "RglWatchBossHoard", "RglCheckBossRewardDoor", "RglTryBossHoard"):
    L.add_function_graph(bp, loot_proc)
for loot_proc in ("RglCheckBossRewardDoor", "RglTryBossHoard"):
    loot_editor=u.BlueprintGraphEditor.get_graph_editor_by_name(bp, loot_proc)
    loot_editor.add_graph_input_parameter("Door", L.get_object_reference_type(u.Actor))
'''


def body_source():
    source = Path(__file__).with_name("boss_loot_body.py").read_text(encoding="utf-8")
    source = source.replace("\n\nbuild_rgl_boss_loot()", FINAL_SCENE_BODY + "\n\nbuild_rgl_boss_loot()")
    for marker, data in {
        "__RGL_LOOT_RUINS__": RUINS_ROOMS,
        "__RGL_LOOT_CRYPT__": RGL_CRYPT_BOSS_PATH,
        "__RGL_LOOT_FINAL__": RGL_FINAL_BOSS_PATH,
        "__RGL_LOOT_DOOR__": DOOR_BASE,
        "__RGL_LOOT_HOARD__": HOARD_CLASS,
        "__RGL_LOOT_CLOSED_VAULTS__": RUINS_GATES,
        "__RGL_LOOT_VAULT_RADIUS__": MATCH_RADIUS,
        "__RGL_FINAL_SCENE_CLASS__": FINAL_SCENE_CLASS,
        "__RGL_FINAL_SEQUENCE__": FINAL_SEQUENCE,
    }.items():
        source = source.replace(marker, repr(data))
    return source


def install(source):
    """Apply after combat.install() to the alternate manager author source."""
    if "\nbuild_rgl_boss_loot()\n" in source:
        raise ValueError("RGL boss loot is already installed")
    for anchor, replacement in (
        ('    "RglCombatOrigin":', FIELDS + '    "RglCombatOrigin":'),
        ('L.add_function_graph(bp, "ObserveActorIdentity3744")', DECLARATIONS +
         'L.add_function_graph(bp, "ObserveActorIdentity3744")'),
        ('    armed = set_field((baseline, "Completed"), "Active", "true")',
         '    armed = set_field((baseline, "Completed"), "Active", "true")\n'
         '    armed = invoke(armed, "RglArmBossLoot")'),
        ('    sealed, poll = branch(poll, combat("Sealed"))',
         '    poll = invoke(poll, "RglPollBossLoot")\n'
         '    sealed, poll = branch(poll, combat("Sealed"))'),
        ('    remove, forget = branch(end, arg("RemovePersistent"))',
         '    end = invoke(end, "RglResetBossLoot")\n'
         '    remove, forget = branch(end, arg("RemovePersistent"))'),
        ('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]',
         body_source() + '\nassert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]'),
    ):
        if source.count(anchor) != 1:
            raise ValueError(f"Expected one RGL boss loot anchor: {anchor}")
        source = source.replace(anchor, replacement)
    compile(source, "rgl_boss_loot.py", "exec")
    return source
