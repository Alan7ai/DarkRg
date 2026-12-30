"""Replay the authored modal graph without a real Slate viewport or input."""

from pathlib import Path
import sys
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/director")]
from graph_runtime import GraphRuntime, Node, as_bool
from ue_input import author_input, click_events, modal


class ModalGraph:
    """Adapt the input authoring API to the shared director graph recorder."""

    def __init__(self, manager, name):
        self.runtime = manager
        self.node = manager.graph(manager, name).entry
        self.editor = self
        self.branch = manager.branch
        self.join = manager.join
        self.wire = manager.wire
        self.after = manager.after
        self.value = manager.value

    def entry(self):
        return self.node, "then"

    def get(self, name, owner=None, target=None):
        if owner:
            return Node("member", {"field": name, "self": target}), name
        return self.runtime.get(name)

    def set(self, source, name, value=None):
        return self.runtime.store(source, name, value)

    def run(self, source, owner, method, /, **pins):
        return self.after(source, self.runtime.call(owner, method, **pins))

    def valid(self, obj):
        return self.value(author_input.SYSTEM, "IsValid", Object=obj)

    def same(self, a, b):
        return self.value(author_input.MATH, "EqualEqual_ObjectObject", A=a, B=b)

    def integer(self, a, b):
        return self.value(author_input.MATH, "EqualEqual_IntInt", A=a, B=b)

    def add_set_member_variable_node(self, name, owner):
        assert (name, owner) == ("bShowMouseCursor", modal.PC)
        return Node("SetMouseCursor")


class KeyResult(Node):
    def get_class(self):
        return Obj(get_name=lambda: "K2Node_FunctionResult")


class KeyGraph(ModalGraph):
    def __init__(self, manager, name):
        super().__init__(manager, name)
        self.graph = manager.graph(manager, name)
        self.result = self.add_return_node()

    def add_graph_input_parameter(self, name, kind):
        self.graph.add_graph_input_parameter(name, kind)

    def list_all_nodes(self):
        return [self.node, self.result]

    @staticmethod
    def add_return_node():
        return KeyResult("return")

    @staticmethod
    def pin(*args, **kwargs):
        # The replay starts with a bare override and has no generated links to remove.
        return Obj(break_pin_links=lambda: None)


class KeyRuntime(GraphRuntime):
    def __init__(self):
        super().__init__({})
        for field, kind in (("RglModalOpen", "bool"), ("ChoicesOpen", "bool"), ("ExtractAllowed", "bool"),
                            ("RglPanelCommand", "int"), ("RglPanelPage", "int")):
            self.declare(self, field, kind)
        for slot in range(1, 4):
            for field in ("Title", "RerollPanel", "RerollReady"):
                self.declare(self, field + str(slot), "object")
        self.set("ChoicesOpen", True)
        self.set("ExtractAllowed", True)
        reflected = Obj(BlueprintEditorLibrary=Obj(
            add_function_override=self.add_key_override, add_function_graph=self.add_graph,
            get_basic_type_by_name=lambda kind: kind))
        with patch.dict(sys.modules, unreal=reflected), patch.object(click_events, "Graph", KeyGraph), \
                patch.object(author_input, "Graph", KeyGraph):
            click_events.queue_commands(self)
            click_events.key_override(self, "manager")

    def add_key_override(self, manager, name):
        self.add_graph(manager, name)
        graph = self.graph(manager, name)
        graph.entry.get_class = lambda: Obj(get_name=lambda: "K2Node_FunctionEntry")
        graph.add_graph_input_parameter("InKeyEvent", "event")
        return True

    def press(self, key, *, repeat=False):
        self.reply = None
        self.run("OnPreviewKeyDown", InKeyEvent=Obj(key=key, repeat=repeat))
        return self.reply, self.state["RglPanelCommand"]

    def operation(self, node, frame):
        if node.name == "return":
            self.reply = self.read(node.inputs["ReturnValue"], frame)
            return {}
        if node.owner == click_events.LIB:
            assert node.name in ("Handled", "Unhandled")
            return {"ReturnValue": node.name}
        return super().operation(node, frame)

    def return_value(self, name, args):
        if name == "GetKey":
            return args["Input"].key
        if name == "InputEvent_IsRepeat":
            return args["Input"].repeat
        if name == "EqualEqual_KeyKey":
            return args["A"] == args["B"]
        return super().return_value(name, args)


