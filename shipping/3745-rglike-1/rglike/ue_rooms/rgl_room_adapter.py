"""Source inserts for the independent RGL manager's two-pass UE authoring."""

import json
import math
from pathlib import Path


def declare_source():
    """Run before compiling function signatures on the RGL manager."""
    return Path(__file__).with_name("rgl_room_declarations.py").read_text(encoding="utf-8")


def graph_source():
    """Run after compiling signatures and after defining the graph helpers."""
    body = Path(__file__).with_name("rgl_room_graph.py").read_text(encoding="utf-8")
    bindings = {}
    markers = known_starts(bindings=bindings)
    early = early_starts(markers)
    base = Path(__file__).resolve().parents[1]
    stage = json.loads((base / "core/format.json").read_text(encoding="utf8"))["stage"]
    return ("_RR_FLOOR_COLUMN = " + repr(stage.index("floor")) + "\n"
            "_RR_FIXED_MIMICS = " + repr(fixed_mimics(base)) + "\n"
            "_RR_VERIFIED_STARTS = " + repr(markers) + "\n"
            "_RR_EARLY_STARTS = " + repr(early) + "\n"
            "_RR_START_LAYERS = " + repr(bindings) + "\n" + body)


def fixed_mimics(base):
    # Verified cooked D exports (96 and 38). The Great Hall marker retains
    # its editor name, but both exports use BP_GameSpawner and PersistentLevel.
    floors = json.loads((base / "rooms/rooms.json").read_text(encoding="utf8"))["floors"]
    specs = (
        ("ruins", "boss", "Id_DungeonModule_Ruins_GreatHall_01_Destroyed", "BP_Roaster04On_C_4",
         "Simple", "3BFFF22EA11DC39C869E43D187F03A4E513A9DB32541AF93893B91BCEA818DF4"),
        ("crypt", "normal", "Id_DungeonModule_Barracks", "BP_GameSpawner_C_62",
         "MidLevel", "A4CC487059C7872471B11A06328D0CC6483180547B27131ADF0CE965865F192F"),
    )
    result = []
    for floor, kind, key, marker, style, digest in specs:
        room, = [r for r in floors[floor][kind] if r["id"] == key]
        if room["layerSha256"]["D"] != digest:
            raise ValueError("Recheck fixed mimic export in " + key)
        result.append((floor + ":T3", str(room["grade"] + 1000), key, room["layers"]["D"],
                       marker, "Id_Spawner_New_Monster_Mimic_Medium_" + style))
    return result


def early_starts(known=None, directory=Path(__file__).resolve().parents[1] / "rooms"):
    """Only rooms with a single verified identity and no known original transform."""
    if known is None:
        known = known_starts(directory)
    floors = json.loads((directory / "rooms.json").read_text(encoding="utf8"))["floors"]
    selected = {}
    for room in floors["ruins"]["normal"] + floors["ruins"]["boss"]:
        layers = room["layers"]
        marks = room["spawnCandidates"]
        if layers["D"] in known or len(marks) != 1:
            continue
        mark = marks[0]
        if mark["kind"] != "playerStart":
            continue
        if (mark["actorClass"] != "DCPlayerStart" or mark["layer"] not in ("A", "D")
                or mark["objectName"] != "DCPlayerStart_" + str(mark["actorNumber"] - 1)
                or layers["D"] in selected or len(set(layers.values())) != 3):
            raise ValueError("Unverified runtime-only marker " + room["id"])
        selected[layers["D"]] = (layers["A"], layers["S"], mark["layer"], mark["objectName"])
    return selected


def known_starts(directory=Path(__file__).resolve().parents[1] / "rooms", *, bindings=None):
    """Bind optional original marker poses to the exact catalog build."""
    catalog = json.loads((directory / 'rooms.json').read_text(encoding='utf-8'))
    rooms = {room['id']: room for floor in catalog['floors'].values()
             for room in floor['normal'] + floor['boss']}
    points = json.loads((directory / 'native-starts.json').read_text(encoding='utf-8'))
    seen, compiled = set(), {}
    for pt in points:
        room = rooms[pt['room']]
        layer = pt['layer']
        name = pt['objectName']
        key = (pt['room'], layer, name)
        loc, rot = pt['location'], pt['rotation']
        marker, = [v for v in room['spawnCandidates'] if v['kind'] == 'playerStart'
                   and v['layer'] == layer and v['objectName'] == name]
        if (key in seen or layer not in ('A', 'D', 'S') or marker['actorClass'] != 'DCPlayerStart'
                or marker['exportIndex'] != pt['exportIndex'] or room['layerSha256'][layer] != pt['sha256']
                or (marker['location'] is not None and loc != marker['location'])
                or len(loc) != 3 or not all(map(math.isfinite, loc))
                or not all(abs(x) < 1500 for x in loc[:2]) or not -2400 < loc[2] < 4800
                or (rot is not None and (len(rot) != 3 or not all(abs(x) <= 360 for x in rot)))):
            raise ValueError('Unverified chamber marker ' + str(key))
        seen.add(key)
        if bindings is not None:
            layers = room["layers"]
            expected = (layers["A"], layers["S"])
            if bindings.setdefault(layers["D"], expected) != expected:
                raise ValueError("Ambiguous original layer assignment for " + pt["room"])
        point = "(X=%.9f,Y=%.9f,Z=%.9f)" % tuple(loc)
        facing = None if rot is None else "(Pitch=%.9f,Yaw=%.9f,Roll=%.9f)" % tuple(rot)
        compiled.setdefault(room['layers']['D'], []).append((layer, room['layers'][layer], name, point, facing))
    return compiled


