"""Run with standalone_world/launch.py protection, via run_both_branches."""
import json
from pathlib import Path
import sys
import traceback
from uuid import uuid4

import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from encounters import GAS, tag
from fatal_gas import initialize_asc, spawn
from local_context import NeutralWorld, QA
from make_maps import check_project

OUT = QA / "Saved/Package3744/qa-protection.json"
ROOT = "/Game/DNDLocal/LowerFloor/"
CONSUME = "Ability.Player.Act.Item.Consume"
DRINK_EVENTS = {
    "DrinkStart": "Event.Item.Consume.Start",
    "DrinkEnd": "Event.Item.Consume.End",
    "DrinkSuccess": "State.Character.Act.Drink.Success",
}
ITEM_TAGS = ("Id.Item.ProtectionPotion", "Id.Item.MagicProtectionPotion", "Id.Item.HealingPotion")
WATCH = {
    "PotionUse": "State.Character.Act.Item.Consume",
    "PhysicalPotion": "State.ActorStatus.Buff.Protection.Potion",
    "MagicalPotion": "State.ActorStatus.Buff.MagicProtection.Potion",
}
SHIELDS = ("PhysicalShield", "MagicalShield", "MaxPhysicalShield", "MaxMagicalShield")
TASKS = (*WATCH, "PotionConsume", *DRINK_EVENTS)


def inspect_manager(path, info):
    bp = u.load_asset(path)
    assert bp, path
    # Reopen the actual generated assets, without compiling a substitute.
    def values(graph_name, pins):
        graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, graph_name)
        assert graph and not graph.list_nodes_with_errors(), graph_name
        return [str(p.get_pin_value()) for node in graph.list_all_nodes()
                for p in u.BlueprintEditorLibrary.list_input_pins(node)
                if str(p.get_pin_name()) in pins]

    lists = [s for s in values("PrepareProtection3745", {"SourceString"})
             if "Id_ItemAbility_DrinkPotionActivate" in s]
    assert len(lists) == 1
    paths = set(lists[0].split("|"))
    assert len(paths) == 40
    base = "/Game/DungeonCrawler/Data/Generated/V2/"
    activate = "Id_ItemEffect_DrinkPotionActivateState"
    assert base + "Item/ItemEffect/" + activate + "." + activate in paths
    for prefix in ("", "Magic"):
        movement = f"Id_MovementModifier_{prefix}ProtectionPotionConsume"
        assert base + "MovementModifier/MovementModifier/" + movement + "." + movement in paths
        for grade in range(1, 8):
            for kind in (f"Id_ItemAbility_{prefix}ProtectionPotionConsume_",
                         f"Id_ActorStatusEffect_{prefix}ProtectionPotionConsumeShield_"):
                assert sum(p.endswith("." + kind + str(grade) + "001") for p in paths) == 1
        for cls in (f"GE_{prefix}ProtectionPotion", f"GC_Character_{prefix}Protection_Potion"):
            assert any(p.endswith("." + cls + "_C") for p in paths)
    pins = values("EventGraph", {"B", "Tag", "EventTag"})
    event_pins = values("EventGraph", {"EventTag"})
    for expected in (*DRINK_EVENTS.values(), CONSUME):
        assert any(expected in p for p in event_pins), expected
    for expected in (*WATCH.values(), CONSUME, *("DCAttributeSet." + s for s in SHIELDS)):
        assert any(expected in p for p in pins), expected
    assert "Protection3745=" in values("QueueSkillTrace3745", {"InPrefix"})
    info.update(asset=path, resource_paths=len(paths), shield_attribute_pins=list(SHIELDS))
    cls = u.EditorAssetLibrary.load_blueprint_class(path)
    assert cls and cls.get_path_name().startswith(path + ".")
    return cls


def notify(actor, name=CONSUME, item=None):
    key = u.GameplayTag()
    key.import_text('(TagName="' + name + '")')
    assert name in key.export_text(), name
    data = u.GameplayEventData()
    data.set_editor_property("target", actor)
    if item:
        tags = u.GameplayTagContainer()
        tags.import_text('(GameplayTags=((TagName="' + item + '")))')
        assert item in tags.export_text()
        data.set_editor_property("instigator_tags", tags)
    GAS.call_method("SendGameplayEventToActor", (actor, key, data))


