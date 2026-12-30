"""Replay the generated courier panel decisions with fake CommonUI and journal calls.

Run with Python -B. No editor, client, save files or database are required.
Each probe starts after the player-owned page and receiver have been selected.
This checks control flow, not native allocation, widget rendering or audio.
"""
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework/ue"))
from room_adapter import generate


def panel_code():
    source = generate()
    start = source.index('get_graph_editor_by_name(bp, "FindNativeCourierPanel")')
    end = source.index('get_graph_editor_by_name(bp, "CloseNativeCourierPanel")', start)
    selection = 'candidate, _ = branch(candidate, valid(value(widget_api, "GetParent", self=candidate_receiver)))'
    start = source.index(selection, start, end) + len(selection)
    finish = 'visit_panel_log(source,"mounted")'
    end = source.index(finish, start, end) + len(finish)
    return compile(source[start:end], "FindNativeCourierPanel", "exec")


class Panel:
    """Interpret the selected graph fragment in execution order for one F request."""
    def __init__(self, box="old", visit=2, first="old", verified=None, tab=False):
        self.fields = dict(VisitPanelPending3744=True, NativeCourierOpenUntil=2,
                           Deadline=30, CourierTarget="npc", CourierJournal="journal",
                           CourierJournalOpeningVerified=verified is not None, CourierJournalPreviousLength=0,
                           CourierJournalStoredBox=verified, FirstCourierBox=first,
                           CourierJournalPairChanged=False)
        self.phase = 2 if visit == 1 else 14
        self.time = 1
        self.box = box
        self.visible = {"page": tab, "pane": False}
        self.active = tab
        self.actions = []
        self.events = ["room-arrive"]
        self.save = True
        self.render = True
        self.on_activate = lambda: None
        self.captured = []

    def get_path_name(self):
        return "fixture"

    def generated_class(self, _):
        return self

    def add_get_member_variable_node(self, name, _):
        return name

    def read(self, ref):
        # Re-evaluate the live inventory pin after CommonUI activation.
        return self.box if ref == ("Inventory", "Inventory") else ref

    def value(self, api, name, /, **params):
        if name == "IsVisible":
            return self.visible[params["self"]]
        if name == "IsRendered":
            return self.render and self.visible[params["self"]]
        if name == "Array_Length" and params["TargetArray"] == ("Events", "Events"):
            return len(self.events)
        if name == "BooleanOR":
            return params["A"] or params["B"]
        if name == "Less_DoubleDouble":
            return params["A"] < params["B"]
        if name in ("Greater_DoubleDouble", "Greater_IntInt"):
            return params["A"] > params["B"]
        raise AssertionError((api, name, params))

    def store(self, flow, key, value):
        if flow:
            self.fields[key] = {"0": 0, "false": False, "true": True}.get(value, value)
        return flow

    def show(self, flow, widget, visibility):
        if flow:
            self.visible[widget] = visibility != "Collapsed"
            if widget == "pane" and self.visible[widget]:
                if self.events[-1] != "room-open":
                    raise AssertionError("Receiver exposed before a durable open")
                self.actions.append("expose")
        return flow

    def after(self, flow, node):
        if not flow:
            return False
        name, args = node
        if name == "SetObjectPropertyByName":
            self.fields[args["PropertyName"]] = args["Value"]
        elif name == "ActivateWidget":
            self.active = True
            self.actions.append("activate")
            self.on_activate()
        elif name == "DeactivateWidget":
            self.active = False
            self.actions.append("deactivate")
        elif name == "RecordCourierJournal":
            self.fields["CourierJournalNativeActor"] = args["OpenedCourier"]
            self.fields["CourierJournalPreviousLength"] = len(self.events)
            self.actions.append("save")
            if self.save:
                self.events.append(args["Stage"])
        elif name == "CaptureCourierJournalInventories":
            self.captured.append(self.box)
        elif name not in ("ForceLayoutPrepass", "BindCourierClock"):
            raise AssertionError((name, args))
        return True

    def probe(self, code, count=113):
        # The observed worst burst was 112 attempts. Re-enter even after a
        # failure to exercise the guard for multiple candidates in one tick.
        env = dict(g=self, L=self, bp=self, raw_class=self, record_class=self,
                   native_panel_owner="manager", widget_api="widget", activatable="common",
                   candidate_page="page", candidate_pane="pane", candidate_receiver="receiver",
                   get=self.fields.get, store=self.store, panel_show=self.show, after=self.after,
                   value=self.value, native_page_active=lambda page: self.active,
                   current_manager=lambda: "manager", now=lambda: self.time,
                   native_panel_time=lambda: self.time, phase=lambda n: self.phase == n,
                   reset_ref=lambda flow, name: self.store(flow, name, None),
                   call=lambda api, name, **args: (name, args), wire=lambda *args: None,
                   valid=lambda ref: self.read(ref) is not None,
                   equal=lambda a, b: self.read(a) == self.read(b),
                   branch=lambda flow, test: (flow and test, flow and not test),
                   join=lambda *flows: any(flows), visit_panel_log=lambda flow, stage: flow)
        for _ in range(count):
            env["candidate"] = True
            exec(code, env)


