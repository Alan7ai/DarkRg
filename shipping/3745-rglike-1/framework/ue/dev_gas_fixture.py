"""Transient GAS host for isolated editor commandlet checks."""
import unreal as u


def create_fixture(actors):
    pawn = actors.spawn_actor_from_class(u.Pawn, u.Vector(0, 0, 0), transient=True)
    assert pawn, 'Unable to spawn the test Pawn'
    try:
        asc = pawn.call_method('AddComponentByClass', (
            u.AbilitySystemComponent.static_class(), True, u.Transform(), False,
        ))
        assert asc, 'Unable to create and register the test AbilitySystemComponent'
        gas = u.get_default_object(u.load_class(None, '/Script/GameplayAbilities.AbilitySystemBlueprintLibrary'))
        assert gas.call_method('GetAbilitySystemComponent', (pawn,)) == asc
        return pawn, asc
    except BaseException:
        actors.destroy_actor(pawn)
        raise
