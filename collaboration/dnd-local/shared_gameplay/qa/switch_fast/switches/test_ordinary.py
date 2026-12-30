"""Exercise only the ordinary host in the synthetic Blueprint interpreter."""
from test_switches import HERE, MechanismFixture, WATCH
import sys
import unittest
sys.path.insert(0, str(HERE.parent))
from switches import ordinary_adapter as ordinary
from test_room_capture import WorldObject


class FullMap(MechanismFixture):
    def __init__(self, module):
        super().__init__(module)
        del self.graphs["RglPollSecretRule"]
        self.queries = []
        self.missing = set()
        self.aliases = {}
        self.scope["L"].get_class_reference_type = lambda cls: ("class", cls)
        self.scope.update({
            "phase": lambda n: self.scope["value"]("Math", "EqualEqual_IntInt", A=self.scope["get"]("Phase"), B=n),
            "floor1_package_name": lambda text: text,
            "floor1_package_text": lambda text: text,
            "floor1_registered": lambda key: self.scope["value"]("GameplayStatics", "GetStreamingLevel", PackageName=key),
            "floor1_world_package": lambda s: self.scope["value"]("LevelStreaming", "GetWorldAssetPackageFName", self=s),
            "read_item": lambda f,i: (self.call("KismetArrayLibrary", "Array_Get", TargetArray=self.scope["get"](f), Index=i), "Item"),
        })
        for fn in (ordinary.declarations_source, ordinary.body_source):
            exec(compile(fn(), fn.__name__, "exec"), self.scope)
        self.fields["RglSecretSpentTargets"] = []
        self.fields["MapSwitchActors3745"] = []
        for suffix in ("Seen", "Due", "Direction", "ActorPath"):
            self.fields["RglSecret" + suffix] = []
        self.fields["Phase"] = 0 if "Ruins" in module else 6
        self.fields["CryptLayerHandles"] = list(self.rooms.values()) + [None]
        self.pawn.base = WorldObject(level=self.rooms["S"].level)
        for layer, stream in self.rooms.items():
            stream.visible = True
            if self.fields["Phase"] == 0:
                old = stream.level.path
                parent, leaf = stream.name.rsplit("/", 1)
                stream.name = parent + "/DCLayout_51_" + leaf.split("_LevelInstance_")[0] + "_1_2_3"
                stream.level.path = stream.name + "." + old.split(".",1)[1]
                for actor in self.actors:
                    if actor.level == stream.level:
                        self.soft_objects.pop(actor.path, None)
                        actor.path = stream.level.path + "." + actor.name
                        self.soft_objects[actor.path] = actor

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
        if name == "GetAllActorsOfClass":
            cls = arg("ActorClass")
            assert cls and cls.startswith("/Game/DungeonCrawler/Props/Common/"), cls
            self.queries.append(cls)
            return {"OutActors": [a for a in self.actors if a.cls == cls or getattr(a, "parent_class", None) == cls]}
        if name in ("Divide_IntInt", "Multiply_IntInt"):
            a,b = [int(self.evaluate(node.props["args"][k])) for k in "AB"]
            return {"ReturnValue": a // b if node.props["name"]=="Divide_IntInt" else a*b}
        return super().native(node)

    def poll(self, at):
        self.time = at
        self.run("ObserveMapSwitches3745")


class WholeMapTest(unittest.TestCase):
    def test_layer_class_queries(self):
        case = FullMap("Id_DungeonModule_Ruins_Stables_02")
        # Use the real layer dispatcher and rules with no loaded matching spawners.
        # Room-specific behavior is covered by the end-to-end checks below.
        case.soft_objects.clear()
        case.actors = []
        layers = 0
        placed = 0
        for paths, rules in WATCH.items():
            for layer in "AD":
                rows = [r.split("|") for r in rules if r[0] == layer]
                if not rows:
                    continue
                layers += 1
                package = paths["AD".index(layer)]
                stream = case.rooms[layer]
                stream.name = package + "_LevelInstance_775"
                stream.level.path = stream.name + ".X:PersistentLevel"
                names = {r[4] for r in rows if r[2] == "BP_GameSpawner_C"} | {r[11] for r in rows if r[11] != "-"}
                if not names:
                    placed += 1
                case.queries.clear()
                case.run("ObserveMapSwitchLayer3745", Stream=stream, Layer=layer, Path=package)
                self.assertEqual(case.queries, sorted(names))
                self.assertEqual(case.fields["MapSwitchActors3745"], [])
                self.assertIsNone(case.fields["MapSwitchClass3745"])
                self.assertIsNone(case.fields["RglSecretMatchedActor"])
        self.assertEqual((layers, placed), (24, 2))

    def test_missing_and_redirected_classes_do_not_scan(self):
        case = FullMap("Id_DungeonModule_Ruins_Stables_02")
        paths = sorted({r.split("|")[4] for p, rows in WATCH.items() if "Ruins_Stables_02" in p[0] for r in rows})
        case.missing.add(paths[0])
        case.aliases[paths[1]] = "/Game/Unexpected.Redirected_C"
        case.poll(0)
        self.assertEqual(case.queries, [])
        self.assertIsNone(case.fields["MapSwitchClass3745"])
        case.missing.clear()
        case.aliases.clear()
        case.poll(.25)
        self.assertEqual(case.queries, paths)
        case.rooms["A"].retiring = True
        case.poll(.5)
        self.assertEqual(case.queries, paths)
        self.assertIsNone(case.fields["MapSwitchClass3745"])
        self.assertEqual(case.fields["MapSwitchActors3745"], [])

    def test_static_stables_paused_endpoint_only(self):
        case = FullMap("Id_DungeonModule_Ruins_Stables_02")
        row = next(r.split("|") for p, rows in WATCH.items() if "Ruins_Stables_02" in p[0]
                   for r in rows if r.split("|")[13] != "-")
        group = case.place(*row[13:16])
        group.root.parent = case.placed[row[5]].root
        marker = case.place(*row[1:4])
        marker.root.parent = group.root
        trigger = case.spawn(marker.name, "plate-live", "BP_PressurePlate_C", asset="Trigger/PressurePlate")
        case.sequence_asset.path = row[9]
        case.poll(0)
        trigger.tags = {"State.Interactable.Activated"}
        case.poll(.25)
        case.poll(.55)
        self.assertEqual(case.events, [])
        case.player.frame, case.player.paused = 2.0, True
        trigger.tags = {"State.Interactable.Deactivated"}
        case.poll(.8)
        case.poll(1.05)
        self.assertEqual(case.events, ["PlayReverse"])
        self.assertEqual(case.bindings, {})
        self.assertEqual(case.attached, [])
        case.player.playing, case.player.paused, case.player.frame = False, True, 0.0
        case.rooms["A"].retiring = True
        trigger.tags = {"State.Interactable.Activated"}
        case.poll(1.4)
        case.poll(1.65)
        self.assertEqual(case.events, ["PlayReverse"])

    def test_lower_ordinary_door_never_opened(self):
        case = FullMap("Id_DungeonModule_Armory")
        row = next(r.split("|") for p, rows in WATCH.items() if p[0].endswith("/Armory_A") for r in rows)
        trigger = case.placed[row[1]]
        if row[2] == "BP_GameSpawner_C":
            trigger = case.spawn(row[1], "switch-live", row[4].split(".")[-1])
            trigger.cls = row[4]
        trigger.tags = {"State.Interactable.Deactivated"}
        case.poll(0)
        trigger.tags = {"State.Interactable.Activated"}
        case.poll(.25)
        case.poll(1.0)
        self.assertTrue(any("lever-state-changed" in note for note in case.notes))
        self.assertEqual(case.events, [])
        self.assertEqual(case.attached, [])


if __name__ == "__main__":
    unittest.main()