class ModalRuntime(GraphRuntime):
    def __init__(self, *, cursor=False, in_viewport=True):
        super().__init__({})
        self.controller = self.player_controller("original", cursor)
        self.view = Obj(RglModalOpen=False, owner=self.controller, in_viewport=in_viewport, focus=None)
        for name, value in (("RglInputController", self.controller), ("RoundController3744", self.controller),
                            ("RglView3745", self.view), ("RglInputActor", None),
                            ("RglInputActive", True), ("RglInputCanExit", False),
                            ("RglExitArmed", False), ("RglInputCompact", True)):
            self.declare(self, name, "bool" if isinstance(value, bool) else "object")
            self.set(name, value)
        reflected = Obj(
            PlayerController=type(self.controller),
            BlueprintEditorLibrary=Obj(
                get_basic_type_by_name=lambda kind: kind, get_object_reference_type=lambda _: "object",
                add_member_variable=self.declare, add_function_graph=self.add_graph,
                generated_class=lambda obj: Obj(get_path_name=lambda: "manager" if obj is self else "view")),
            EditorAssetLibrary=Obj(load_asset=lambda _: self.view))
        with patch.dict(sys.modules, unreal=reflected), patch.object(modal, "Graph", ModalGraph), \
                patch.object(author_input, "Graph", ModalGraph):
            modal.declare(self)
            modal.build(self, Obj(get_path_name=lambda: "input"))

    @staticmethod
    def player_controller(name, cursor=False):
        return Obj(name=name, bShowMouseCursor=cursor, alive=True, local=True)

    def poll(self):
        self.run("RglPointerSync")

    def open(self):
        self.view.RglModalOpen = True
        self.poll()

    def operation(self, node, frame):
        if node.name == "SetMouseCursor" or node.owner in (modal.LIB, modal.WIDGET):
            args = {key: self.read(pin, frame) for key, pin in node.inputs.items()}
            if node.name == "SetMouseCursor":
                args["self"].bShowMouseCursor = as_bool(args["bShowMouseCursor"])
            elif node.name == "SetInputMode_UIOnlyEx":
                args["InWidgetToFocus"].focus = args["PlayerController"]
            elif node.name == "SetUserFocus":
                args["self"].focus = args["PlayerController"]
            elif node.name != "SetInputMode_GameOnly":
                view = args["self"]
                return {"ReturnValue": {
                    "IsInViewport": lambda: view.in_viewport,
                    "GetOwningPlayer": lambda: view.owner,
                    "HasUserFocus": lambda: view.focus is args["PlayerController"],
                }[node.name]()}
            self.effects.append((node.name, args))
            return {}
        return super().operation(node, frame)

    def return_value(self, name, args):
        if name == "IsValid":
            obj = args["Object"]
            return obj is not None and getattr(obj, "alive", True)
        if name == "IsLocalPlayerController":
            return args["self"].local
        return super().return_value(name, args)


