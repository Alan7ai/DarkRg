"""Exercise the authored EndPlay event in the standalone editor project."""

from pathlib import Path
import sys

import unreal as u


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "framework/ue"))
from abandon import BINDINGS, HEADER, REASON, SLOT


def verify():
    scratch = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
    assert (ROOT / "research/lower-floor-3744").resolve() in scratch.parents, scratch
    slot_path = scratch / "SaveGames" / (SLOT + ".sav")
    assert not slot_path.exists(), slot_path

    kind = u.EditorAssetLibrary.load_blueprint_class("/Game/DNDLocal/LowerFloor/BP_DNDTransit3723")
    assert kind
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    system = u.get_default_object(u.load_class(None, '/Script/Engine.KismetSystemLibrary'))
    ids = ("abandon-test-match", "abandon-test-generation", "a" * 64)
    expected = [HEADER, *ids, REASON]
    transition = u.EndPlayReason.LEVEL_TRANSITION
    cases = [
        (u.EndPlayReason.DESTROYED, {}, False),
        (u.EndPlayReason.END_PLAY_IN_EDITOR, {}, False),
        (u.EndPlayReason.REMOVED_FROM_WORLD, {}, False),
        (u.EndPlayReason.QUIT, {}, False),
        (transition, {"PlanReady": False}, False),
        (transition, {"EndingRound3744": True}, False),
        (transition, {"AbandonStairAccepted3745": True}, False),
        (transition, {"CryptStairActivationPending": True}, False),
        (transition, {"TreasureExitAccepted3745": True}, False),
        *((transition, {bound: "different"}, False) for _, bound in BINDINGS),
        *((transition, {field: "", bound: ""}, False) for field, bound in BINDINGS),
        (transition, {}, True),
    ]
    cases.append((transition, {}, False))  # Exercise a failing SaveGame write.
    for i, (reason, overrides, saves) in enumerate(cases):
        probe = actors.spawn_actor_from_class(kind, u.Vector(), transient=True)
        assert probe
        blocked_path = i == len(cases) - 1
        try:
            if blocked_path:
                slot_path.mkdir(parents=True)
            fields = {"PlanReady": True}
            for names, item in zip(BINDINGS, ids):
                fields.update(dict.fromkeys(names, item))
            fields.update(overrides)
            for field, item in fields.items():
                prop = 'Bool' if type(item) is bool else 'String'
                system.call_method('Set' + prop + 'PropertyByName', (probe, field, item))
                assert probe.get_editor_property(field) == item, field
            probe.call_method("ReceiveEndPlay", (reason,))
            assert probe.get_editor_property("EndingRound3744"), (reason, overrides, "cleanup")
            assert u.GameplayStatics.does_save_game_exist(SLOT, 0) == saves, (reason, overrides)
            if saves:
                record = u.GameplayStatics.load_game_from_slot(SLOT, 0)
                assert list(record.get_editor_property("Events")) == expected
        finally:
            actors.destroy_actor(probe)
            if blocked_path and slot_path.is_dir():
                slot_path.rmdir()
            elif slot_path.exists():
                assert u.GameplayStatics.delete_game_in_slot(SLOT, 0), slot_path
    u.log(f"3745 abandonment verified in {len(cases)} EndPlay cases")


if __name__ == "__main__":
    verify()
