"""Author the same per-guard startup check for both 3745 managers."""
from pathlib import Path


def insert_before(source, anchor, addition):
    if source.count(anchor) != 1:
        raise ValueError(f"Expected one shield adapter anchor for {anchor!r}")
    return source.replace(anchor, addition + anchor)


def install_spawn_check(source):
    # Only the per-pawn registration can authorize an idle attachment. Calls
    # from the ordinary periodic audit keep their old shield-attack gate.
    source = insert_before(source, 'for proc in ("InspectEquippedGear3744", "RevealEquippedGear3744"):', '''
for spawn_gate in (gear_check, gear_restore):
    spawn_gate.add_graph_input_parameter("SpawnWindow", L.get_basic_type_by_name("bool"))
''')
    original = 'call(manager_class,"TryRestoreOwnedGear3744",Subject=subject,Item=item)'
    if source.count(original) != 1:
        raise ValueError("Shield reattachment call changed")
    source = source.replace(original, original[:-1] + ',SpawnWindow=(entry()[0],"SpawnWindow"))')
    attack_only = '''repair,_ = branch(repair,valid(montage))
repair,_ = branch(repair,value("KismetStringLibrary","StartsWith",
    SourceString=value("KismetSystemLibrary","GetPathName",Object=montage),
    InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Animations/AM_Shield_Attack"))'''
    if source.count(attack_only) != 1:
        raise ValueError("Shield montage conditions changed")
    source = source.replace(attack_only, '''in_animation, idle = branch(repair,valid(montage))
in_animation,_ = branch(in_animation,value("KismetStringLibrary","StartsWith",
    SourceString=value("KismetSystemLibrary","GetPathName",Object=montage),
    InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Animations/AM_Shield_Attack"))
idle,_ = branch(idle,(entry()[0],"SpawnWindow"))
loose_mesh = value("Actor","GetComponentByClass",self=item,ComponentClass="/Script/Engine.SkeletalMeshComponent")
idle,_ = branch(idle,valid(loose_mesh))
idle,_ = branch(idle,valid(value("SkeletalMeshComponent","GetSkeletalMeshAsset",self=loose_mesh)))
_,idle = branch(idle,value("SceneComponent","IsSimulatingPhysics",self=loose_mesh))
repair = join(in_animation,idle)''')
    source = insert_before(source, '\nassert L.compile_blueprint(bp)\n', '''
assert L.add_member_variable(bp, "SpawnGuardShieldReady3745", L.get_basic_type_by_name("bool"))
assert L.add_member_variable(bp, "SpawnGuardShieldCount3745", L.get_basic_type_by_name("int"))
assert L.add_member_variable(bp, "SpawnGuardShieldItem3745", L.get_object_reference_type(u.Actor))
L.add_function_graph(bp, "CheckSpawnGuardShield3745")
spawn_guard_shield = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckSpawnGuardShield3745")
spawn_guard_shield.add_graph_input_parameter("Subject", L.get_object_reference_type(u.Pawn))
''')
    body = Path(__file__).with_name("spawn_check.py.inc").read_text(encoding="utf-8")
    return insert_before(source, 'def build_ruins_contact_probe():\n', body + "\n\n")
