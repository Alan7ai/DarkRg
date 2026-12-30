"""Exercise the pre-visibility graph without loading any game or editor."""
import json
from pathlib import Path
import unittest

from rgl_room_adapter import fixed_mimics
from test_room_capture import Fixture, Graph, Node, WorldObject


ROOT = Path(__file__).resolve().parents[1]
SPAWNER = "/Game/DungeonCrawler/Core/Game/Spawner/BP_GameSpawner.BP_GameSpawner_C"
DATA = "/Game/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/"


class MimicFixture(Fixture):
    def __init__(self):
        super().__init__()
        self.graphs["prepare"] = self.scope["g"] = Graph()
        end = self.scope["rr_fixed_mimic"](self.scope["entry"](), self.scope["get"]("RglRoomD"))
        self.link(end, Node("store", {"name": "continued", "data": "true"}))

    def native(self, node):
        name = node.props["name"]
        a = node.props["args"]
        if name == "Add_IntInt":
            return {"ReturnValue": int(self.evaluate(a["A"])) + int(self.evaluate(a["B"]))}
        if name == "Array_Get":
            return {"Item": self.evaluate(a["TargetArray"])[self.evaluate(a["Index"])]}
        if name in ("Conv_ClassToSoftClassReference", "Conv_SoftClassReferenceToString"):
            return {"ReturnValue": self.evaluate(next(iter(a.values())))}
        if name == "LoadAsset_Blocking":
            self.loads.append(self.evaluate(a["Asset"]))
            return {"ReturnValue": self.asset}
        if name == "SetObjectPropertyByName":
            self.writes.append(tuple(self.evaluate(a[k]) for k in ("Object", "PropertyName", "Value")))
            return {}
        return super().native(node)

    def setup_point(self, spec):
        floor, band, room, path, marker, original = spec
        self.loads, self.writes = [], []
        self.level = WorldObject(path=path + "_LevelInstance_23." + path.split("/")[-1] + ":PersistentLevel")
        self.actor = WorldObject(marker, SPAWNER, self.level.path + "." + marker, outer=self.level)
        self.soft_objects = {self.actor.path: self.actor}
        target = original + "_Elite"
        self.asset = WorldObject(path=DATA + target + "." + target)
        self.fields.update(RglRoomD=WorldObject(level=self.level, visible=False), RglRoomPathD=path,
                           RglActive3745=True, RglBandChecked3745=True, RglRoomId3745=room,
                           RglRoomToken="run", RglNonce3745="run", RglBand3745=band, continued=False,
                           RglBase3745=6, RglDeckRows3745=[""] * 6 + ["run", "1", floor])


class FixedMimics(unittest.TestCase):
    def test_source_rows(self):
        def read(rel):
            return json.loads((ROOT.parent / rel).read_text(encoding="utf8"))
        grades = read("qa/grade-rows/grade-rows.json")["resources"]
        placements = read("framework/generation/spawner-grades.json")["placements"]
        # D exports 96 and 38, original hard reference at serialized offset 42.
        # Digests below are the independently checked cooked Elite packages.
        expected = {
            "BP_Roaster04On_C_4": ("Simple", "C2DBA87A56AFA34C93C5CDE329A285C360B3A028CD8683DE3FDFF9ABF4664526"),
            "BP_GameSpawner_C_62": ("MidLevel", "00BCCC6C87FA88FB22CE7D57F419DCCFA334AF742713F5A1E02446CC7D5CB227"),
        }
        for floor, _, room, _, marker, original in fixed_mimics(ROOT):
            style, digest = expected.pop(marker)
            self.assertIn(original, placements[floor.split(":")[0]][room]["layers"]["D"])
            self.assertEqual(grades[original + "_Elite"]["sha256"], digest)
            for suffix, tier in [("", "Common"), ("_Elite", "Elite")]:
                row, = grades[original + suffix]["rows"]
                self.assertEqual((row["monster"], row["grades"], row["loot"], row["rate"]),
                                 (f"Id_Monster_Mimic_Medium_{style}_{tier}", [], "Id_LootDropGroup_MimicMedium", 10000))
        self.assertFalse(expected)

    def test_only_bound_t3_points_change_and_all_paths_continue(self):
        f = MimicFixture()
        for spec in fixed_mimics(ROOT):
            for case in ("valid", "T1", "T2", "inactive", "unbound", "nonce", "band", "room",
                         "visible", "path", "level", "missing", "outer", "class", "name", "actorPath",
                         "missingAsset", "wrongAsset"):
                with self.subTest(room=spec[2], case=case):
                    f.setup_point(spec)
                    if case in ("T1", "T2"):
                        f.fields["RglDeckRows3745"][8] = spec[0].split(":")[0] + ("" if case == "T1" else ":T2")
                    elif case == "inactive": f.fields["RglActive3745"] = False
                    elif case == "unbound": f.fields["RglBandChecked3745"] = False
                    elif case == "nonce": f.fields["RglNonce3745"] = "old"
                    elif case == "band": f.fields["RglBand3745"] = "2021"
                    elif case == "room": f.fields["RglRoomId3745"] += "x"
                    elif case == "visible": f.fields["RglRoomD"].visible = True
                    elif case == "path": f.fields["RglRoomPathD"] += "x"
                    elif case == "level": f.level.path = "/Game/Other"
                    elif case == "missing": f.soft_objects.clear()
                    elif case == "outer": f.actor.outer = WorldObject()
                    elif case == "class": f.actor.cls += "x"
                    elif case == "name": f.actor.name += "x"
                    elif case == "actorPath": f.actor.path += "x"
                    elif case == "missingAsset": f.asset = None
                    elif case == "wrongAsset": f.asset.path += "x"
                    f.run("prepare")
                    self.assertTrue(f.fields["continued"])
                    self.assertEqual(f.loads, [DATA + spec[-1] + "_Elite." + spec[-1] + "_Elite"]
                                     if case in ("valid", "missingAsset", "wrongAsset") else [])
                    self.assertEqual(f.writes, [(f.actor, "SpawnerDataAsset", f.asset)] if case == "valid" else [])


if __name__ == "__main__":
    unittest.main()
