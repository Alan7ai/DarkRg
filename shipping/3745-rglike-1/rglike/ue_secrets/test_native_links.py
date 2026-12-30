"""Run the emitted room graphs against independent, synthetic streamed instances."""

import copy
import json
import math
from pathlib import Path
import sys
import unittest

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent / "ue_rooms"))
from test_room_capture import Fixture, WorldObject
from rgl_secret_adapter import binding_rows, declarations_source, helpers_source, body_source, watcher_rules


DATA = json.loads((DIRECTORY / "native-links.json").read_text(encoding="utf-8-sig"))
R = next(row["roomD"][:-2] for row in DATA if "Ruins_Refectory" in row["roomD"])
REFA = [row for row in DATA if row["sourcePackage"] == R + "_A"]


class MechanismFixture(Fixture):
    def __init__(self, module="Id_DungeonModule_Ruins_Refectory"):
        super().__init__()
        self.queries = []
        self.missing = set()
        self.aliases = {}
        self.scope["L"].get_class_reference_type = lambda cls: ("class", cls)
        for class_name in ("Actor", "LevelSequenceActor"):
            setattr(self.scope["u"], class_name, type(class_name, (), {"static_class": staticmethod(lambda: "class")}))
        self.scope["crypt_cast_widget"] = lambda flow, obj, _: (flow, obj)
        self.scope["append"] = lambda flow, name, item: self.link(
            flow, self.call("KismetArrayLibrary", "Array_Add", TargetArray=self.scope["get"](name), NewItem=item))
        for fn in (declarations_source, helpers_source, body_source):
            exec(compile(fn(), fn.__name__, "exec"), self.scope)
        self.fields["MapSwitchActors3745"] = []
        self.fields["RglSecretSpentTargets"] = []
        for suffix in ("Seen", "Due", "Direction", "ActorPath"):
            self.fields["RglSecret" + suffix] = []
        self.fields.update(RglActive3745=True, RglNonce3745="stage", RglRoomToken="stage",
                           RglRoomState=4, RglRoomWaitingA=True, EndingRound3744=False)
        self.notes = []
        self.events = []
        self.attached = []
        self.rooms = {}
        self.placed = {}
        self.sequence_asset = WorldObject(path=R.removesuffix("Ruins_Refectory") +
                                                "Ruins_Refevtory_Floor.Ruins_Refevtory_Floor")
        self.player = WorldObject()
        self.player.frame = 0.0
        self.player.playing = False
        self.player.paused = False
        self.player.reversed = False
        self.bindings = {}
        catalog = json.loads((DIRECTORY.parent / "rooms/rooms.json").read_text(encoding="utf8"))["floors"]
        room = next(room for floor in catalog.values() for room in floor["normal"] if room["id"] == module)
        for index, layer in enumerate(("A", "D", "S")):
            path = room["layers"][layer]
            package = f"{path}_LevelInstance_{index + 10}"
            level = WorldObject(path=f"{package}.{path.rsplit('/', 1)[-1]}:PersistentLevel")
            stream = WorldObject(package, level=level, visible=False)
            self.streams.append(stream)
            self.fields["RglRoom" + layer] = stream
            self.fields["RglRoomPath" + layer] = path
            self.fields["RglRoomReadyLevel" + layer] = level
            self.rooms[layer] = stream
        for row in DATA:
            if row["roomId"] != module:
                continue
            layer = row["layer"]
            parent = self.place(row["linkerName"], row["linkerClass"], row["linkerRoot"], layer=layer)
            child = self.place(row["childName"], row["childClass"], row["childRoot"], layer=layer)
            child.root.relative_transform = {key.capitalize(): tuple(value)
                                             for key, value in row["relativeTransform"].items()}
            child.root.parent = parent.root
        self.place("Blockout_Box_C_27", "Blockout_Box_C", "BlockoutRoot")
        self.place("BP_LevelSequenceSoundActor_C_0", "BP_LevelSequenceSoundActor_C", "SoundRoot")
        self.place("BP_DCAkPortalSync_C_2", "BP_DCAkPortalSync_C", "PortalRoot", layer="S")

    def place(self, name, cls, component, *, layer="A"):
        if name in self.placed:
            return self.placed[name]
        level = self.rooms[layer].level
        actor = WorldObject(name, "/Example." + cls, level.path + "." + name, level=level, outer=level)
        actor.root = WorldObject(component)
        actor.tags = set()
        actor.owner = None
        self.placed[name] = actor
        self.soft_objects[actor.path] = actor
        self.actors.append(actor)
        return actor

    def spawn(self, marker, name, cls, *, asset="Trigger/Lever", layer="A"):
        actor = self.place(name, cls, "NewRoot", layer=layer)
        actor.cls = f"/Game/DungeonCrawler/Props/Common/{asset}/{cls[:-2]}.{cls}"
        actor.owner = self.placed[marker]
        actor.tags.add("State.Interactable.Deactivated")
        return actor

    def native(self, node):
        name = node.props["name"]
        def arg(key):
            return self.evaluate(node.props["args"][key])
        if name == "MakeSoftClassPath":
            return {"ReturnValue": arg("PathString")}
        if name == "Conv_SoftClassReferenceToClass":
            path = arg("SoftClass")
            return {"ReturnValue": None if path in self.missing else self.aliases.get(path, path)}
        if name == "IsValidClass":
            return {"ReturnValue": bool(arg("Class"))}
        if name == "ClassIsChildOf":
            return {"ReturnValue": arg("TestClass").startswith("/Game/")}
        if name == "SetClassPropertyByName":
            self.fields[arg("PropertyName")] = arg("Value")
            return {}
        if name == "EqualEqual_ClassClass":
            return {"ReturnValue": arg("A") == arg("B")}
        if name == "GetAllActorsOfClass" and arg("ActorClass") != "/Script/Engine.Actor":
            cls = arg("ActorClass")
            assert cls and cls.startswith("/Game/DungeonCrawler/Props/Common/"), cls
            self.queries.append(cls)
            return {"OutActors": [a for a in self.actors if a.cls == cls or getattr(a, "parent_class", None) == cls]}
        args = {key: self.evaluate(ref) for key, ref in node.props["args"].items()}
        current = args.get("self")

        def parse():
            return tuple(float(term.split("=")[1]) for term in args["InString"].split())

        if name == "PrintString":
            self.notes.append(args["InString"])
            return {}
        if name == "K2_AttachToComponent":
            self.attached.append(current)
            current.parent = args["Parent"]
            return {"ReturnValue": True}
        if name == "Conv_StringToVector":
            return {"OutConvertedVector": parse(), "OutIsValid": True}
        if name == "Conv_StringToRotator":
            return {"OutConvertedRotator": parse(), "OutIsValid": True}
        if name == "BreakTransform":
            return args["InTransform"]
        if name == "BreakRotator":
            return dict(zip(("Pitch", "Yaw", "Roll"), args["InRot"]))
        if name == "Array_Get":
            return {"Item": args["TargetArray"][int(args["Index"])]}
        if name == "Array_Add":
            args["TargetArray"].append(args["NewItem"])
            return {"ReturnValue": len(args["TargetArray"]) - 1}
        if name == "Array_Clear":
            args["TargetArray"].clear()
            return {}
        if name == "Array_Resize":
            args["TargetArray"].extend([0] * (int(args["Size"]) - len(args["TargetArray"])))
            return {}
        if name == "Array_Set":
            args["TargetArray"][int(args["Index"])] = args["Item"]
            return {}
        if name.startswith("Conv_") and "SoftClass" in name:
            return {"ReturnValue": next(iter(args.values()))}
        if name == "SendGameplayEventToActor":
            self.events.append(args["EventTag"])
            return {}
        if name in ("Play", "PlayReverse"):
            self.events.append(name)
            current.playing = True
            current.paused = False
            current.reversed = name == "PlayReverse"
            return {}
        if name == "FlushNetDormancy":
            return {}
        if name == "GetBoundObjects":
            return {"ReturnValue": self.bindings.get(args["ObjectBinding"], [])}
        if name == "AddBinding":
            self.bindings.setdefault(args["Binding"], []).append(args["Actor"])
            return {}
        ops = {
            "ParseIntoArray": lambda: args["SourceString"].split(args["Delimiter"]),
            "EndsWith": lambda: args["SourceString"].endswith(args["InSuffix"]),
            "Array_LastIndex": lambda: len(args["TargetArray"]) - 1,
            "Array_Length": lambda: len(args["TargetArray"]),
            "Subtract_VectorVector": lambda: tuple(a - b for a, b in zip(args["A"], args["B"])),
            "NormalizedDeltaRotator": lambda: tuple((a - b + 180) % 360 - 180 for a, b in zip(args["A"], args["B"])),
            "Subtract_DoubleDouble": lambda: float(args["A"]) - float(args["B"]),
            "VSize": lambda: math.hypot(*args["A"]),
            "Abs": lambda: abs(args["A"]),
            "Add_IntInt": lambda: int(args["A"]) + int(args["B"]),
            "GetOwner": lambda: current.owner,
            "GetAbilitySystemComponent": lambda: args["Actor"],
            "GetGameplayTagCount": lambda: int(args["GameplayTag"].split('"')[1] in current.tags),
            "BooleanXOR": lambda: args["A"] != args["B"],
            "BooleanAND": lambda: args["A"] and args["B"],
            "Array_Contains": lambda: args["ItemToFind"] in args["TargetArray"],
            "SelectInt": lambda: args["A"] if args["bPickA"] else args["B"],
            "SelectFloat": lambda: args["A"] if args["bPickA"] else args["B"],
            "GetSequence": lambda: self.sequence_asset,
            "GetSequencePlayer": lambda: self.player,
            "GetFrameDuration": lambda: 60,
            "GetCurrentTime": lambda: self.player.frame,
            "GetStartTime": lambda: 0.0,
            "GetEndTime": lambda: 2.0,
            "IsPlaying": lambda: self.player.playing,
            "IsPaused": lambda: self.player.paused,
            "IsReversed": lambda: self.player.reversed,
            "Conv_QualifiedFrameTimeToSeconds": lambda: args["InFrameTime"],
            "GetComponentByClass": lambda: current.root,
            "GetAnimInstance": lambda: current,
            "Montage_IsPlaying": lambda: bool(getattr(current, "playing", False)),
        }
        if name in ops:
            return {"ReturnValue": ops[name]()}
        return super().native(node)

    def restore(self, stream=None):
        self.run("RglRestoreNativeRoomLinks", Layer="A", Stream=stream or self.rooms["A"])

    def poll(self, at):
        self.fields.update(RglRoomState=6, RglRoomStillLive=True)
        for stream in self.rooms.values():
            stream.visible = True
        self.time = at
        self.run("RglPollNativeRoomLinks")


