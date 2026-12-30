"""Replay the emitted Roguelike administrator graphs without starting Unreal."""

from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as Object
import unittest
from unittest.mock import patch

from dev_tools import install_rgl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rglike/tests/director"))
from graph_runtime import GraphRuntime, Node, as_bool


class DevRuntime(GraphRuntime):
    ACTIONS = {"IA_DNDDevF13745": "F1", "IA_DNDRglDevF23745": "F2"}

    def __init__(self, available=True):
        super().__init__({})
        # Fatal application is tested separately in a GAS world. Here record
        # the manager calls so shortcut tests can verify their timing.
        self.callbacks.update(RglSyncFatal3745=lambda: None, RglClearFatal3745=lambda: None)
        self.overlay = Object(in_viewport=True, visibility="HitTestInvisible")
        self.view = Object(in_viewport=True, RglModalOpen=False)
        self.input = object()
        self.mappings = set()
        self.events = {}
        self.home = False
        self.count = 0
        for kind, names in (
            ("object", "DevPanel3745 DevInput3745 DevOwner3745 DevReleaseTarget3745 DevAbility3745 "
                       "RoundPawn3744 RoundController3744 RglView3745"),
            ("int", "DevCountBefore3745 RglPhase3745"),
            ("bool", "DevExpanded3745 DevProtected3745 DevHomeHeld3745 DevF1Held3745 DevF1Queued3745 "
                     "EndingRound3744 RglDevFatal3745 RglDevF2Queued3745 RglDevModalSuppressed3745 "
                     "RglActive3745 PlanReady RglFaulted3745 AbandonStairAccepted3745 RglPointerOwned"),
        ):
            for field in names.split():
                self.declare(self.manager, field, kind)
        for proc in ("CaptureDevF13745", "ReleaseDevF13745", "SetDevImmunity3745",
                     "PollDevTools3745", "ProcessDevKeys3745", "RefreshDevTools3745",
                     "StopDevTools3745", "CaptureRglDevF23745", "ReleaseRglDevF23745",
                     "ResetRglDevFatal3745", "SuppressRglDevKeys3745", "ResumeRglDevKeys3745",
                     "SyncRglDevKeys3745", "EventGraph"):
            self.add_graph(self.manager, proc)
        for proc, args in (("SetDevImmunity3745", {"Subject": "object", "Enabled": "bool"}),
                           ("ProcessDevKeys3745", {"HomeDown": "bool", "F1Down": "bool"})):
            self.graphs[proc].parameters.update(args)
        action_graph = self.graphs["EventGraph"]
        action_graph.list_available_nodes = lambda _: [f"EnhancedActionEvents|{key}" for key in self.ACTIONS]
        action_graph.create_node_from_name = self.action_node

        self.env["u"].load_asset = lambda path: Object(get_path_name=lambda: path)
        self.env["u"].Vector2D = lambda: None
        self.env["rgl_dev_widget_class"] = Object(get_path_name=lambda: "rgl_dev")
        self.env["dev_lookup_node"] = Node("GetEnhancedInputLocalPlayerSubsystem")
        self.state.update(DevPanel3745=self.overlay, RglView3745=self.view,
                          RoundPawn3744=self.player, RoundController3744=self.controller,
                          RglActive3745=True, PlanReady=True, RglPhase3745=4)

        asset_module = ModuleType("dev_widget")
        asset_module.ACTION_NAME = "IA_DNDDevF13745"
        asset_module.CONTEXT_NAME = "F1"
        asset_module.INPUT_FOLDER = "/dev"
        asset_module.RGL_INPUT_ACTION = "IA_DNDRglDevF23745"
        asset_module.RGL_INPUT_CONTEXT = "F2"
        original = (Path(__file__).with_name("dev_graph.py")).read_text(encoding="utf-8")
        manager_source = '    "DevPanel3745": L.get_object_reference_type(dev_widget_class),\n'
        manager_source += 'dev_keys=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ProcessDevKeys3745")\n'
        source = install_rgl(manager_source + original, fatal_available=available)
        body = source[source.index("# Inlined into the local manager"):]
        with patch.dict(sys.modules, {"dev_widget": asset_module}):
            exec(compile(body, "dev_rgl_graph", "exec"), self.env)

    def action_node(self, identifier, *_):
        key = self.ACTIONS[identifier.split("|")[-1]]
        self.events[key] = Node(identifier)
        return self.events[key]

    def operation(self, node, frame):
        name = node.name
        if name in {"EnableInput", "DisableInput", "PrintString"}:
            return {}
        args = {key: self.read(value, frame) for key, value in node.inputs.items()}
        if name == "GetEnhancedInputLocalPlayerSubsystem":
            return {"ReturnValue": self.input}
        if name in {"AddMappingContext", "RemoveMappingContext", "HasMappingContext"}:
            assert args["self"] is self.input
            context = args["MappingContext"].rsplit("/", 1)[-1]
            if name == "HasMappingContext":
                return {"ReturnValue": context in self.mappings}
            assert "bIgnoreAllPressedKeysUntilRelease=True" in args["Options"]
            action = self.mappings.add if name == "AddMappingContext" else self.mappings.discard
            action(context)
            return {}
        if name == "IsInputKeyDown":
            assert args["Key"] == "Home"
            return {"ReturnValue": self.home}
        if name == "IsInViewport":
            return {"ReturnValue": args["self"].in_viewport}
        if name == "SetVisibility":
            args["self"].visibility = args["InVisibility"]
            return {}
        if name == "RefreshTools":
            self.effects.append((name, args))
            return {}
        if name == "RemoveFromParent":
            args["self"].in_viewport = False
            return {}
        if name == "GetAbilitySystemComponent":
            return {"ReturnValue": self.player if args["Actor"] is self.player else None}
        if name == "GetGameplayTagCount":
            return {"ReturnValue": self.count}
        if name == "MakeGameplayTagContainerFromTag":
            return {"ReturnValue": args["SingleTag"]}
        if name in {"AddLooseGameplayTags", "RemoveLooseGameplayTags"}:
            assert args["Actor"] is self.player
            self.count += 1 if name == "AddLooseGameplayTags" else -1
            return {"ReturnValue": True}
        if name == "Not_PreBool":
            return {"ReturnValue": not as_bool(args["A"])}
        return super().operation(node, frame)

    def press(self, key):
        if key not in self.mappings:
            return False
        self.walk(self.events[key], "Started", {})
        return True

    def home_press(self):
        self.home = True
        self.run("PollDevTools3745")
        self.home = False
        self.run("PollDevTools3745")

    def poll(self):
        self.run("PollDevTools3745")


