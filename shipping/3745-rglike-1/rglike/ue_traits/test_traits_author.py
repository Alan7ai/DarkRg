"""Offline checks of the generated Blueprint recipes and GAS wiring."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import traits_adapter as traits


class GraphRecorder:
    """Capture builder operations without invoking the Unreal editor."""

    def __init__(self):
        self.graph = None
        self.calls = []
        self.stores = []
        self.nodes = 0

    def next_node(self, action):
        self.nodes += 1
        return self.nodes, action

    def get_graph_editor_by_name(self, _bp, name):
        self.graph = name
        return SimpleNamespace(add_get_member_variable_node=lambda field, _owner: self.next_node(field))

    def call(self, owner, name, /, **inputs):
        node = self.next_node(name)
        self.calls.append((self.graph, node, owner, inputs))
        return node

    def store(self, flow, field, data):
        node = self.next_node(field)
        self.stores.append((self.graph, node, flow, field, data))
        return node, "then"

    def execute(self):
        helpers = SimpleNamespace(generated_class=lambda _: SimpleNamespace(get_path_name=lambda: "/Game/Fixture"))
        environment = {
            "L": helpers, "bp": None, "u": SimpleNamespace(BlueprintGraphEditor=self),
            "entry": lambda: (self.next_node("entry"), "then"),
            "get": lambda field: ("get", field),
            "call": self.call, "value": lambda *args, **kw: (self.call(*args, **kw), "ReturnValue"),
            "store": self.store, "after": lambda flow, node: (node, "then"),
            "wire": lambda _node, _name, _data: None,
            "branch": lambda flow, condition: ((self.next_node("branch"), "then"), (self.nodes, "else")),
            "join": lambda *flows: (self.next_node("join"), "then"),
            "valid": lambda obj: ("valid", obj), "equal": lambda a, b: ("equal", (a, b)),
            "foreach": lambda flow, rows: self.next_node("foreach"),
            "append": lambda flow, field, data: self.store(flow, field, data),
            "reset_ref": lambda flow, field: self.store(flow, field, None),
            "current_manager": lambda: ("target", "self"),
        }
        exec(compile(traits.graph_source(), "generated trait graph", "exec"), environment)


class TraitAuthorTests(unittest.TestCase):
    def test_catalog_matches_generated_claim_nodes_and_registered_tags(self):
        recorder = GraphRecorder()
        recorder.execute()
        recipes = traits.load_recipes()
        self.assertEqual(len(recipes), 10)
        grants = [inputs for _, (_, name), _, inputs in recorder.calls if name == "AddRglTraitEffect3745"]
        self.assertEqual(traits.gameplay_tags(), tuple(row[3] for row in recipes))
        self.assertEqual(len(grants), len(recipes))
        for grant, (_, attribute, path, tag, delta, _) in zip(grants, recipes):
            self.assertEqual(grant["AttributeName"], "DCAttributeSet." + attribute)
            self.assertEqual(grant["ClassPath"], path)
            self.assertEqual(grant["MagnitudeTag"], f'(TagName="{tag}")')
            self.assertEqual(grant["Magnitude"], delta)

    def test_new_claims_use_the_fourteen_stage_capacity(self):
        recorder = GraphRecorder()
        recorder.execute()
        calls = [(node, inputs) for graph, node, _, inputs in recorder.calls
                 if graph == "ApplyRglTraitClaim3745"]
        claim_count, = [node for node, inputs in calls if node[1] == "Array_Length"
                        and inputs["TargetArray"] == ("get", "RglTraitClaims3745")]
        cap, = [inputs["B"] for node, inputs in calls if node[1] == "Less_IntInt"
                and inputs["A"] == (claim_count, "ReturnValue")]
        self.assertEqual(cap, "14")

    def test_handle_flows_from_native_spec_to_record_and_selective_removal(self):
        recorder = GraphRecorder()
        recorder.execute()
        native = {node[1]: (node, inputs) for graph, node, _, inputs in recorder.calls
                  if graph == "AddRglTraitEffect3745"}
        spec, _ = native["MakeOutgoingSpec"]
        magnitude, magnitude_input = native["AssignTagSetByCallerMagnitude"]
        applied, applied_input = native["BP_ApplyGameplayEffectSpecToSelf"]
        self.assertEqual(magnitude_input["SpecHandle"], ("get", "RglTraitDraft3745"))
        self.assertTrue(any(graph == "AddRglTraitEffect3745" and field == "RglTraitDraft3745"
                            and data == (spec, "ReturnValue")
                            for graph, _, _, field, data in recorder.stores))
        self.assertEqual(applied_input["SpecHandle"], (magnitude, "ReturnValue"))
        self.assertEqual(native["GetActiveGameplayEffectStackCount"][1]["ActiveHandle"], (applied, "ReturnValue"))
        handle_writes = [data for graph, _, _, field, data in recorder.stores
                         if graph == "AddRglTraitEffect3745" and field == "RglTraitHandles3745"]
        self.assertEqual(handle_writes, [(applied, "ReturnValue")])
        removal = [inputs for graph, (_, name), _, inputs in recorder.calls
                   if graph == "RemoveRglTraitLayer3745" and name == "RemoveActiveGameplayEffect"]
        self.assertEqual(len(removal), 1)
        self.assertEqual(removal[0]["StacksToRemove"], "1")
        self.assertEqual(removal[0]["self"][1], "Component")
        self.assertEqual(removal[0]["Handle"][1], "Handle")
        cleanup = [inputs for graph, (_, name), _, inputs in recorder.calls
                   if graph == "ClearRglTraits3745" and name == "RemoveRglTraitLayer3745"]
        self.assertEqual(cleanup[0]["Component"], ("get", "RglTraitASC3745"))
        self.assertEqual(cleanup[0]["Handle"][1], "Array Element")

    def test_rejects_incorrect_tag_duplicate_id_and_untrusted_class(self):
        original = json.loads(traits.CATALOG.read_text(encoding="utf-8"))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "barbarian.json"
            for field, replacement in (
                ("id", original["traits"][1]["id"]),
                ("magnitudeTag", "Data.SetByCaller.Movement"),
                ("classPath", "/Game/Other/GE_Inf_PhysicalPower.GE_Inf_PhysicalPower_C"),
                ("delta", 0.0),
                ("maxPicks", 15),
            ):
                with self.subTest(field=field):
                    document = deepcopy(original)
                    card = document["traits"][0]
                    target = card if field in card else card["effect"]
                    target[field] = replacement
                    path.write_text(json.dumps(document), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        traits.load_recipes(path)


if __name__ == "__main__":
    unittest.main()