class PanelActivation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = panel_code()

    def unopened(self, panel):
        self.assertEqual(panel.events, ["room-arrive"])
        self.assertFalse(panel.visible["pane"])
        self.assertFalse(panel.captured)
        self.assertNotIn("expose", panel.actions)
        self.assertIsNone(panel.fields.get("VisitReceiverProbe3744"))

    def opened(self, panel, expected):
        self.assertEqual(panel.actions, ["activate", "save", "expose"])
        self.assertEqual(panel.events, ["room-arrive", "room-open"])
        self.assertEqual(panel.captured, [expected])
        self.assertTrue(panel.active and all(panel.visible.values()))
        self.assertTrue(panel.fields["NativeCourierSessionActive"])
        self.assertFalse(panel.fields["VisitPanelPending3744"])

    def test_prior_box_waits_silently_then_late_binding_opens_once(self):
        panel = Panel()
        panel.probe(self.code)
        self.unopened(panel)
        self.assertEqual(panel.actions, [])
        self.assertEqual(panel.fields["VisitPanelStage3744"], "prior-visit-inventory")
        panel.time, panel.box = 1.9, "second"
        panel.probe(self.code)
        self.opened(panel, "second")
        self.assertEqual(panel.fields["FirstCourierBox"], "old")

    def test_first_activation_can_initialize_a_blank_receiver(self):
        for visit in (1, 2):
            with self.subTest(visit=visit):
                panel = Panel(box=None, visit=visit, first=None)
                panel.on_activate = lambda: setattr(panel, "box", "created")
                panel.probe(self.code)
                self.opened(panel, "created")

    def test_reopen_requires_the_same_box_on_both_visits(self):
        for visit, first, saved in ((1, "old", "old"), (2, "old", "second")):
            with self.subTest(visit=visit):
                panel = Panel(box="foreign", visit=visit, first=first, verified=saved)
                panel.probe(self.code)
                self.unopened(panel)
                self.assertEqual(panel.actions, [])
                self.assertEqual(panel.fields["VisitPanelStage3744"], "reopen-inventory-changed")
                panel.box = saved
                panel.probe(self.code)
                self.opened(panel, saved)

    def test_no_receiver_inventory_or_conflicting_pair(self):
        for panel in (Panel(box=None), Panel(box="second")):
            panel.fields["CourierJournalPairChanged"] = panel.box is not None
            panel.probe(self.code)
            self.unopened(panel)
            self.assertEqual(panel.actions, [])

    def test_activation_rechecks_inventory_and_rolls_back_once(self):
        panel = Panel(box="second")
        panel.on_activate = lambda: setattr(panel, "box", "old")
        panel.probe(self.code)
        self.unopened(panel)
        self.assertEqual(panel.actions, ["activate", "deactivate"])
        self.assertFalse(panel.visible["page"] or panel.active)

    def test_save_failure_never_exposes_grid_or_closes_existing_tab(self):
        for tab in (False, True):
            with self.subTest(tab=tab):
                panel = Panel(box="second", tab=tab)
                panel.save = False
                panel.probe(self.code)
                self.unopened(panel)
                self.assertEqual(panel.actions, ["save"] if tab else ["activate", "save", "deactivate"])
                self.assertEqual((panel.active, panel.visible["page"]), (tab, tab))

    def test_expired_request_or_room_cannot_open(self):
        for field in ("NativeCourierOpenUntil", "Deadline"):
            with self.subTest(expired=field):
                panel = Panel(box="second")
                panel.fields[field] = panel.time
                panel.probe(self.code)
                self.unopened(panel)
                self.assertEqual(panel.actions, [])

    def test_deadline_during_activation_closes_once(self):
        panel = Panel(box="second")
        panel.on_activate = lambda: setattr(panel, "time", panel.fields["Deadline"])
        panel.probe(self.code)
        self.unopened(panel)
        self.assertEqual(panel.actions, ["activate", "deactivate"])

    def test_render_failure_does_not_repeat_open_or_capture(self):
        panel = Panel(box="second")
        panel.render = False
        panel.probe(self.code)
        self.assertEqual(panel.actions, ["activate", "save", "expose", "deactivate"])
        self.assertFalse(panel.visible["pane"] or panel.active or panel.captured)
        self.assertEqual(panel.events, ["room-arrive", "room-open"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
