"""Exercise the compiled F2 listener using real GAS in an independent world."""

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import traceback
from uuid import uuid4
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

from encounters import add_asc, GAS
from local_context import NeutralWorld, QA

SPEC = spec_from_file_location("rgl_qa_fatal_watcher", HERE.parents[1] / "fatal/watcher.py")
watcher = module_from_spec(SPEC)
SPEC.loader.exec_module(watcher)

OUT = QA / "Saved/Package3744/qa-fatal.json"
FOLDER = "/Game/RglQA/Effects"
DELTA = "RglQaHitDelta"
START = 20000


def initialize_asc(scene, actor):
    component = add_asc(actor)
    # These editor actors have no gameplay BeginPlay. Run the standard
    # replicated-owner handler if the neutral spawn did not initialize it.
    if u.AbilitySystemLibrary.effect_context_get_instigator_actor(component.make_effect_context()) != actor:
        for field in ("OwnerActor", "AvatarActor"):
            scene.assign(component, field, actor)
        component.call_method("OnRep_OwningActor", ())
    context = component.make_effect_context()
    assert u.AbilitySystemLibrary.effect_context_get_instigator_actor(context) == actor
    return component


def base_health(component, attribute):
    value, found = component.get_gameplay_attribute_value(attribute)
    assert found
    return value


def make_change_effect(attribute, suffix):
    factory = u.BlueprintFactory()
    factory.set_editor_property("ParentClass", u.GameplayEffect)
    assets = u.AssetToolsHelpers.get_asset_tools()
    bp = assets.create_asset("GE_RglQaHit_" + suffix, FOLDER, u.Blueprint, factory)
    lib = u.BlueprintEditorLibrary
    assert bp and lib.compile_blueprint(bp)
    cls = lib.generated_class(bp)
    defaults = u.get_default_object(cls)
    defaults.set_editor_property("DurationPolicy", u.GameplayEffectDurationType.INSTANT)
    modifier = u.GameplayModifierInfo()
    modifier.import_text("(Attribute=" + attribute.export_text() + ",ModifierOp=AddBase,"
                         "ModifierMagnitude=(MagnitudeCalculationType=SetByCaller,"
                         'SetByCallerMagnitude=(DataName="' + DELTA + '")))')
    defaults.set_editor_property("Modifiers", [modifier])
    return cls


def apply(source, target, effect, delta):
    ctx = source.make_effect_context()
    assert not u.AbilitySystemLibrary.effect_context_has_hit_result(ctx)
    spec = source.make_outgoing_spec(effect, 1, ctx)
    assert u.AbilitySystemLibrary.get_duration_policy_from_gameplay_effect_spec_handle(spec) == (
        u.GameplayEffectDurationType.INSTANT)
    spec = u.AbilitySystemLibrary.assign_set_by_caller_magnitude(spec, DELTA, float(delta))
    source.call_method("BP_ApplyGameplayEffectSpecToTarget", (spec, target))


def spawn(scene, cls, height, owner=None):
    transform = u.Transform(location=u.Vector(0, 0, height))
    scale = u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
    actor = scene.game.call_method(
        "BeginDeferredActorSpawnFromClass",
        (scene.world, cls, transform, u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN, owner, scale))
    assert actor and actor.has_authority()
    scene.spawned.append(actor)
    assert actor == scene.game.call_method("FinishSpawningActor", (actor, transform, scale))
    return actor


def author_fixture(suffix, attribute):
    lib = u.BlueprintEditorLibrary
    manager_bp = lib.create_blueprint_asset_with_parent(FOLDER + "/BP_RglQaFatalManager_" + suffix, u.Actor)
    assert manager_bp and lib.compile_blueprint(manager_bp)
    manager = lib.generated_class(manager_bp)
    saved = watcher.ASSET, watcher.MANAGER_CLASS, watcher.HEALTH_ATTRIBUTE
    record_health = watcher.health_changed

    def stamp_previous_frame(graph, listener):
        # Age only the captured frame on the second fixture. The commandlet
        # world has no game ticks, and the native GAS notifications stay real.
        store = graph.set

        def set_field(flow, name, value=None):
            if name == watcher.key("Frame"):
                value = watcher.math(graph, "Subtract", value, "1", "Int64")
            return store(flow, name, value)

        graph.set = set_field
        try:
            record_health(graph, listener)
        finally:
            graph.set = store

    try:
        watcher.ASSET = FOLDER + "/BP_RglQaFatalWatch_" + suffix
        watcher.MANAGER_CLASS = manager.get_path_name()
        watcher.HEALTH_ATTRIBUTE = GAS.call_method("GetDebugStringFromGameplayAttribute", (attribute,))
        assert watcher.HEALTH_ATTRIBUTE == "AbilitySystemTestAttributeSet.Health"
        normal = watcher.author(u)
        watcher.ASSET = FOLDER + "/BP_RglQaFatalAgedWatch_" + suffix
        watcher.health_changed = stamp_previous_frame
        return manager, normal, watcher.author(u)
    finally:
        watcher.ASSET, watcher.MANAGER_CLASS, watcher.HEALTH_ATTRIBUTE = saved
        watcher.health_changed = record_health


