"""Use the original cooked mechanism attachments in independently streamed rooms."""

import json
import math
from pathlib import Path
import re


DIRECTORY = Path(__file__).resolve().parent
_IDENTITY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
REFECTORY = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Refectory/Ruins_Refectory"
STABLES = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Stables_02/"


def binding_rows(catalog=None, evidence=None):
    if catalog is None:
        catalog = json.loads((DIRECTORY / "modules.json").read_text(encoding="utf8"))
    if evidence is None:
        evidence = json.loads((DIRECTORY / "native-links.json").read_text(encoding="utf-8-sig"))
    normal = {room["id"]: room for floor in catalog["floors"].values() for room in floor["normal"]}
    seen = set()
    rows = {}
    for record in evidence:
        room = normal[record["roomId"]]
        layer = record["layer"]
        path = record["sourcePackage"]
        child = record["childName"]
        parent = record["linkerName"]
        names = (child, record["childClass"], record["childRoot"], parent, record["linkerRoot"])
        position = record["relativeTransform"]["location"]
        angles = record["relativeTransform"]["rotation"]
        scale = record["relativeTransform"]["scale"]
        indices = [record[key] for key in ("childExport", "childRootExport", "linkComponentExport",
                                           "linkerExport", "linkerRootExport")]
        identity = (room["id"], layer, child)
        if (layer not in ("A", "D") or path != room["layers"][layer]
                or record["sourceSha256"] != room["layerSha256"][layer]
                or record["roomD"] != room["layers"]["D"]
                or identity in seen or child == parent or record["linkerClass"] != "BP_GameObjectLinker_C"
                or not all(_IDENTITY.fullmatch(name) for name in names)
                or any(type(index) is not int or index < 0 for index in indices)
                or len(set(indices)) != len(indices) or len(position) != 3 or len(angles) != 3 or len(scale) != 3
                or not all(math.isfinite(value) and abs(value) <= 6400 for value in position)
                or not all(math.isfinite(value) and abs(value) <= 360 for value in angles)
                or not all(math.isfinite(value) and 0 < abs(value) <= 64 for value in scale)):
            raise ValueError(f"Unverified native mechanism attachment {identity}")
        seen.add(identity)
        key = (room["layers"]["D"], layer, path)
        pose = ("X=%.9f Y=%.9f Z=%.9f" % tuple(position),
                "P=%.9f Y=%.9f R=%.9f" % tuple(angles),
                "X=%.9f Y=%.9f Z=%.9f" % tuple(scale))
        rows.setdefault(key, []).append("|".join((*names, *pose)))
    return rows


def original_intermediate(record, origin):
    via = record.get("sourceParent")
    if via is None:
        return "-", "-", "-"
    names = (via["name"], via["cls"], via["root"])
    slots = [via[key] for key in ("sourceParentIndex", "parentRootIndex", "parentParentIndex", "linkerRootIndex")]
    if (record["roomId"] not in ("Id_DungeonModule_Bloodyfalls", "Id_DungeonModule_Ruins_Stables_02",
                                "Id_DungeonModule_Ruins_Chapel")
            or via["cls"] != "BP_GameSpawnerGroup_C"
            or not all(_IDENTITY.fullmatch(name) for name in names + origin)
            or not all(type(index) is int and index >= 0 for index in slots)
            or slots[0] != slots[1] or slots[2] != slots[3] or slots[1] == slots[3]):
        raise ValueError(f"Unverified nested native mechanism {record['roomId']} {origin}")
    return names