def exercise(scene, hero, other, path, info, height):
    manager = spawn(scene, inspect_manager(path, info), height)
    get = manager.get_editor_property

    def put(field, value):
        kind = {bool: "Bool", int: "Int", str: "String"}[type(value)]
        scene.system.call_method("Set" + kind + "PropertyByName", (manager, field, value))
        assert get(field) == value, field

    def call(name, *args):
        manager.call_method(name, args)

    def events():
        record = get("SkillTraceRecord3745")
        return [str(s) for s in record.get_editor_property("Events")] if record else []

    def tasks():
        return {name: get(name+"Trace3745") for name in TASKS}

    def sample(label, action, expected=()):
        start = len(events())
        action()
        rows = events()[start:]
        data = [s for s in rows if s.startswith("Protection3745=")]
        info["samples"].append(dict(label=label, rows=data))
        actual = [(s.split(" | ", 1)[0].split("=", 1)[1],
                   s.rsplit(" | count=", 1)[1] if " | count=" in s else None) for s in data]
        assert actual == list(expected), (label, actual, expected, rows)

    def cycle(name):
        tag(scene.pawn, WATCH[name], True)
        tag(scene.pawn, WATCH[name], False)

    def success(item):
        sample(item, lambda: notify(scene.pawn, DRINK_EVENTS["DrinkSuccess"], item), [("DrinkSuccess", None)])
        row = info["samples"][-1]["rows"][0]
        assert " | instigatorTags=" in row and item in row, row
        assert all(other_id not in row for other_id in ITEM_TAGS if other_id != item)

    info["samples"] = []
    match = uuid4().hex
    put("PlanMatch", match)
    put("PlanReady", True)
    scene.assign(manager, "RoundPawn3744", scene.pawn)
    assert get("RoundPawn3744") == scene.pawn
    # Only supply the neutral pawn's real GAS attributes. Never rename Health
    # or another test attribute to impersonate a gameplay shield.
    attributes = get("Attributes")
    for attr in hero.get_all_attributes():
        attributes.append(attr)
    names = [GAS.call_method("GetDebugStringFromGameplayAttribute", (a,)) for a in get("Attributes")]
    assert "AbilitySystemTestAttributeSet.Health" in names, names
    info["dc_attributes_present"] = [n for n in names if n.startswith("DCAttributeSet.")]
    info["shield_values_tested"] = False
    info["shield_limit"] = "Neutral pawn has no game shield attributes. No potion use, mitigation or FX simulated."
    call("AttachSkillEffects3745")
    first = tasks()
    assert all(first.values()) and get("SkillTraceEffects3745"), first
    assert all(not get(name+"Trace3745") for name in SHIELDS)
    call("AttachSkillEffects3745")
    assert first == tasks()
    sample("foreign pawn", lambda: notify(other))
    sample("unrelated event", lambda: notify(scene.pawn, WATCH["PotionUse"]))
    sample("exact consume after repeated attach", lambda: notify(scene.pawn), [("Consume", None)])
    assert events()[:2] == ["DNDSKILL3745.1", match]
    for name, key in DRINK_EVENTS.items():
        sample("foreign " + name, lambda: notify(other, key))
        sample(name, lambda: notify(scene.pawn, key), [(name, None)])
    for item in ITEM_TAGS:
        success(item)
    for name in WATCH:
        sample(name, lambda: cycle(name), [(name, "1"), (name, "0")])
    put("SkillTraceClosed3745", True)
    call("StopSkillEffects3745")
    call("AttachSkillEffects3745")
    assert not get("SkillTraceEffects3745") and tasks() == first
    before = events()
    call("QueueSkillTrace3745", "SkillAction3745=qa-no-entry")
    assert events() == before
    sample("after first floor", lambda: notify(scene.pawn), [("Consume", None)])
    for name, key in DRINK_EVENTS.items():
        sample("after first floor " + name, lambda: notify(scene.pawn, key), [(name, None)])
    success(ITEM_TAGS[1])
    sample("shield after first floor", lambda: cycle("MagicalPotion"),
           [("MagicalPotion", "1"), ("MagicalPotion", "0")])
    # Commandlet worlds do not route gameplay EndPlay on teardown. Invoke the
    # compiled override explicitly. Mark the inspected rows clean to avoid a save.
    put("SkillTraceSavedCount3745", len(events()))
    call("ReceiveEndPlay", u.EndPlayReason.DESTROYED)
    assert get("EndingRound3744") and not any(tasks().values())
    assert not get("SkillTraceScheduled3745")
    # Clear just the shutdown gate so the absence of callbacks actually tests
    # unregistration, including stale callbacks from the repeated attach.
    put("EndingRound3744", False)
    assert get("PlanReady") and get("RoundPawn3744") == scene.pawn
    sample("detached event", lambda: notify(scene.pawn))
    for name, key in DRINK_EVENTS.items():
        sample("detached " + name, lambda: notify(scene.pawn, key))
    for name in WATCH:
        sample("detached " + name, lambda: cycle(name))
    put("EndingRound3744", True)
    info.update(reentry=True, end_play=True, passed=True)


def main():
    check_project()
    report = dict(passed=False, client=False, branches={})
    scene = NeutralWorld(QA)
    try:
        assert scene.setup(report)
        hero = initialize_asc(scene, scene.pawn)
        other = scene.spawn(u.Character, 400)
        initialize_asc(scene, other)
        for branch, name, height in (("3745", "BP_DNDTransit3723", 1800),
                                     ("3745-rglike-1", "BP_DNDRglRun3745", 2100)):
            info = report["branches"][branch] = {}
            exercise(scene, hero, other, ROOT + name, info, height)
        report["passed"] = True
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        try:
            scene.close()
            report["cleanup"] = True
        except BaseException:
            report.update(passed=False, cleanup=False, cleanup_error=traceback.format_exc())
            raise
        finally:
            OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
