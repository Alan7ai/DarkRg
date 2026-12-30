"""Verify the assembled RGL guard and its unchanged native room-group dispatch."""

import sys
import unittest

from test_room_transfer import CATALOG, RGL, Transfer
from test_room_capture import Graph, WorldObject


sys.path[:0] = [str(RGL / "ue"), str(RGL.parent / "framework" / "ue")]
from assemble import BASE, compose
from inferno_population import CATALOG as ORDINARY_GROUPS


AUTHOR_START = "def build_inferno_population():\n"
CHOOSE_START = '    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ChooseInfernoGroup3745")\n'
AUTHOR_END = "\n\nbuild_inferno_population()\n"


def author_parts(source):
    start = source.index(AUTHOR_START)
    choose = source.index(CHOOSE_START, start)
    end = source.index(AUTHOR_END, choose)
    return source[start:choose], source[choose:end]


def population_events(transfer):
    return [event[1:] for event in transfer.events if event[0] == "group"]


class PopulationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = compose()
        cls.filter_source, cls.chooser_source = author_parts(cls.source)

    def transfer(self, stage, room):
        fixture = Transfer()
        helper = fixture.scope
        fixture.graphs["FilterInfernoGroups3745"] = Graph()
        helper.update(
            crypt_bool=lambda name, **args: helper["value"]("KismetMathLibrary", name, **args),
            hallway_text=lambda _, obj: helper["value"]("KismetSystemLibrary", "GetPathName", Object=obj),
            journal_join_text=lambda a, b: helper["value"]("KismetStringLibrary", "Concat_StrStr", A=a, B=b),
        )
        exec(compile(self.filter_source + "\nbuild_inferno_population()\n", "filter-inferno", "exec"), helper)
        fixture.request(stage, room)
        fixture.step()
        for stream in tuple(fixture.streams):
            fixture.unload(stream)
        fixture.step()
        current = fixture.registered_rooms[stage]
        for stream in current.values():
            fixture.stream_event(stream)
        self.assertFalse(current["D"].visible)
        return fixture, current

    def test_only_six_current_inferno_rooms_use_the_existing_nine_groups(self):
        scoped_rooms = 0
        applied_groups = 0
        tested_rooms = 0
        for floor, (floor_name, pool) in enumerate(CATALOG.items()):
            for kind in ("normal", "boss"):
                for room in pool[kind]:
                    with self.subTest(room=room["id"]):
                        stage = floor * 5 + (5 if kind == "boss" else 1)
                        fixture, current = self.transfer(stage, room)
                        for _ in range(4):
                            fixture.step()
                            if current["D"].want_visible:
                                break
                            for layer in ("A", "S"):
                                fixture.stream_event(current[layer])
                        expected = ORDINARY_GROUPS.get(room["layers"]["D"], ()) if floor_name == "inferno" else ()
                        self.assertEqual(tuple(population_events(fixture)), expected)
                        self.assertFalse(current["D"].visible)
                        self.assertTrue(current["D"].want_visible)
                        self.assertFalse(fixture.fields["RglRoomWaitingD"])
                        fixture.step()  # no repeat while still waiting for the D visibility event
                        self.assertEqual(tuple(population_events(fixture)), expected)
                        scoped_rooms += bool(expected)
                        applied_groups += len(expected)
                        tested_rooms += 1
        self.assertEqual((tested_rooms, scoped_rooms, applied_groups), (40, 6, 9))

    def test_filter_rejects_other_stage_phase_identity_and_layer_instances(self):
        room = next(row for row in CATALOG["inferno"]["normal"] if row["id"].endswith("Bloodyfalls"))
        fixture, current = self.transfer(11, room)
        path = room["layers"]["D"]

        def invoke(stream=None, request_path=path):
            fixture.events.clear()
            fixture.run("FilterInfernoGroups3745", Stream=stream or current["D"], Path=request_path)
            return population_events(fixture)

        self.assertEqual(tuple(invoke()), ORDINARY_GROUPS[path])
        for field, rejected in (
            ("PlanReady", False), ("RglActive3745", False), ("RglStage3745", 10), ("RglStage3745", 16),
            ("RglPhase3745", 4), ("RglRoomState", 5), ("RglRoomWaitingD", False), ("RglRoomClosing", True),
            ("RglCombatActive", False), ("RglRoomToken", ""), ("RglNonce3745", "other"),
            ("RglCombatToken", "other"), ("RglRoomPathD", "other"), ("RglCombatRoomPath", "other"),
            ("RglRoomD", current["A"]), ("RglCombatStream", current["S"]),
        ):
            with self.subTest(field=field, rejected=rejected):
                original = fixture.fields[field]
                fixture.fields[field] = rejected
                self.assertEqual(invoke(), [])
                fixture.fields[field] = original
        self.assertEqual(invoke(request_path=CATALOG["crypt"]["boss"][0]["layers"]["D"]), [])
        self.assertEqual(invoke(stream=WorldObject(current["D"].name, level=current["D"].level, visible=False)), [])

        for layer in current.values():
            with self.subTest(layer=layer.layer):
                fixture.streams.remove(layer)
                self.assertEqual(invoke(), [])
                fixture.streams.append(layer)
                layer.retiring = True
                self.assertEqual(invoke(), [])
                layer.retiring = False
                layer.loaded = False
                self.assertEqual(invoke(), [])
                layer.loaded = True
                layer.visible = not layer.visible
                self.assertEqual(invoke(), [])
                layer.visible = not layer.visible
        unrelated = "/Game/Unrelated_LevelInstance_1"
        current["D"].level.path = unrelated
        self.assertEqual(invoke(), [])

    def test_native_chooser_and_ordinary_filter_guard_are_preserved(self):
        baseline = BASE.read_text(encoding="utf-8")
        original_filter, original_chooser = author_parts(baseline)
        self.assertIn('branch(entry(), get("InfernoActive3745"))', original_filter)
        self.assertIn('branch(entry(), get("RglActive3745"))', self.filter_source)
        self.assertEqual(original_chooser, self.chooser_source)
        self.assertEqual(original_filter[original_filter.index("    for package, groups in "):],
                         self.filter_source[self.filter_source.index("    for package, groups in "):])
        self.assertNotIn("RglRoomWaitForLayers", self.filter_source + self.chooser_source)


if __name__ == "__main__":
    unittest.main()