def watcher_rules():
    """Bind each fallback to the original sender, receiver and exact module."""
    catalog = json.loads((DIRECTORY / "modules.json").read_text(encoding="utf8"))
    rooms = {room["id"]: room for floor in catalog["floors"].values() for room in floor["normal"]}
    enclosure = binding_rows()
    evidence = json.loads((DIRECTORY / "sequence-rules.json").read_text(encoding="utf-8-sig"))
    rules = {}
    for record in evidence:
        room = rooms[record["roomId"]]
        layer = record["layer"]
        path = room["layers"][layer]
        key = (room["layers"]["D"], layer, path)
        mode = record["mode"]
        sequence = record["sequenceAsset"]
        origin = (record["sourceActor"], record["sourceActorClass"], record["sourceRoot"])
        target = (record["targetActor"], record["targetActorClass"], record["targetRoot"])
        link = record["linkerName"]
        props = record["propsClass"]
        upstream = original_intermediate(record, origin)
        expected = ([{"name": "Event.ObjectLink.Activate", "direction": "forward"}] +
                    ([{"name": "Event.ObjectLink.Deactivate", "direction": "reverse"}] if mode == "reversible" else []))
        bound = {tuple(line.split("|")[:5]) for line in enclosure[key]}
        if (record["roomD"] != key[0] or record["sourcePackage"] != path
                or record["sourceSha256"] != room["layerSha256"][layer]
                or (*target, link, "DefaultSceneRoot") not in bound
                or upstream[0] == "-" and (*origin, link, "DefaultSceneRoot") not in bound
                or mode not in ("once", "reversible") or record["events"] != expected
                or record["activateState"] != "State.Interactable.Activated"
                or record["deactivateState"] not in ("State.Interactable.Deactivated", None)
                or props not in ("BP_FloorLever_C", "BP_WallLever_C", "BP_StatueLever_C",
                                 "BP_CupLever_01_C", "BP_PressurePlate_C")
                or (sequence != "-" and
                    (not re.fullmatch(r"/Game/[A-Za-z0-9_/]+\.[A-Za-z0-9_]+", sequence)
                     or sequence.rsplit("/", 1)[-1].split(".")[0] != sequence.rsplit(".", 1)[-1]
                     or record["sequencePackage"] != sequence.rsplit(".", 1)[0]
                     or target[1] != "BP_LevelSequenceActor_C"))
                or (sequence == "-" and target[1] != "BP_Portcullis_C")):
            raise ValueError(f"Unverified hidden mechanism notification {record['roomId']} {origin}")
        class_path = trigger_class_path(props)
        layers = tuple(room["layers"][slot] for slot in ("A", "D", "S"))
        rows = rules.setdefault(layers, [])
        runtime_mode = mode + "-activate-only" if record["deactivateState"] is None else mode
        resume_at_end = (path == STABLES + "Ruins_Stables_02_A" and target[0] == "BP_LevelSequenceActor_C_1"
                         and sequence == STABLES + "LevelSequence_Stables_02.LevelSequence_Stables_02"
                         and runtime_mode == "reversible")
        receiver_query = "resume-at-opposite-end" if resume_at_end else "none"
        row = "|".join((layer, *origin, class_path, link, *target, sequence, runtime_mode, "-", receiver_query,
                        *upstream))
        if row in rows:
            raise ValueError(f"Ambiguous notification rules {layers[1]}")
        rows.append(row)

    direct = json.loads((DIRECTORY / "door-rules.json").read_text(encoding="utf-8-sig"))
    gate_asset_root = {
        "BP_Portcullis_C": "Door/Portcullis",
        "BP_CryptSecretWallDoor_C": "SecretWallDoor",
        "BP_CryptSecretWallDoor02_C": "SecretWallDoor",
        "BP_InfernoSecretWallDoor_C": "SecretWallDoor",
        "BP_Bookshelf_A_A01_C": "Bookshelf",
        "BP_Bookshelf_B_A01_C": "Bookshelf",
    }
    for record in direct:
        room = rooms[record["roomId"]]
        layer = record["layer"]
        path = room["layers"][layer]
        key = (room["layers"]["D"], layer, path)
        origin = (record["sourceActor"], record["sourceActorClass"], record["sourceRoot"])
        target = (record["targetActor"], record["targetActorClass"], record["targetRoot"])
        link = record["linkerName"]
        props = record["propsClass"]
        upstream = original_intermediate(record, origin)
        door = record["receiverClass"]
        mode = record["mode"]
        source_spawner = record["sourceSpawner"]
        target_spawner = record["targetSpawner"]
        expected_source = "Id_Spawner_New_Props_" + props.removeprefix("BP_").removesuffix("_C")
        expected_target = "Id_Spawner_New_Props_" + door.removeprefix("BP_").removesuffix("_C")
        common = "/Game/DungeonCrawler/Props/Common/"
        receiver_asset = common + gate_asset_root[door] + "/" + door[:-2]
        bound = {tuple(line.split("|")[:5]) for line in enclosure[key]}
        if (record["roomD"] != key[0] or record["sourcePackage"] != path
                or record["sourceSha256"] != room["layerSha256"][layer]
                or (*target, link, "DefaultSceneRoot") not in bound
                or upstream[0] == "-" and (*origin, link, "DefaultSceneRoot") not in bound
                or props not in ("BP_FloorLever_C", "BP_WallLever_C", "BP_StatueLever_C", "BP_PressurePlate_C")
                or mode not in ("activate-only", "reversible") or receiver_asset != record["receiverAsset"]
                or record["receiverQuery"] != ("closed-open" if door.startswith("BP_Bookshelf_") else "none")
                or not (source_spawner is None and origin[1] == props and mode == "reversible"
                    or origin[1] == "BP_GameSpawner_C"
                    and source_spawner == expected_source + ("_OnlyActivate" if mode == "activate-only" else ""))
                or not (target_spawner is None and target[1] == door
                        or target_spawner == expected_target and target[1] == "BP_GameSpawner_C")):
            raise ValueError(f"Unverified direct door notification {record['roomId']} {origin} to {target}")
        class_path = trigger_class_path(props)
        receiver = receiver_asset + "." + door if target_spawner else "-"
        layers = tuple(room["layers"][slot] for slot in ("A", "D", "S"))
        rows = rules.setdefault(layers, [])
        row = "|".join((layer, *origin, class_path, link, *target, "-", mode, receiver,
                        record["receiverQuery"], *upstream))
        if row in rows:
            raise ValueError(f"Ambiguous notification rules {layers[1]}")
        rows.append(row)
    return rules