_POPULATION_ENTRY = '''    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FilterInfernoGroups3745")
    flow,_ = branch(entry(), get("InfernoActive3745"))
    flow,_ = branch(flow, get("PlanReady"))
    flow,_ = branch(flow, value("Actor","HasAuthority"))
    flow,_ = branch(flow, valid(arg("Stream")))
    flow,_ = branch(flow, value("LevelStreaming","IsLevelLoaded",self=arg("Stream")))
    _,flow = branch(flow, value("LevelStreaming","IsLevelVisible",self=arg("Stream")))
    instance=value("LevelStreaming","GetLoadedLevel",self=arg("Stream"))
    flow,_=branch(flow,valid(instance))
'''

_POPULATION_SCOPE = '''    # The RGL director is streaming this exact Inferno encounter. This body
    # is authored before the RGL room helper functions, so use the shared
    # manager graph helpers here.
    stage = get("RglStage3745")
    flow,_ = branch(flow, crypt_bool("GreaterEqual_IntInt", A=stage, B="11"))
    flow,_ = branch(flow, crypt_bool("LessEqual_IntInt", A=stage, B="15"))
    flow,_ = branch(flow, crypt_bool("EqualEqual_IntInt", A=get("RglPhase3745"), B="3"))  # STREAM
    flow,_ = branch(flow, crypt_bool("EqualEqual_IntInt", A=get("RglRoomState"), B="4"))  # _RR_LOADING
    flow,_ = branch(flow, get("RglRoomWaitingD"))
    _,flow = branch(flow, get("RglRoomClosing"))
    flow,_ = branch(flow, get("RglCombatActive"))
    token = get("RglRoomToken")
    _,flow = branch(flow, value("KismetStringLibrary", "IsEmpty", InString=token))
    for expected in (get("RglNonce3745"), get("RglCombatToken")):
        flow,_ = branch(flow, value("KismetStringLibrary", "EqualEqual_StrStr", A=token, B=expected))
    for expected in (get("RglRoomPathD"), get("RglCombatRoomPath")):
        flow,_ = branch(flow, value("KismetStringLibrary", "EqualEqual_StrStr", A=arg("Path"), B=expected))
    for expected in (get("RglRoomD"), get("RglCombatStream")):
        flow,_ = branch(flow, equal(arg("Stream"), expected))
    for layer in (arg("Stream"), get("RglRoomA"), get("RglRoomS")):
        flow,_ = branch(flow, valid(layer))
        package = value("LevelStreaming", "GetWorldAssetPackageFName", self=layer)
        registered = value("GameplayStatics", "GetStreamingLevel", PackageName=package)
        flow,_ = branch(flow, equal(layer, registered))
        flow,_ = branch(flow, value("LevelStreaming", "ShouldBeLoaded", self=layer))
        _,flow = branch(flow, value("LevelStreaming", "GetIsRequestingUnloadAndRemoval", self=layer))
    for layer in (get("RglRoomA"), get("RglRoomS")):
        flow,_ = branch(flow, value("LevelStreaming", "IsLevelLoaded", self=layer))
        flow,_ = branch(flow, valid(value("LevelStreaming", "GetLoadedLevel", self=layer)))
        flow,_ = branch(flow, value("LevelStreaming", "IsLevelVisible", self=layer))
'''


def install_population(source):
    """Re-scope the existing Inferno filter in the RGL manager source copy."""
    if source.count(_POPULATION_ENTRY) != 1:
        raise ValueError("Expected exactly one ordinary Inferno population filter entry")
    entry = _POPULATION_ENTRY.replace('get("InfernoActive3745")', 'get("RglActive3745")', 1)
    return source.replace(_POPULATION_ENTRY, entry + _POPULATION_SCOPE, 1)
