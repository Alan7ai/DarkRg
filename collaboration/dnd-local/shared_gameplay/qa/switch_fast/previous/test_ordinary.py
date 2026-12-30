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
        if node.props["name"] in ("Divide_IntInt", "Multiply_IntInt"):
            a,b = [int(self.evaluate(node.props["args"][k])) for k in "AB"]
            return {"ReturnValue": a // b if node.props["name"]=="Divide_IntInt" else a*b}
        return super().native(node)

    def poll(self, at):
        self.time = at
        self.run("ObserveMapSwitches3745")


class WholeMapTest(unittest.TestCase):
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