class ModalInputTests(unittest.TestCase):
    def assert_ui_only(self, effect, runtime, controller):
        self.assertEqual(effect, ("SetInputMode_UIOnlyEx", {
            "PlayerController": controller, "InWidgetToFocus": runtime.view,
            "InMouseLockMode": "DoNotLock", "bFlushInput": "true"}))

    def assert_game_only_once(self, runtime, controller):
        releases = [args for method, args in runtime.effects if method == "SetInputMode_GameOnly"]
        self.assertEqual(releases, [{"PlayerController": controller, "bFlushInput": "true"}])

    def test_compact_and_outside_viewport_do_not_acquire(self):
        runtime = ModalRuntime(in_viewport=False)
        runtime.open()
        runtime.view.in_viewport = True
        runtime.view.RglModalOpen = False
        runtime.poll()
        self.assertEqual(runtime.effects, [])
        self.assertFalse(runtime.state["RglPointerOwned"])
        self.assertFalse(runtime.controller.bShowMouseCursor)

    def test_open_focus_repair_and_fold(self):
        runtime = ModalRuntime()
        runtime.open()
        runtime.poll()
        self.assert_ui_only(runtime.effects[0], runtime, runtime.controller)
        self.assertEqual([method for method, _ in runtime.effects], ["SetInputMode_UIOnlyEx", "SetMouseCursor"])
        self.assertTrue(runtime.controller.bShowMouseCursor)
        runtime.view.focus = None
        runtime.poll()
        runtime.poll()
        self.assertEqual(runtime.effects[2:], [
            ("SetUserFocus", {"self": runtime.view, "PlayerController": runtime.controller})])
        runtime.view.RglModalOpen = False
        runtime.poll()
        runtime.poll()
        self.assert_game_only_once(runtime, runtime.controller)
        self.assertFalse(runtime.controller.bShowMouseCursor)

    def test_explicit_end_releases_even_if_widget_still_open(self):
        runtime = ModalRuntime(cursor=True)
        runtime.open()
        runtime.set("RglInputActive", False)
        runtime.run("RglPointerRelease")
        runtime.poll()
        self.assert_game_only_once(runtime, runtime.controller)
        self.assertTrue(runtime.controller.bShowMouseCursor)
        self.assertIsNone(runtime.state["RglPointerController"])

    def test_replacement_releases_old_controller_before_acquiring_new(self):
        runtime = ModalRuntime()
        runtime.open()
        old = runtime.controller
        replacement = runtime.player_controller("replacement")
        runtime.controller = runtime.view.owner = replacement
        for field in ("RglInputController", "RoundController3744"):
            runtime.set(field, replacement)
        runtime.poll()
        runtime.poll()
        self.assert_game_only_once(runtime, old)
        self.assert_ui_only(runtime.effects[4], runtime, replacement)
        self.assertFalse(old.bShowMouseCursor)
        self.assertTrue(replacement.bShowMouseCursor)

    def test_restore_waits_for_a_late_local_controller(self):
        for pending in (None, Obj(name="remote", alive=True, local=False)):
            with self.subTest(pending=pending):
                runtime = ModalRuntime()
                runtime.open()
                runtime.controller.alive = False
                runtime.controller = pending
                runtime.set("RglInputActive", False)
                runtime.run("RglPointerRelease")
                runtime.poll()
                self.assertTrue(runtime.state["RglPointerOwned"])
                self.assertEqual(len(runtime.effects), 2)
                replacement = runtime.player_controller("late", cursor=True)
                runtime.controller = replacement
                # RglInputOpen calls RglInputClose before the restored prompt.
                runtime.run("RglPointerRelease")
                runtime.run("RglPointerRelease")
                self.assert_game_only_once(runtime, replacement)
                self.assertTrue(replacement.bShowMouseCursor)
                self.assertFalse(runtime.state["RglPointerOwned"])
                self.assertIsNone(runtime.state["RglPointerController"])

    def test_lost_controller_restores_input_without_touching_replacement_cursor(self):
        for original_alive in (True, False):
            with self.subTest(original_alive=original_alive):
                runtime = ModalRuntime()
                runtime.open()
                old = runtime.controller
                old.alive = original_alive
                runtime.controller = replacement = runtime.player_controller("replacement", cursor=True)
                runtime.set("RoundController3744", None)
                runtime.poll()
                runtime.poll()
                self.assert_game_only_once(runtime, old if original_alive else replacement)
                self.assertEqual(old.bShowMouseCursor, not original_alive)
                self.assertTrue(replacement.bShowMouseCursor)
                self.assertFalse(runtime.state["RglPointerOwned"])


