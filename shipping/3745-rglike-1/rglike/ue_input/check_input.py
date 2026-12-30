"""Checks for the isolated UE commandlet after the input actor is authored."""
from author_input import ACTOR, COMMANDS, DIRECTOR_REFRESH_FIELDS, EXIT_CONTEXT, FOLDER, REFRESH_FIELDS


def verify(actors):
    import unreal as u
    from range_check import set_field

    asset = u.load_asset(f"{FOLDER}/{EXIT_CONTEXT}")
    assert isinstance(asset, u.InputMappingContext), EXIT_CONTEXT
    assert not asset.get_editor_property("mapping_profile_overrides"), EXIT_CONTEXT
    mappings = asset.get_editor_property("default_key_mappings").get_editor_property("mappings")
    expected = {key: name for name, key, _ in COMMANDS}
    actual = {}
    for mapping in mappings:
        action = mapping.get_editor_property("action")
        assert isinstance(action, u.InputAction)
        assert action.get_editor_property("value_type") == u.InputActionValueType.BOOLEAN
        assert action.get_editor_property("consume_input")
        assert action.get_editor_property("consumes_action_and_axis_mappings")
        assert action.get_editor_property("trigger_events_that_consume_legacy_keys") == 31
        actual[mapping.get_editor_property("key").export_text()] = action.get_name()
    assert len(mappings) == len(expected) and actual == expected, (EXIT_CONTEXT, actual)

    bp = u.load_asset(f"{FOLDER}/{ACTOR}")
    actor_class = u.BlueprintEditorLibrary.generated_class(bp)
    defaults = u.get_default_object(actor_class)
    assert defaults.get_editor_property("input_priority") == 2147483647
    assert not defaults.get_editor_property("block_input")
    probe = actors.spawn_actor_from_class(actor_class, u.Vector(), u.Rotator())
    assert probe

    def submit(command, expected):
        probe.call_method("RglProcessCommand", (command,))
        actual = tuple(probe.get_editor_property(name) for name in ("RglChoice", "RglArmed"))
        assert actual == expected, (command, actual, expected)

    try:
        assert not probe.get_editor_property("RglSubsystem")
        set_field(probe, "RglOptionLimit", 3)
        submit(7, (0, False))
        submit(8, (0, False))
        submit(9, (0, False))
        set_field(probe, "RglOptionLimit", 1)
        submit(2, (0, False))
        submit(4, (0, False))
        set_field(probe, "RglCanExit", True)
        submit(7, (0, False))
        set_field(probe, "RglOptionLimit", 3)
        submit(1, (0, False))
        probe.call_method("RglAuthorizeCards", ())
        assert probe.get_editor_property("RglCardsShown")
        submit(6, (0, False))
        assert probe.get_editor_property("RglCompact")
        probe.call_method("RglAuthorizeCards", ())
        assert not probe.get_editor_property("RglCardsShown")
        submit(1, (0, False))
        for command in (7, 8, 9):
            submit(command, (0, False))
        submit(4, (0, True))
        submit(6, (0, True))
        assert probe.get_editor_property("RglCompact")
        submit(1, (0, True))
        for command in (7, 8, 9):
            submit(command, (0, True))
        submit(5, (0, False))
        assert probe.get_editor_property("RglCompact")
        submit(6, (0, False))
        assert not probe.get_editor_property("RglCompact")
        submit(1, (0, False))
        submit(7, (0, False))
        probe.call_method("RglAuthorizeCards", ())
        for command in (7, 8, 9):
            submit(command, (command, False))
            submit(1, (command, False))
            probe.call_method("RglConsumeRefresh", ())
            assert probe.get_editor_property("RglChoice") == 0
            assert not probe.get_editor_property("RglCompact")
        probe.call_method("RglSyncRefreshSlots", (True, False, True))
        submit(7, (0, False))
        submit(9, (0, False))
        submit(8, (8, False))
        probe.call_method("RglConsumeRefresh", ())
        submit(7, (0, False))
        submit(4, (0, True))
        probe.call_method("RglAuthorizeCards", ())
        assert not probe.get_editor_property("RglCardsShown")
        submit(4, (0, True))
        assert not probe.get_editor_property("RglConfirmShown")
        probe.call_method("RglAuthorizeConfirmation", ())
        assert probe.get_editor_property("RglConfirmShown")
        submit(5, (0, False))
        assert not probe.get_editor_property("RglConfirmShown")
        submit(1, (0, False))
        submit(8, (0, False))
        probe.call_method("RglAuthorizeCards", ())
        submit(8, (8, False))
        probe.call_method("RglConsumeRefresh", ())
        submit(4, (0, True))
        submit(4, (0, True))
        probe.call_method("RglAuthorizeConfirmation", ())
        probe.call_method("RglRelease", ())
        assert not probe.get_editor_property("RglArmed")
        assert not probe.get_editor_property("RglConfirmShown")
        submit(4, (0, True))
        submit(4, (0, True))
        probe.call_method("RglAuthorizeConfirmation", ())
        assert probe.get_editor_property("RglConfirmShown")
        submit(4, (4, False))
        probe.call_method("RglConsumeRefresh", ())
        assert not probe.get_editor_property("RglConfirmShown")
        submit(1, (4, False))
        probe.call_method("RglRelease", ())
        assert not probe.get_editor_property("RglCardsShown")
        assert not probe.get_editor_property("RglSubsystem")
        assert not probe.get_editor_property("RglController")
        assert not probe.get_editor_property("RglPawn")
        verify_manager(actors, probe, set_field)
    finally:
        actors.destroy_actor(probe)
    u.log("RGL compact prompt mapping, page and confirmation receipts, refresh commands and cleanup verified")


def verify_manager(actors, helper, set_field):
    import unreal as u

    kind = u.EditorAssetLibrary.load_blueprint_class(f"{FOLDER}/BP_DNDRglRun3745")
    manager = actors.spawn_actor_from_class(kind, u.Vector(), u.Rotator(), transient=True)
    assert manager
    try:
        set_field(manager, "RglInputStartCompact", True)
        manager.call_method("RglInputOpen", (True,))
        assert manager.get_editor_property("RglInputCompact")
        assert not manager.get_editor_property("RglInputStartCompact")
        assert manager.get_editor_property("RglInputActive")
        manager.call_method("RglInputCardsShown", ())
        assert not helper.get_editor_property("RglCardsShown")
        manager.call_method("RglInputOpen", (False,))
        assert not manager.get_editor_property("RglInputCompact")
        set_field(manager, "RglInputActor", helper)
        set_field(manager, "RglInputChoice", 8)
        set_field(helper, "RglChoice", 8)
        set_field(manager, DIRECTOR_REFRESH_FIELDS[1], True)
        manager.call_method("RglInputConsumeRefresh", ())
        assert manager.get_editor_property("RglInputChoice") == 0
        assert helper.get_editor_property("RglChoice") == 0
        assert tuple(helper.get_editor_property(name) for name in REFRESH_FIELDS) == (False, True, False)
        assert manager.get_editor_property("RglInputActor") == helper
        assert manager.get_editor_property("RglInputActive")
        set_field(manager, "RglInputChoice", 2)
        manager.call_method("RglInputConsumeRefresh", ())
        assert manager.get_editor_property("RglInputChoice") == 2
    finally:
        set_field(manager, "RglInputActor", None)
        manager.call_method("RglInputClose", ())
        actors.destroy_actor(manager)