class NativeLinksTest(unittest.TestCase):
    def test_exact_asset_sources(self):
        rows = binding_rows()
        self.assertEqual(sum(map(len, rows.values())), len(DATA))
        self.assertGreaterEqual(len(rows), 20)
        self.assertEqual(len(REFA), 5)
        watch = watcher_rules()
        self.assertEqual({key[0] for key in rows}, {key[1] for key in watch})
        self.assertEqual(sum(map(len, watch.values())), 87)
        invalid = copy.deepcopy(DATA)
        invalid[0]["linkerRoot"] = "Other;root"
        with self.assertRaises(ValueError):
            binding_rows(evidence=invalid)

    def test_rebuild_missing_attachment_only_and_keep_native_pose(self):
        case = MechanismFixture()
        lever = case.placed["BP_GameSpawner_C_43"].root
        gate = case.placed["BP_Portcullis_C_1"].root
        gate.parent = WorldObject("wrong-parent")
        expected = lever.relative_transform
        lever.parent = None
        case.restore()
        self.assertEqual(case.attached, [lever])
        self.assertIs(lever.parent, case.placed["BP_GameObjectLinker_C_1"].root)
        self.assertEqual(lever.relative_transform, expected)
        self.assertEqual(gate.parent.name, "wrong-parent")
        self.assertTrue(any(line.endswith("restored-before-registration") for line in case.notes))
        case.restore()
        self.assertEqual(case.attached, [lever])

    def test_wrong_instance_pose_or_visible_layer_are_never_reattached(self):
        case = MechanismFixture()
        lever = case.placed["BP_GameSpawner_C_43"]
        lever.root.parent = None
        case.restore(stream=case.rooms["D"])
        case.rooms["A"].visible = True
        case.restore()
        case.rooms["A"].visible = False
        lever.outer = case.rooms["D"].level
        case.restore()
        lever.outer = case.rooms["A"].level
        lever.root.relative_transform["Location"] = (30, 20, 0)
        case.restore()
        self.assertEqual(case.attached, [])
        self.assertIsNone(lever.root.parent)

    def test_wall_notifications_only_follow_true_lever_changes(self):
        case = MechanismFixture()
        lever = case.spawn("BP_GameSpawner_C_43", "wall-live", "BP_WallLever_C")
        gate = case.placed["BP_Portcullis_C_1"]
        case.poll(0)
        lever.tags = {"State.Interactable.Activated"}
        case.poll(0.2)
        case.poll(0.45)
        self.assertEqual(case.events, [])
        case.poll(0.71)
        case.poll(1.2)
        self.assertEqual(case.events, ['(TagName="Ability.Props.Open")'])
        gate.tags = {"State.Interactable.Open"}
        lever.tags = {"State.Interactable.Deactivated"}
        case.poll(1.45)
        gate.tags = {"State.Interactable.Close"}
        case.poll(2.0)
        self.assertEqual(case.events, ['(TagName="Ability.Props.Open")'])
        self.assertTrue(any(line.endswith("native-door-response") for line in case.notes))

    def test_floor_uses_original_sequence_player_in_both_directions(self):
        case = MechanismFixture()
        existing = "(Guid=E4FB562A49CFE2D9DA5C2F8AEF07F902,SequenceID=0,ResolveParentIndex=-1)"
        case.bindings[existing] = [case.placed["BP_LevelSequenceSoundActor_C_0"]]
        lever = case.spawn("BP_GameSpawner_C_20", "floor-live", "BP_FloorLever_C")
        case.poll(0)
        lever.tags = {"State.Interactable.Activated"}
        case.poll(0.2)
        case.poll(0.8)
        self.assertEqual(case.events, ["Play"])
        self.assertEqual(sorted(actor.name for agents in case.bindings.values() for actor in agents),
                         ["BP_DCAkPortalSync_C_2", "BP_LevelSequenceSoundActor_C_0", "Blockout_Box_C_27"])
        case.player.playing = False
        case.player.frame = 2.0
        lever.tags = {"State.Interactable.Deactivated"}
        case.poll(1.1)
        case.poll(1.7)
        self.assertEqual(case.events, ["Play", "PlayReverse"])
        self.assertTrue(all(len(actors) == 1 for actors in case.bindings.values()))

    def test_stables_pressure_plates_can_reverse_endpoint_pauses(self):
        case = MechanismFixture("Id_DungeonModule_Ruins_Stables_02")
        entries = next(rows for paths, rows in watcher_rules().items() if "Ruins_Stables_02" in paths[0])
        rules = [row.split("|") for row in entries]
        self.assertEqual(len(rules), 7)
        self.assertEqual({row[12] for row in rules}, {"resume-at-opposite-end"})
        plates = []
        for rule in [row for row in rules if row[13] != "-"][:2]:
            case.sequence_asset.path = rule[9]
            group = case.place(*rule[13:16])
            group.root.parent = case.placed[rule[5]].root
            marker = case.place(*rule[1:4])
            marker.root.parent = group.root
            plate = case.spawn(marker.name, f"plate-{len(plates)}", "BP_PressurePlate_C", asset="Trigger/PressurePlate")
            plates.append(plate)

        case.poll(0)

        def switch(at, active, controls=plates):
            state = "Activated" if active else "Deactivated"
            for plate in controls:
                plate.tags = {"State.Interactable." + state}
            case.poll(at)
            case.poll(at + 0.25)

        switch(0.25, True, plates[:1])
        self.assertEqual(case.events, ["Play"])
        case.player.playing, case.player.paused, case.player.frame = False, True, 1.9999999
        switch(0.75, True, plates[1:])
        self.assertEqual(case.events, ["Play"])
        self.assertTrue(case.player.paused)
        switch(1.25, False)
        self.assertEqual(case.events, ["Play", "PlayReverse"])
        case.player.playing, case.player.paused, case.player.frame = False, True, 0.0
        switch(1.75, True, plates[:1])
        self.assertEqual(case.events, ["Play", "PlayReverse", "Play"])
        self.assertEqual(sum(line.endswith("native-sequence-resuming-at-end") for line in case.notes), 2)

        case.player.playing, case.player.paused, case.player.frame = False, True, 1.0
        switch(2.25, False)
        self.assertEqual(case.events, ["Play", "PlayReverse", "Play"])
        self.assertTrue(case.player.paused)
        self.assertTrue(any(line.endswith("native-sequence-paused") for line in case.notes))

    def test_other_reversible_sequences_keep_their_endpoint_pauses(self):
        case = MechanismFixture()
        lever = case.spawn("BP_GameSpawner_C_20", "floor-live", "BP_FloorLever_C")
        case.poll(0)
        lever.tags = {"State.Interactable.Activated"}
        case.poll(0.25)
        case.poll(0.8)
        self.assertEqual(case.events, ["Play"])
        case.player.playing, case.player.paused, case.player.frame = False, True, 2.0
        lever.tags = {"State.Interactable.Deactivated"}
        case.poll(1.1)
        case.poll(1.7)
        self.assertEqual(case.events, ["Play"])
        self.assertTrue(case.player.paused)

    def test_foreign_lever_and_replaced_actor_cannot_trigger(self):
        case = MechanismFixture()
        lever = case.spawn("BP_GameSpawner_C_43", "wall-live", "BP_WallLever_C")
        case.poll(0)
        lever.tags = {"State.Interactable.Activated"}
        case.poll(0.2)
        case.actors.remove(lever)
        replacement = case.spawn("BP_GameSpawner_C_43", "wall-replacement", "BP_WallLever_C")
        replacement.tags = {"State.Interactable.Activated"}
        case.poll(0.8)
        replacement.owner = case.placed["BP_GameSpawner_C_1"]
        replacement.tags = {"State.Interactable.Deactivated"}
        case.poll(1.2)
        case.poll(1.8)
        self.assertEqual(case.events, [])

    def test_spawned_dark_wall_recipient_uses_the_original_owner_and_no_duplicate_event(self):
        case = MechanismFixture("Id_DungeonModule_Catacomb")
        first = case.spawn("BP_GameSpawner_C_42", "upper-lever", "BP_WallLever_C", layer="D")
        second = case.spawn("BP_GameSpawner_C_44", "lower-lever", "BP_WallLever_C", layer="D")
        gate = case.spawn("BP_GameSpawner_C_40", "target-wall", "BP_CryptSecretWallDoor_C",
                          asset="SecretWallDoor", layer="D")
        gate.tags = {"State.Interactable.Close"}
        case.poll(0)
        first.tags = {"State.Interactable.Activated"}
        case.poll(0.2)
        case.poll(0.8)
        self.assertEqual(case.events, ['(TagName="Ability.Props.Open")'])
        gate.tags = {"State.Interactable.Open"}
        second.tags = {"State.Interactable.Activated"}
        case.poll(1.1)
        case.poll(1.7)
        self.assertEqual(case.events, ['(TagName="Ability.Props.Open")'])

    def test_only_activate_sequence_remains_one_use_even_if_lever_state_changes(self):
        case = MechanismFixture("Id_DungeonModule_Batroost")
        case.sequence_asset.path = (
            "/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Center/"
            "Inferno_Batroost/Inferno_ConceptTest_Sequence.Inferno_ConceptTest_Sequence")
        lever = case.spawn("BP_GameSpawner_C_3", "bat-wall-lever", "BP_WallLever_C")
        lever.tags.clear()
        case.poll(0)
        lever.tags = {"State.Interactable.Activated"}
        case.poll(0.2)
        case.poll(0.9)
        self.assertEqual(case.events, ["Play"])
        case.player.playing = False
        case.player.frame = 2.0
        lever.tags.clear()
        case.poll(1.2)
        case.poll(1.8)
        lever.tags = {"State.Interactable.Activated"}
        case.poll(2.1)
        case.poll(2.7)
        self.assertEqual(case.events, ["Play"])

    def test_nested_statue_member_requires_its_original_group_and_linker(self):
        case = MechanismFixture("Id_DungeonModule_Ruins_Chapel")
        group = case.place("BP_GameSpawnerGroup_C_1", "BP_GameSpawnerGroup_C", "DefaultSceneRoot")
        marker = case.place("BP_GameSpawner_C_27", "BP_GameSpawner_C", "SceneComponent")
        marker.root.parent = group.root
        lever = case.spawn(marker.name, "statue-live", "BP_StatueLever_C")
        gate = case.spawn("BP_GameSpawner_C_26", "spawned-gate", "BP_Portcullis_C", asset="Door/Portcullis")
        gate.tags = {"State.Interactable.Close"}
        case.poll(0)
        lever.tags = {"State.Interactable.Activated"}
        case.poll(0.2)
        case.poll(0.8)
        self.assertEqual(case.events, [])
        group.root.parent = case.placed["BP_GameObjectLinker_C_0"].root
        lever.tags = {"State.Interactable.Deactivated"}
        case.poll(1.1)
        lever.tags = {"State.Interactable.Activated"}
        case.poll(1.4)
        case.poll(2.0)
        self.assertEqual(case.events, ['(TagName="Ability.Props.Open")'])


if __name__ == "__main__":
    unittest.main()

