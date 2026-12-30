"""Offline regression for the original Inferno D-level spawner attachments."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "framework/ue"))
import inferno_population as population


def name(actor):
    return actor["name"] + ("_" + str(actor["number"] - 1) if actor["number"] else "")


def number(body, offset):
    return int.from_bytes(bytes.fromhex(body)[offset:offset+4], "little")


def original_groups(room):
    actors = {row["index"]: row for row in room["actors"]}
    children = defaultdict(list)
    attached = set()
    group_classes = {"BP_GameSpawnerGroup_C", "BP_SingleGameSpawnerGroup_C"}
    # Known component fragments in these exact SHA-pinned assets. Validate
    # parent links through the referenced component's IoStore export owner.
    for component in actors.values():
        body = component["body"]
        offset = None
        if component["name"] == "SceneComponent" and body.startswith("68021402"):
            offset = 12
        elif component["name"] == "StaticMeshComponent0" and body.startswith("7F002802"):
            offset = 6
        elif component["name"] == "DefaultSceneRoot" and body.startswith("0102030"):
            offset = 9
        if not offset:
            continue
        parent_component = actors.get(number(body, offset) - 1)
        if not parent_component:
            continue
        parent = actors.get(int(parent_component["outer"]))
        if not parent or parent["name"] not in group_classes | {"BP_SubGroup_C"}:
            continue
        child = actors[int(component["outer"])]
        children[parent["index"]].append(child)
        attached.add(child["index"])

    def leaves(actor):
        if actor["name"] in group_classes | {"BP_SubGroup_C"}:
            return [leaf for child in children[actor["index"]] for leaf in leaves(child)]
        return [actor]

    result = {}
    for index, parent in actors.items():
        if index in attached or parent["name"] not in group_classes:
            continue
        branches = [leaves(child) for child in children[index]]
        if not any(b"Monster_" in bytes.fromhex(leaf["body"]) for group in branches for leaf in group):
            continue
        body = parent["body"]
        assert body.startswith(("00023C021503", "00043B021503"))
        count = number(body, 10) if body.startswith("0004") else 1
        assert len(branches) > count
        assert all(branches)
        assert all(leaf["name"].startswith("BP_GameSpawner") for group in branches for leaf in group)
        result[name(parent)] = {frozenset(name(leaf) for group in choice for leaf in group)
                                for choice in combinations(branches, count)}
    return result


def check_assets():
    raw = subprocess.check_output(["pwsh", "-NoProfile", "-File", str(HERE / "inspect.ps1")])
    rooms = json.loads(raw)
    assert len(rooms) == 25
    matches = 0
    for room in rooms:
        key = room["module"].removeprefix("Id_DungeonModule_")
        expected = original_groups(room)
        actual = {}
        for group in population.GROUPS.get(key, ()):
            group_name, _, table = population.options(group)
            actual[group_name] = {frozenset(s.split(",")) for s in table.split(";")}
        assert expected == actual, (key, expected, actual)
        matches += len(expected)
    assert matches == 15
    print("Verified 25 original D-level digests, 15 group trees and all branch selections.")


def check_tables():
    assert len(population.PACKAGES) == len(population.GROUPS) == 10
    groups = members = kept = choices = 0
    for package, cases in population.CATALOG.items():
        assert "/Inferno/" in package and package.endswith("_HR_D")
        used = set()
        for group_name, names, options in cases:
            assert group_name.startswith(("BP_GameSpawnerGroup_C_", "BP_SingleGameSpawnerGroup_C_"))
            all_names = set(names.split(","))
            assert not used.intersection(all_names)
            used.update(all_names)
            outcomes = [frozenset(s.split(",")) for s in options.split(";")]
            assert len(outcomes) == len(set(outcomes))
            assert set.union(set(), *outcomes) == all_names
            assert all(0 < len(s) < len(all_names) and s < all_names for s in outcomes)
            assert len(set(map(len, outcomes))) == 1
            groups += 1
            members += len(all_names)
            kept += len(outcomes[0])
            choices += len(outcomes)
    assert groups == 15
    assert "BP_GameObjectLinker" not in repr(population.CATALOG)
    assert all(x not in repr(population.CATALOG) for x in ("DemonOverseer", "DownStair", "Painfulsteps"))
    print(f"{groups} groups, {members} candidate markers, {kept} retained, {choices} legal group outcomes.")


def review(events, match, generation):
    catalog = {(package, group): (names, choices.split(";"))
               for package, cases in population.CATALOG.items() for group, names, choices in cases}
    seen, observed, draws, issues = set(), set(), {}, []
    for line in events:
        tag, *pairs = line.split(" | ")
        if tag not in {"InfernoPopulation3745", "ActorEquipment3744"}:
            continue
        fields = dict(pair.split("=", 1) for pair in pairs)
        if fields.get("match") != match or fields.get("generation") != generation:
            continue
        level = fields.get("level", "")
        if tag == "ActorEquipment3744":
            level = fields.get("actor", "").split(":PersistentLevel.", 1)[0] + ":PersistentLevel"
        package = level.partition("_LevelInstance_")[0]
        if package in population.CATALOG:
            observed.add((package, level))
        if tag != "InfernoPopulation3745":
            continue
        group = fields["group"]
        key = (package, group)
        if key not in catalog:
            issues.append("unrecognized level/group")
            continue
        names, choices = catalog[key]
        keep = fields["keep"]
        if (level, group) in seen:
            issues.append(f"{group} repeated on the same stream")
        seen.add((level, group))
        if names != fields["members"] or keep not in choices:
            issues.append(f"{group} skipped or invalid selection")
        elif fields["removed"] != str(names.count(",") - keep.count(",")):
            issues.append(f"{group} incomplete exclusion")
        elif draws.setdefault(key, keep) != keep:
            issues.append(f"{group} selection changed after reload")
    missing = sum((level, group) not in seen for package, level in observed
                  for group, _, _ in population.CATALOG[package])
    return {"observedSupportedInstances": len(observed), "groupNotes": len(seen),
            "observedGroupsWithoutNotes": missing, "issues": issues,
            "selected": {p.split("/")[-1] + "/" + g: v for (p, g), v in draws.items()}}


def check_review():
    package, groups = next(iter(population.CATALOG.items()))
    group, members, choices = groups[0]
    first, second = choices.split(";")[:2]
    line = (f"InfernoPopulation3745 | match=m | generation=1 | level={package}_LevelInstance_1"
            f".Map:PersistentLevel | group={group} | members={members} | keep={first} | removed=2")
    retry = line.replace("Instance_1", "Instance_2")
    assert not review([line, retry], "m", "1")["issues"]
    assert review([line, line], "m", "1")["issues"]
    changed = retry.replace("keep=" + first, "keep=" + second)
    assert review([line, changed], "m", "1")["issues"] == [f"{group} selection changed after reload"]
    assert review([line.replace("removed=2", "removed=0")], "m", "1")["issues"]
    assert review([line], "m", "2")["groupNotes"] == 0


def check_session(run):
    base = ROOT / "runtime/runs"
    pattern = r"InventoryRoundtrip-\d{8}-\d{9}"
    if run == "latest":
        run = max(p.name for p in base.iterdir() if re.fullmatch(pattern, p.name) and p.is_dir())
    if not re.fullmatch(pattern, run):
        raise ValueError("Expected an archived InventoryRoundtrip session")

    def read(slot):
        return json.loads(subprocess.check_output([
            "node", "-e", "const bytes=require('fs').readFileSync(process.argv[1]);"
            "console.log(JSON.stringify(require('./framework/layout/slot.cjs').decodeSlot(bytes)));",
            str(base / run / slot)], cwd=ROOT))

    version, match, generation = read("DNDInfernoPlan3745.sav")[:3]
    assert version == "DND3745.I" and re.fullmatch("[0-9a-f]{32}", match) and generation.isdigit()
    events = read(f"actor-identity-{generation}-{match}.sav")
    report = review(events, match, generation)
    print(run, json.dumps(report, indent=2))
    if report["issues"] or report["observedGroupsWithoutNotes"] or not report["groupNotes"]:
        raise SystemExit("Group selection could not be confirmed from this archive.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", action="store_true", help="verify offline D-level map metadata")
    parser.add_argument("--run", help="review archived selection events for this session or latest")
    args = parser.parse_args()
    check_tables()
    check_review()
    if args.assets:
        check_assets()
    if args.run:
        check_session(args.run)