class DevKeysTest(unittest.TestCase):
    def test_enabled_action_requires_expanded_overlay_and_survives_closing(self):
        dev = DevRuntime()
        self.assertFalse(dev.press("F2"))
        dev.home_press()
        self.assertEqual(dev.mappings, {"F1", "F2"})
        self.assertTrue(dev.press("F2"))
        dev.poll()
        self.assertTrue(dev.state["RglDevFatal3745"])
        for _ in range(50):
            dev.poll()
        self.assertTrue(dev.state["RglDevFatal3745"])
        self.assertTrue(dev.press("F1"))
        dev.poll()
        self.assertTrue(dev.state["DevProtected3745"])
        dev.home_press()
        self.assertFalse(dev.mappings)
        self.assertFalse(dev.press("F2"))
        self.assertTrue(dev.state["RglDevFatal3745"])
        self.assertEqual(dev.count, 1)
        dev.home_press()
        self.assertTrue(dev.press("F2"))
        dev.poll()
        self.assertFalse(dev.state["RglDevFatal3745"])
        self.assertTrue(dev.state["DevProtected3745"])

    def test_disabled_feature_preserves_f1_and_has_no_f2_binding(self):
        dev = DevRuntime(available=False)
        dev.home_press()
        self.assertEqual(dev.mappings, {"F1"})
        self.assertNotIn("F2", dev.events)
        self.assertFalse(dev.press("F2"))
        dev.state["RglDevF2Queued3745"] = True
        dev.poll()
        self.assertFalse(dev.state["RglDevFatal3745"])
        self.assertEqual(dev.effects[-1][1]["FatalAvailable"], "false")
        self.assertTrue(dev.press("F1"))
        dev.poll()
        self.assertEqual(dev.count, 1)

    def test_modal_disarms_both_keys_and_discards_old_edges(self):
        dev = DevRuntime()
        dev.home_press()
        dev.press("F1")
        dev.press("F2")
        dev.view.RglModalOpen = True
        dev.home = True
        for _ in range(3):
            dev.run("SyncRglDevKeys3745")
        self.assertFalse(dev.mappings)
        self.assertEqual(dev.overlay.visibility, "Collapsed")
        self.assertFalse(dev.state["RglDevFatal3745"])
        self.assertFalse(dev.state["RglDevF2Queued3745"])
        self.assertFalse(dev.state["DevF1Queued3745"])
        self.assertEqual(dev.count, 0)

        dev.view.RglModalOpen = False
        dev.state["RglPointerOwned"] = True
        dev.poll()
        self.assertFalse(dev.mappings)
        dev.state["RglPointerOwned"] = False
        dev.run("SyncRglDevKeys3745")
        dev.poll()
        self.assertTrue(dev.state["DevExpanded3745"])
        self.assertEqual(dev.mappings, {"F1", "F2"})
        self.assertEqual(dev.overlay.visibility, "HitTestInvisible")
        self.assertFalse(dev.state["RglDevFatal3745"])

    def test_round_only_and_terminal_reset(self):
        for field, value in (("RglActive3745", False), ("PlanReady", False),
                             ("RglFaulted3745", True), ("AbandonStairAccepted3745", True),
                             ("RglPhase3745", 8)):
            with self.subTest(field=field):
                dev = DevRuntime()
                dev.state[field] = value
                dev.home_press()
                self.assertFalse(dev.press("F2"))
        dev = DevRuntime()
        dev.home_press()
        dev.press("F2")
        dev.poll()
        self.assertTrue(dev.state["RglDevFatal3745"])
        dev.press("F2")
        dev.run("ResetRglDevFatal3745")
        dev.state["RglPhase3745"] = 8
        dev.poll()
        self.assertFalse(dev.state["RglDevFatal3745"])
        self.assertFalse(dev.state["RglDevF2Queued3745"])
        self.assertEqual(dev.mappings, {"F1"})
        dev.run("StopDevTools3745")
        self.assertFalse(dev.mappings)
        self.assertFalse(DevRuntime().state["RglDevFatal3745"])


if __name__ == "__main__":
    unittest.main()