def listener_state(actor):
    return {field: actor.get_editor_property(watcher.key(field))
            for field in ("Live", "Pending", "Count", "OriginalDamage", "Supplement")}


def exercise(scene, report):
    suffix = uuid4().hex[:10]
    assert scene.setup(report)
    assert u.EditorAssetLibrary.load_blueprint_class(watcher.FINISH), watcher.FINISH
    hero = initialize_asc(scene, scene.pawn)
    enemy_actor = scene.spawn(u.Character, 350)
    enemy = initialize_asc(scene, enemy_actor)
    stranger = initialize_asc(scene, scene.spawn(u.Character, 550))
    hp = next(attr for attr in hero.get_all_attributes() if attr.attribute_name == "Health")
    hit_effect = make_change_effect(hp, suffix)
    manager_class, watch_class, aged_class = author_fixture(suffix, hp)
    manager = spawn(scene, manager_class, 700)
    actor = spawn(scene, watch_class, 730, manager)
    assert actor.get_owner() == manager
    manager.get_editor_property("Tags").append(u.Name(watcher.MANAGER_TAG))
    assert manager.actor_has_tag(watcher.MANAGER_TAG)
    apply(enemy, enemy, hit_effect, START - base_health(enemy, hp))
    assert base_health(enemy, hp) == START
    actor.call_method(watcher.BIND, (scene.pawn, enemy_actor, hp))
    assert listener_state(actor)["Live"], listener_state(actor)
    report.update(finish=watcher.FINISH, watcher=watch_class.get_path_name(), checks=[])

    def sample(reason, source, target, delta, expected, count):
        before = base_health(target, hp)
        apply(source, target, hit_effect, delta)
        after = base_health(target, hp)
        state = listener_state(actor)
        report["checks"].append(dict(case=reason, before=before, delta=delta, after=after, **state))
        assert before - after == expected and state["Count"] == count, report["checks"][-1]

    sample("foreign instigator", stranger, enemy, -13, 13, 0)
    sample("healing", hero, enemy, 11, -11, 0)
    sample("zero damage", hero, enemy, 0, 0, 0)
    sample("different target", hero, stranger, -17, 17, 0)
    sample("local player, no collision context", hero, enemy, -37, 9999, 1)
    assert listener_state(actor) == dict(Live=True, Pending=False, Count=1, OriginalDamage=37, Supplement=9962)

    # With its normal scope removed, a still-attached callback must be inert.
    manager.set_editor_property("Tags", [])
    sample("disabled manager scope", hero, enemy, -19, 19, 1)
    manager.get_editor_property("Tags").append(u.Name(watcher.MANAGER_TAG))
    actor.call_method(watcher.RELEASE, ())
    assert not listener_state(actor)["Live"]
    sample("released", hero, enemy, -23, 23, 1)
    actor = spawn(scene, aged_class, 760, manager)
    actor.call_method(watcher.BIND, (scene.pawn, enemy_actor, hp))
    assert listener_state(actor)["Live"]
    sample("native hit with a fixture frame stamp aged by one", hero, enemy, -29, 29, 0)
    actor.call_method(watcher.RELEASE, ())


def main():
    report = {"passed": False, "fixture": "native GAS in a neutral editor world"}
    scene = NeutralWorld(QA)
    try:
        exercise(scene, report)
        report["passed"] = True
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        try:
            scene.close()
            report["cleanup"] = True
        except BaseException:
            report["cleanup"] = False
            report["cleanup_error"] = traceback.format_exc()
            raise
        finally:
            OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