def trigger_class_path(name):
    folder = "PressurePlate" if name == "BP_PressurePlate_C" else "Lever"
    return "/Game/DungeonCrawler/Props/Common/Trigger/" + folder + "/" + name[:-2] + "." + name


def declarations_source():
    return '''
assert L.add_member_variable(bp, "MapSwitchTypes3745", L.get_basic_type_by_name("string"))
assert L.add_member_variable(bp, "MapSwitchClass3745", L.get_class_reference_type(u.Actor))
assert L.add_member_variable(bp, "MapSwitchActors3745", L.get_array_type(L.get_object_reference_type(u.Actor)))
assert L.add_member_variable(bp, "RglSecretRuleRows", L.get_basic_type_by_name("string"))
assert L.add_member_variable(bp, "RglSecretWatchRows", L.get_basic_type_by_name("string"))
assert L.add_member_variable(bp, "RglSecretWatchToken", L.get_basic_type_by_name("string"))
assert L.add_member_variable(bp, "RglSecretNextPoll", L.get_basic_type_by_name("real"))
assert L.add_member_variable(bp, "RglSecretMatchedCount", L.get_basic_type_by_name("int"))
assert L.add_member_variable(bp, "RglSecretMatchedActor", L.get_object_reference_type(u.Actor))
assert L.add_member_variable(bp, "RglSecretSpentTargets", L.get_array_type(L.get_basic_type_by_name("string")))
_RGL_SECRET_WATCH_FIELDS = (("Seen", "int"), ("Due", "real"), ("Direction", "int"), ("ActorPath", "string"))
for _secret_suffix, _secret_type in _RGL_SECRET_WATCH_FIELDS:
    assert L.add_member_variable(bp, "RglSecret" + _secret_suffix, L.get_array_type(L.get_basic_type_by_name(_secret_type)))
L.add_function_graph(bp, "RglPollSecretRule")
_secret_editor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglPollSecretRule")
_secret_editor.add_graph_input_parameter("Actors", L.get_array_type(L.get_object_reference_type(u.Actor)))
_secret_editor.add_graph_input_parameter("RoomLevel", L.get_object_reference_type(u.Object))
_secret_editor.add_graph_input_parameter("Rule", L.get_array_type(L.get_basic_type_by_name("string")))
_secret_editor.add_graph_input_parameter("Index", L.get_basic_type_by_name("int"))
L.add_function_graph(bp, "RglPollNativeRoomLinks")
L.add_function_graph(bp, "RglRepairNativeSequenceBindings")
_secret_editor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglRepairNativeSequenceBindings")
_secret_editor.add_graph_input_parameter("SequenceActor", L.get_object_reference_type(u.LevelSequenceActor))
for _secret_graph in ("RglRestoreNativeRoomLinks", "RglCheckNativeRoomLinks"):
    L.add_function_graph(bp, _secret_graph)
    _secret_editor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, _secret_graph)
    _secret_editor.add_graph_input_parameter("Stream", L.get_object_reference_type(u.LevelStreamingDynamic))
    _secret_editor.add_graph_input_parameter("Layer", L.get_basic_type_by_name("string"))
'''


