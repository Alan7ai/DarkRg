"""Check the real legacy actor's class filters in the isolated editor world."""

import unreal as u
from range_check import set_field


def verify_crypt_stairs(probe, actors, read, literals):
    handoff = "RetireRuinsDownScan3745"
    assert sorted(literals(read(handoff), "PropertyName")) == ["DownClass", "RuinsDownManagerClass3745"]
    assert literals(read("UpdateCryptDownStairs"), "FunctionName") == ["OpenExit"]
    contact = read("CheckCryptDownStairContact")
    assert len([n for n in contact if "InSphereCentre" in n and "InSphereRadius" in n]) == 3
    assert "DCCharacterOverlap" in literals(contact, "B")
    path = "/Game/DNDLocal/LowerFloor/BP_DNDStairs3723"
    cls = u.EditorAssetLibrary.load_blueprint_class(path)
    assert cls
    legacy = actors.spawn_actor_from_class(cls, u.Vector(0, 0, 0), transient=True)
    assert legacy
    original = probe.get_editor_property("Floor1State")
    try:
        system = u.get_default_object(u.load_class(None, "/Script/Engine.KismetSystemLibrary"))
        for key, test in (("DownClass", u.StaticMeshActor), ("EscapeClass", u.CameraActor)):
            system.call_method("SetClassPropertyByName", (legacy, key, test.static_class()))
            assert legacy.get_editor_property(key) == test.static_class(), key
        for state in (0, 1, 2, 3, 4, 4):
            set_field(probe, "Floor1State", state)
            probe.call_method(handoff, ())
            expected = None if state == 4 else u.StaticMeshActor.static_class()
            assert legacy.get_editor_property("DownClass") == expected, state
            assert legacy.get_editor_property("EscapeClass") == u.CameraActor.static_class(), state
    finally:
        set_field(probe, "Floor1State", original)
        actors.destroy_actor(legacy)
    u.log("3745 verified downward scan retirement only after Ruins unload, retaining escape class")
