"""Verify the manager's developer immunity using transient GAS actors."""
import unreal as u

from dev_gas_fixture import create_fixture
from range_check import set_field


def verify_immunity(probe, actors):
    gas = u.get_default_object(u.load_class(None, '/Script/GameplayAbilities.AbilitySystemBlueprintLibrary'))
    tag_library = u.get_default_object(u.load_class(None, '/Script/GameplayTags.BlueprintGameplayTagLibrary'))
    tag = u.GameplayTag()
    tag.import_text('(TagName="State.Immune.Damage")')
    tags = tag_library.call_method('MakeGameplayTagContainerFromTag', (tag,))
    original_pawn = probe.get_editor_property('RoundPawn3744')
    original_ending = probe.get_editor_property('EndingRound3744')
    fixtures = []

    def protected():
        return probe.get_editor_property('DevProtected3745')

    def activate(pawn, enabled):
        probe.call_method('SetDevImmunity3745', (pawn, enabled))

    def stop():
        probe.call_method('StopDevTools3745', ())

    try:
        assert not protected(), 'Developer immunity must start disabled'
        player, player_asc = create_fixture(actors)
        fixtures.append(player)
        other, other_asc = create_fixture(actors)
        fixtures.append(other)
        set_field(probe, 'RoundPawn3744', player)
        set_field(probe, 'EndingRound3744', False)

        def counts(expected_player, expected_other=0):
            actual = (player_asc.get_gameplay_tag_count(tag), other_asc.get_gameplay_tag_count(tag))
            assert actual == (expected_player, expected_other), actual

        counts(0)
        activate(other, True)
        assert not protected(), 'A different pawn must not enable immunity'
        counts(0)

        for _ in range(2):
            activate(player, True)
            assert protected(), 'Local pawn immunity must be enabled'
            counts(1)
        for _ in range(2):
            activate(player, False)
            assert not protected(), 'Local pawn immunity must be disabled'
            counts(0)

        # Simulate two independent sources of the original damage immunity tag.
        for _ in range(2):
            assert gas.call_method('AddLooseGameplayTags', (player, tags, False))
        counts(2)
        activate(player, True)
        assert protected()
        active_count = player_asc.get_gameplay_tag_count(tag)
        assert active_count == 3, active_count
        activate(player, True)
        counts(active_count)
        activate(player, False)
        activate(player, False)
        assert not protected()
        counts(2)
        activate(player, True)
        assert protected()
        stop()
        stop()
        assert not protected()
        counts(2)
        for _ in range(2):
            assert gas.call_method('RemoveLooseGameplayTags', (player, tags, False))
        counts(0)

        activate(player, True)
        assert protected()
        counts(1)
        stop()
        stop()
        assert not protected(), 'Stopping developer tools must remove their immunity'
        counts(0)

        # Simulate a player change. Never grant or remove the old ability
        # contribution on the new pawn, even if it has its own immunity.
        activate(player, True)
        assert gas.call_method('AddLooseGameplayTags', (other, tags, False))
        set_field(probe, 'RoundPawn3744', other)
        activate(other, False)
        counts(1, 1)
        stop()
        counts(0, 1)
        assert gas.call_method('RemoveLooseGameplayTags', (other, tags, False))
        set_field(probe, 'RoundPawn3744', player)
        counts(0)

        # If an old avatar is no longer addressable, release through the
        # original ASC owner instead of editing the new pawn.
        activate(player, True)
        set_field(probe, 'DevOwner3745', None)
        stop()
        assert not protected()
        counts(0)

        set_field(probe, 'EndingRound3744', True)
        activate(player, True)
        assert not protected(), 'A round that is ending must reject immunity'
        counts(0)
        u.log('3745 developer immunity lifecycle and native GAS tag isolation verified')
    finally:
        try:
            stop()
        finally:
            set_field(probe, 'RoundPawn3744', original_pawn)
            set_field(probe, 'EndingRound3744', original_ending)
            for pawn in reversed(fixtures):
                actors.destroy_actor(pawn)