def helpers_source():
    return ("_RGL_SECRET_LINKS = " + repr(binding_rows()) +
            "\n_RGL_SECRET_WATCH = " + repr(watcher_rules()) +
            "\n_RGL_SECRET_BINDING_REPAIRS = " + repr(binding_repairs()) + '''

def rgl_secret_layer(package):
    paths = ";".join(sorted({path for _, layer, path in _RGL_SECRET_LINKS if layer == "A"}))
    return value("KismetArrayLibrary", "Array_Contains", TargetArray=value(
        "KismetStringLibrary", "ParseIntoArray", SourceString=paths, Delimiter=";"), ItemToFind=package)
''')


def binding_repairs():
    # Dedicated binding repairs are needed for the reported floor and for the
    # Stables' two old locator paths, which also carry current GUID aliases.
    modules = {"Id_DungeonModule_Ruins_Refectory", "Id_DungeonModule_Ruins_Stables_02"}
    evidence = json.loads((DIRECTORY / "sequence-rules.json").read_text(encoding="utf-8-sig"))
    catalog = json.loads((DIRECTORY / "modules.json").read_text(encoding="utf8"))
    rooms = {room["id"]: room for floor in catalog["floors"].values() for room in floor["normal"]}
    repairs = {}
    for row in evidence:
        if row["roomId"] not in modules:
            continue
        assets = rooms[row["roomId"]]["layers"]
        key = (assets["D"], row["layer"], row["targetActor"], row["sequenceAsset"])
        members = []
        for binding in row["bindings"]:
            match, = binding["matches"]
            layer = match["layer"]
            actor, cls = match["name"], match["cls"]
            guid = binding["guid"]
            if (layer not in ("A", "D", "S") or binding["world"] != assets[layer]
                    or not _IDENTITY.fullmatch(actor) or not _IDENTITY.fullmatch(cls)
                    or len(guid) != 4 or not all(re.fullmatch(r"[0-9a-f]{8}", word) for word in guid)):
                raise ValueError(f"Unverified sequence binding {key} {actor}")
            members.append((layer, actor, cls, "".join(guid).upper()))
        if repairs.setdefault(key, members) != members:
            raise ValueError(f"Multiple definitions of original sequence bindings {key}")
    return repairs


def body_source():
    return "\n".join((DIRECTORY / name).read_text(encoding="utf8") for name in
                     ("rgl_secret_graph.py", "rgl_secret_bindings.py", "rgl_secret_watch.py"))
