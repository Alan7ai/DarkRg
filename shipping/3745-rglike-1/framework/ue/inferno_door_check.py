"""Exercise both floor selections in the shipped connector scan graph."""

import unreal as u

from range_check import set_field


def verify_floor_connectors(probe, actors, read, literals):
    # Only the editor stand-ins are available here. Overlap both classes at
    # the same point to detect a wrong class or a retained previous snapshot.
    assert read("ScanFloorConnectors3745")
    assert not list(probe.get_editor_property("CryptConnectors"))
    original = probe.get_editor_property("InfernoActive3745")
    samples = []
    try:
        for floor in ("Crypt", "Inferno"):
            path = "/Game/DungeonCrawler/Props/Common/Door/ModuleConnection/BP_" + floor + "ModuleConnector"
            cls = u.EditorAssetLibrary.load_blueprint_class(path)
            assert cls, path
            actor = actors.spawn_actor_from_class(cls, u.Vector(0, 0, 0), transient=True)
            assert actor, path
            samples.append(actor)
        for active in (False, True, False):
            set_field(probe, "InfernoActive3745", active)
            probe.call_method("ScanFloorConnectors3745", ())
            seen = list(probe.get_editor_property("CryptConnectors"))
            assert samples[int(active)] in seen and samples[int(not active)] not in seen, (active, seen)
    finally:
        probe.get_editor_property("CryptConnectors").clear()
        set_field(probe, "InfernoActive3745", original)
        for actor in samples:
            actors.destroy_actor(actor)

    # The real SpawnProps and OnUpdate bodies are supplied by the client.
    # Inspect the fallback references and both initial/repair update paths.
    spawn = read("SpawnCryptConnector")
    choices = [node for node in spawn if "bPickA" in node and "A" in node and "B" in node]
    assert len(choices) == 1 and choices[0]["bPickA"].list_connected_pins()
    for pin, floor in (("A", "Inferno"), ("B", "Crypt")):
        name = "Id_Props_" + floor + "ModuleConnector"
        assert literals(choices, pin) == ["/Game/DungeonCrawler/Data/Generated/V2/Props/Props/" + name + "." + name]
    fields = literals(read("OpenCryptDoorway"), "PropertyName")
    for field in ("bWallHidden", "bDoorHidden"):
        assert fields.count(field) == 4, fields
    u.log("3745 UE verified Crypt/Inferno/Crypt connector snapshots and separate fallback props")
