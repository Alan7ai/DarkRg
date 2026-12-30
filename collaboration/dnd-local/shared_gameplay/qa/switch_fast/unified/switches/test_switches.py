"""Offline regression for every authored trigger. Run with python -B test_switches.py."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
RGL = next(p for p in HERE.parents if (p / "candidates/3745-rglike-1/rglike").exists()) / "candidates/3745-rglike-1/rglike"
sys.path.insert(0, str(HERE))
import rgl_secret_adapter as shared
sys.path.append(str(HERE.parent / "ue_secrets"))
sys.path.append(str(RGL / "ue_rooms"))
from test_native_links import MechanismFixture, NativeLinksTest

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

ROOMS = {r["id"]: r for f in read(HERE / "modules.json")["floors"].values() for r in f["normal"] + f["boss"]}
WATCH = shared.watcher_rules()
LINKS = shared.binding_rows()


def exercise(case, fields, test):
    layer, marker, cls, root, source_asset, linker, name, _, _, sequence, mode, receiver, query, *parent = fields
    if parent[0] != "-":
        group = case.place(*parent, layer=layer)
        group.root.parent = case.placed[linker].root
        case.place(marker, cls, root, layer=layer).root.parent = group.root
    sender = case.placed[marker]
    if cls == "BP_GameSpawner_C":
        sender = case.spawn(marker, "trigger-live", source_asset.split(".")[-1], layer=layer)
        sender.cls = source_asset
    target = case.placed[name]
    if receiver != "-":
        target = case.spawn(name, "door-live", receiver.split(".")[-1], layer=layer)
        target.cls = receiver
    case.sequence_asset.path = sequence
    target.tags = {"State.Interactable.Close"}
    sender.tags = {"State.Interactable.Deactivated"}
    # Exercise the generated common graph directly. Room selection and
    # polling have separate coverage in NativeLinksTest.
    case.fields.update(RglRoomState=6, RglRoomStillLive=True)
    for stream in case.rooms.values():
        stream.visible = True
    for suffix in ("Seen", "Due", "Direction", "ActorPath"):
        case.fields["RglSecret" + suffix] = [0]
    def poll(at):
        case.time = at
        case.run("RglPollSecretRule", Actors=case.actors, RoomLevel=case.rooms[layer].level, Rule=fields, Index=0)
    poll(0)
    test.assertEqual(case.events, [])
    sender.tags = {"State.Interactable.Activated"}
    poll(0.25)
    test.assertEqual(case.events, [])
    poll(1.0)
    poll(1.25)
    expected = ['(TagName="Ability.Props.Open")' if sequence == "-" else "Play"]
    test.assertEqual(case.events, expected)
    target.tags = {"State.Interactable.Open"}
    case.player.frame = 2.0
    case.player.playing = False
    case.player.paused = query == "resume-at-opposite-end"
    sender.tags = {"State.Interactable.Deactivated"}
    poll(1.5)
    poll(2.25)
    if mode == "reversible":
        expected.append('(TagName="Ability.Props.Close")' if sequence == "-" else "PlayReverse")
    test.assertEqual(case.events, expected)


class AllModules(unittest.TestCase):
    def test_catalog(self):
        audited = read(RGL / "logs/secret-audit/report.json")
        self.assertEqual(set(ROOMS), {r["id"] for r in audited})
        self.assertEqual(len(ROOMS), 40)
        for r in audited:
            self.assertEqual({row["layer"]: row["sha256"] for row in r["layers"]},
                             {k: ROOMS[r["id"]]["layerSha256"][k] for k in "ADS"})
        self.assertEqual(len(WATCH), 23)
        self.assertEqual(sum(map(len, LINKS.values())), 121)
        self.assertEqual(sum(map(len, WATCH.values())), 87)

    def test_every_attachment_and_trigger(self):
        for module, room in ROOMS.items():
            paths = tuple(room["layers"][k] for k in "ADS")
            for layer in "AD":
                entries = LINKS.get((paths[1], layer, room["layers"][layer]), [])
                if not entries:
                    continue
                with self.subTest(module=module, layer=layer):
                    case = MechanismFixture(module)
                    case.fields["RglRoomWaiting" + layer] = True
                    for row in entries:
                        case.placed[row.split("|")[0]].root.parent = None
                    case.run("RglRestoreNativeRoomLinks", Layer=layer, Stream=case.rooms[layer])
                    self.assertEqual(len(case.attached), len(entries))
                    for row in entries:
                        child, _, _, linker, *_ = row.split("|")
                        self.assertIs(case.placed[child].root.parent, case.placed[linker].root)
            for row in WATCH.get(paths, []):
                with self.subTest(module=module, rule=row):
                    exercise(MechanismFixture(module), row.split("|"), self)


if __name__ == "__main__":
    unittest.main()
