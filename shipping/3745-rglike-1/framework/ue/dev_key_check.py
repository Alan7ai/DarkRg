"""Run the developer keyboard state machine on transient editor actors."""

import unreal as u

from dev_gas_fixture import create_fixture
from dev_widget import ACTION_NAME, ASSET_PATH, CONTEXT_NAME, RGL_INPUT_ACTION, RGL_INPUT_CONTEXT
from range_check import set_field


def verify_input_assets(probe=None, rgl=False):
    # Read the saved assets back. UE 5.8 uses DefaultKeyMappings rather
    # than the deprecated top-level Mappings array on a mapping context.
    folder = "/Game/DNDLocal/LowerFloor/"
    action_name, context_name, shortcut = (
        (RGL_INPUT_ACTION, RGL_INPUT_CONTEXT, "F2") if rgl
        else (ACTION_NAME, CONTEXT_NAME, "F1")
    )
    action = u.load_asset(folder + action_name)
    context = u.load_asset(folder + context_name)
    assert isinstance(action, u.InputAction) and isinstance(context, u.InputMappingContext)
    assert action.get_editor_property("value_type") == u.InputActionValueType.BOOLEAN
    assert action.get_editor_property("consume_input")
    assert action.get_editor_property("consumes_action_and_axis_mappings")
    assert action.get_editor_property("trigger_events_that_consume_legacy_keys") == 31
    assert not context.get_editor_property("mapping_profile_overrides")
    mappings = context.get_editor_property("default_key_mappings").get_editor_property("mappings")
    assert len(mappings) == 1, len(mappings)
    assert mappings[0].get_editor_property("action") == action
    key = mappings[0].get_editor_property("key").export_text()
    assert key == shortcut, key
    if probe is not None:
        assert probe.get_editor_property("input_priority") == 2147483647
        defaults = u.get_default_object(probe.get_class())
        assert not defaults.get_editor_property("block_input"), "Other inputs must pass through"
    u.log(f"3745 developer single {shortcut} mapping and input consumption flags verified")


def verify_keys(probe, actors):
    verify_input_assets(probe)
    original_pawn = probe.get_editor_property("RoundPawn3744")
    original_ending = probe.get_editor_property("EndingRound3744")
    fields = ("DevPanel3745", "DevOwner3745", "DevAbility3745", "DevReleaseTarget3745",
              "DevExpanded3745", "DevProtected3745", "DevHomeHeld3745", "DevF1Held3745",
              "DevInput3745", "DevF1Queued3745")

    def field(name):
        return probe.get_editor_property(name)

    assert not any(field(name) for name in fields), "Developer tools must start inactive"
    pawn, asc = create_fixture(actors)
    overlay = None
    try:
        tag = u.GameplayTag()
        tag.import_text('(TagName="State.Immune.Damage")')
        assert asc.get_gameplay_tag_count(tag) == 0
        asset = u.load_asset(ASSET_PATH)
        assert asset, ASSET_PATH
        library = u.get_default_object(u.load_class(None, "/Script/UMG.WidgetBlueprintLibrary"))
        overlay = library.call_method("Create", (probe, asset.generated_class(), None))
        assert overlay
        set_field(probe, "RoundPawn3744", pawn)
        set_field(probe, "EndingRound3744", False)
        set_field(probe, "DevPanel3745", overlay)

        shown = u.SlateVisibility.HIT_TEST_INVISIBLE
        hidden = u.SlateVisibility.COLLAPSED

        def visible(name):
            return overlay.get_editor_property(name).get_visibility()

        def press(home, f1, expanded, protected):
            probe.call_method("ProcessDevKeys3745", (home, f1))
            assert (field("DevHomeHeld3745"), field("DevF1Held3745")) == (home, f1)
            assert field("DevExpanded3745") == expanded, (home, f1, expanded, protected)
            assert field("DevProtected3745") == protected, (home, f1, expanded, protected)
            assert asc.get_gameplay_tag_count(tag) == int(protected)
            assert visible("ExpandedPanel") == (shown if expanded else hidden)
            assert visible("CollapsedHint") == (shown if protected and not expanded else hidden)
            if expanded:
                assert visible("GodEnabled") == (shown if protected else hidden)
                assert visible("GodDisabled") == (hidden if protected else shown)
            else:
                assert not field("DevInput3745"), "Collapsed tools retained an input subsystem"
                assert not field("DevF1Queued3745"), "Collapsed tools retained a pending F1"

        # A press begun in normal gameplay cannot carry into the panel.
        press(False, True, False, False)
        press(True, True, True, False)
        press(False, True, True, False)
        press(False, False, True, False)
        press(True, False, False, False)
        press(False, False, False, False)

        # Home opens once per press, even when held across polls.
        press(True, False, True, False)
        press(True, False, True, False)
        press(False, False, True, False)

        # A lost panel cannot toggle immunity. Reattaching it while the
        # same press is held must not turn the rejected edge into a toggle.
        set_field(probe, "DevPanel3745", None)
        probe.call_method("ProcessDevKeys3745", (False, True))
        assert not field("DevProtected3745") and asc.get_gameplay_tag_count(tag) == 0
        set_field(probe, "DevPanel3745", overlay)
        press(False, True, True, False)
        press(False, False, True, False)

        # One second of F1 at the 20 ms polling interval is one toggle.
        for _ in range(50):
            press(False, True, True, True)
        press(False, False, True, True)
        press(False, True, True, False)
        press(False, True, True, False)
        press(False, False, True, False)
        press(False, True, True, True)
        press(False, False, True, True)

        # Collapsing keeps immunity. F1 while collapsed cannot change it.
        set_field(probe, "DevF1Queued3745", True)
        press(True, False, False, True)
        press(True, False, False, True)
        press(False, False, False, True)
        press(False, True, False, True)
        press(False, True, False, True)
        press(False, False, False, True)

        # Simultaneous new presses give Home priority. Holding F1 from that
        # poll cannot trigger a toggle later when Home is released.
        press(True, True, True, True)
        press(True, True, True, True)
        press(False, True, True, True)
        press(False, False, True, True)
        press(False, True, True, False)
        press(False, False, True, False)
        press(True, True, False, False)
        press(True, True, False, False)
        press(False, False, False, False)

        # Stop while protection is enabled and F1 is still held.
        press(True, False, True, False)
        press(False, False, True, False)
        press(False, True, True, True)
        set_field(probe, "DevF1Queued3745", True)
        for _ in range(2):
            probe.call_method("StopDevTools3745", ())
            assert not any(field(name) for name in fields), "Stop did not clear developer state"
            assert asc.get_gameplay_tag_count(tag) == 0

        set_field(probe, "EndingRound3744", True)
        probe.call_method("ProcessDevKeys3745", (True, True))
        probe.call_method("ProcessDevKeys3745", (False, True))
        assert not any(field(name) for name in fields), "Input resumed after round shutdown"
        assert asc.get_gameplay_tag_count(tag) == 0
        u.log("3745 developer Home/F1 edge handling, priority, visibility and cleanup verified")
    finally:
        try:
            probe.call_method("StopDevTools3745", ())
            if overlay:
                overlay.remove_from_parent()
        finally:
            set_field(probe, "RoundPawn3744", original_pawn)
            set_field(probe, "EndingRound3744", original_ending)
            actors.destroy_actor(pawn)