class RestKeys(GraphRuntime):
    def __init__(self):
        from shop import rest
        super().__init__({})
        for field in ("RglRestContinue3745", "RglRestKeyUp3745", "DevExpanded3745",
                      "RglShopPanelOpen3745", "RglBoothPending3745"):
            self.declare(self, field, "bool")
        self.declare(self, "RoundController3744", "object")
        self.set("RoundController3744", Obj(bShowMouseCursor=False))
        self.add_graph(self, "RglRestInput3745")
        exec(rest.graph_source(), {"rgl_input": Obj(Graph=ModalGraph), "bp": self})

    def return_value(self, name, args):
        if name == "IsInputKeyDown":
            return args["Key"] in self.held
        if name == "GetInputKeyTimeDown":
            return self.held.get(args["Key"], 0)
        if name == "GreaterEqual_DoubleDouble":
            return float(args["A"]) >= float(args["B"])
        return super().return_value(name, args)

    def poll(self, **held):
        self.held = held
        self.run("RglRestInput3745")
        return self.state["RglRestContinue3745"]


class RestKeyTests(unittest.TestCase):
    def test_trade_and_developer_transitions_require_release_and_new_hold(self):
        for gate in ("DevExpanded3745", "RglShopPanelOpen3745", "RglBoothPending3745",
                     "Home", "bShowMouseCursor"):
            with self.subTest(gate=gate):
                runtime = RestKeys()
                self.assertFalse(runtime.poll(F1=2))
                self.assertFalse(runtime.poll(End=2, F2=2))
                self.assertFalse(runtime.poll(F1=0.29))
                if gate == "bShowMouseCursor":
                    runtime.state["RoundController3744"].bShowMouseCursor = True
                elif gate != "Home":
                    runtime.set(gate, True)
                self.assertFalse(runtime.poll(F1=1, **({"Home": 1} if gate == "Home" else {})))
                if gate == "bShowMouseCursor":
                    runtime.state["RoundController3744"].bShowMouseCursor = False
                elif gate != "Home":
                    runtime.set(gate, False)
                self.assertFalse(runtime.poll(F1=2))
                self.assertFalse(runtime.poll())
                self.assertTrue(runtime.poll(F1=0.30))
                self.assertFalse(runtime.poll(F1=2))


class ModalKeyTests(unittest.TestCase):
    def test_open_modal_queues_navigation_edges_and_consumes_key_repeat(self):
        runtime = KeyRuntime()
        runtime.set("RglModalOpen", True)
        for key, page, command in (("F1", 2, 6), ("F2", 2, 4), ("BackSpace", 3, 5)):
            with self.subTest(key=key):
                runtime.set("RglPanelPage", page)
                self.assertEqual(runtime.press(key), ("Handled", command))
                runtime.set("RglPanelCommand", 0)
                self.assertEqual(runtime.press(key, repeat=True), ("Handled", 0))

    def test_game_keys_are_consumed_only_while_the_modal_is_open(self):
        runtime = KeyRuntime()
        runtime.set("RglPanelPage", 2)
        for opened, reply in ((True, "Handled"), (False, "Unhandled")):
            runtime.set("RglModalOpen", opened)
            for key in ("One", "Two", "Three", "NumPadOne", "End", "F8", "F3", "F4",
                        "Left", "Right", "Up", "Down", "W", "A", "S", "D",
                        "SpaceBar", "LeftShift", "Escape", "Tab"):
                with self.subTest(key=key, opened=opened):
                    self.assertEqual(runtime.press(key), (reply, 0))

        for key in ("F1", "F2", "BackSpace"):
            with self.subTest(key=key):
                self.assertEqual(runtime.press(key), ("Unhandled", 0))
                self.assertEqual(runtime.press(key, repeat=True), ("Unhandled", 0))


if __name__ == "__main__":
    unittest.main()
