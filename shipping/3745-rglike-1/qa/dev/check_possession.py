"""Headless UE test. All objects are transient actors in an editor world."""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'framework/ue'))
from dev_gas_fixture import create_fixture
from range_check import set_field

actors = u.get_editor_subsystem(u.EditorActorSubsystem)
kind = u.EditorAssetLibrary.load_blueprint_class('/Game/DNDLocal/LowerFloor/BP_DNDTransit3723')
manager = actors.spawn_actor_from_class(kind, u.Vector(), transient=True)
# PlayerController is not placeable through the editor's actor palette.
statics = u.get_default_object(u.GameplayStatics)
pc = statics.call_method('BeginDeferredActorSpawnFromClass',
    (manager, u.PlayerController.static_class(), u.Transform(),
     u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN, None))
assert pc
pc = statics.call_method('FinishSpawningActor', (pc, u.Transform()))
player, asc = create_fixture(actors)
other, other_asc = create_fixture(actors)
system = u.get_default_object(u.load_class(None, '/Script/Engine.KismetSystemLibrary'))
tag = u.GameplayTag()
tag.import_text('(TagName="State.Immune.Damage")')


def set_avatar(value):
    # No viewport or PlayerInput. Change just the reflected avatar returned by K2_GetPawn.
    system.call_method('SetObjectPropertyByName', (pc, 'Pawn', value))
    assert pc.call_method('K2_GetPawn', ()) == value


try:
    assert manager and pc
    set_field(manager, 'RoundPawn3744', player)
    set_field(manager, 'RoundController3744', pc)
    manager.call_method('SetDevImmunity3745', (player, True))
    set_field(manager, 'DevHomeHeld3745', True)
    for detached in (None, other, None):
        set_avatar(detached)
        manager.call_method('PollDevTools3745', ())
        assert manager.get_editor_property('DevHomeHeld3745'), 'Sample processed while detached'
        assert manager.get_editor_property('DevProtected3745')
        assert (asc.get_gameplay_tag_count(tag), other_asc.get_gameplay_tag_count(tag)) == (1,0)
    set_avatar(player)
    manager.call_method('PollDevTools3745', ())
    assert not manager.get_editor_property('DevHomeHeld3745'), 'Input did not resume with original player'
    assert manager.get_editor_property('DevProtected3745')
    set_field(manager, 'EndingRound3744', True)
    manager.call_method('PollDevTools3745', ())
    assert not manager.get_editor_property('DevProtected3745')
    assert (asc.get_gameplay_tag_count(tag), other_asc.get_gameplay_tag_count(tag)) == (0,0)
    u.log('3745 DEV_CHECK possession suspended, restored and stopped with no foreign writes')
finally:
    if pc:
        system.call_method('SetObjectPropertyByName', (pc, 'Pawn', None))
    for instance in (manager,pc,player,other):
        if instance:
            actors.destroy_actor(instance)
