"""Offline flow tests. Execute the real graph author against a one-holder fixture."""
from itertools import product
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lantern import _BODY, patch_lantern


def simulate(*, ready=True, ending=False, stage=0, present=True, actor_hidden=False,
             attached=False, burning=True, intensity=10, visible=False, hidden=True,
             mesh_visible=True, mesh_hidden=False, have_record=True, fx_count=1, fx_name="FXSystem"):
    actions = []
    current = {"PlanReady": ready, "EndingRound3744": ending,
               "IdentityRecord3744": have_record}
    editor = SimpleNamespace(add_get_member_variable_node=lambda field, owner: [field])

    def wire(node, pin, target):
        node.append(target)

    def truth(pin):
        if isinstance(pin, tuple):
            obj, name = pin
            if name == "LoopBody":
                return obj
            if name == "bHiddenInGame":
                return mesh_hidden if obj[1] == "mesh" else hidden
            if name == "Intensity":
                return intensity
        return pin

    def value(owner, name, **args):
        if name == "Array_Length": return fx_count
        if name == "EqualEqual_IntInt": return args["A"] == int(args["B"])
        if name == "GetObjectName": return fx_name
        if name == "EqualEqual_StrStr": return args["A"] == args["B"]
        if name == "GetComponentByClass":
            return "mesh" if "SkeletalMesh" in args["ComponentClass"] else "fx"
        if name == "Greater_DoubleDouble":
            return truth(args["A"]) > float(args["B"])
        if name == "IsVisible":
            return mesh_visible if args["self"] == "mesh" else visible
        if name == "BooleanOR":
            return args["A"] or args["B"]
        return {"GetPlayerPawn": True, "HasAuthority": True, "IsValidClass": True,
                "GetAttachParentActor": attached, "IsActive": burning,
                "EqualEqual_StrStr": True, "Less_IntInt": True,
                "Array_Contains": False}.get(name, name)

    def after(active, call):
        if active and call[0] != "GetAllActorsOfClass":
            actions.append(call)
        return active

    def foreach(active, array):
        return active and present

    env = dict(g="original", bp=None,
               u=SimpleNamespace(BlueprintGraphEditor=SimpleNamespace(get_graph_editor_by_name=lambda *_: editor)),
               entry=lambda: True, get=current.get, phase=lambda n: stage == n,
               valid=truth, external_hidden=lambda a: actor_hidden, value=value,
               plan_eq=lambda name, v: current.get(name) == v,
               wire=wire, call=lambda owner, name, **args: (name, args),
               branch=lambda flow, cond: (truth(flow) and bool(truth(cond)), truth(flow) and not truth(cond)),
               join=lambda *flows: any(flows), after=after, foreach=foreach,
               append=lambda flow, *_: flow, identity_record=lambda flow, *_: flow,
               identity_common=lambda: (), current_manager=lambda: None, hallway_text=lambda *_: "")
    exec(_BODY, env)
    assert env["g"] == "original"
    for _, kwargs in actions:
        assert kwargs["self"][1] == "Array Element"
        assert kwargs["bPropagateToChildren"] == "false"
    return [name for name, _ in actions]


class Lantern(unittest.TestCase):
    def test_masks(self):
        for burning, intensity, hidden, visible, have_record in product(
                [True, False], [0, 1], [True, False], [True, False], [True, False]):
            expected = []
            if burning and intensity > 0:
                if hidden:
                    expected.append("SetHiddenInGame")
                if not visible:
                    expected.append("SetVisibility")
            self.assertEqual(simulate(burning=burning, intensity=intensity, hidden=hidden,
                                      visible=visible, have_record=have_record), expected)

    def test_cosmetic_fx(self):
        self.assertEqual(simulate(fx_count=2, fx_name="FXS_DemonLantern_Feature"), [])
        self.assertEqual(simulate(fx_count=2, fx_name="FXSystem", burning=False), [])
        for count, name in ((2,"FXSystem"),(1,"ParticleSystemComponent_0")):
            self.assertEqual(simulate(fx_count=count, fx_name=name), ["SetHiddenInGame","SetVisibility"])

    def test_pickup_and_travel(self):
        for skip in (dict(ready=False), dict(ending=True), dict(stage=3), dict(present=False),
                     dict(actor_hidden=True), dict(attached=True), dict(mesh_visible=False),
                     dict(mesh_hidden=True)):
            self.assertEqual(simulate(**skip), [], skip)
        self.assertEqual(simulate(stage=6), ["SetHiddenInGame", "SetVisibility"])

    def test_both_managers(self):
        root = next(p for p in Path(__file__).resolve().parents if (p / "candidates").is_dir())
        for name in ("3745", "3745-rglike-1"):
            manager = root / "candidates" / name / "research/lower-floor-3744/Saved/Package3744/room_graph_3745_ordinary.py"
            source = manager.read_text(encoding="utf-8-sig")
            if "CheckGroundLanterns3745" not in source:
                source = patch_lantern(source)
            self.assertEqual(source.count(_BODY), 1)
            with self.assertRaises(ValueError):
                patch_lantern(source)


if __name__ == "__main__":
    unittest.main()
