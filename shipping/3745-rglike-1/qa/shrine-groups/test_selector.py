"""Exercise the native shrine and chest selector against both censuses and V2 rows."""
from collections import Counter
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
NATIVE = HERE.parents[1] / "framework/native"
ZIG = HERE.parents[3] / "tools/portable/zig-x86_64-windows-0.14.1/zig.exe"


def fixtures():
    census = json.loads((HERE / "groups.json").read_bytes())
    chests = json.loads((HERE.parent / "chest-groups/groups.json").read_bytes())
    resources = json.loads((HERE.parent / "grade-rows/grade-rows.json").read_bytes())["resources"]
    names = {}

    def name(text):
        return names.setdefault(text, len(names) + 1) if text else 0

    def leaves(members):
        for member in members:
            if "children" in member:
                yield from leaves(member["children"])
            elif member["kind"]:
                yield member
            else:
                assert member["class"] != "BP_GameSpawner"

    rows, seen, kinds = [], set(), {}
    selected, overlaps = {}, set()
    counts = Counter()
    for entry in census + chests:
        members = entry["candidates"]
        is_chest_map = "spreadCm" in entry
        parent = entry["parent"]
        distance = max(math.dist(a["xyz"], b["xyz"]) for a in members for b in members)
        if is_chest_map:
            # Independently verify the reviewed same-site groups in this census.
            target = bool(parent and parent["class"] == "BP_GameSpawnerGroup"
                          and len(members) > 1 and distance < 100
                          and all(m["class"] == "BP_GameSpawner" for m in members))
            assert target == (entry["classification"] in ("shared", "mixed"))
        else:
            target = entry["classification"] == "shared" or (
                entry["classification"] == "mixed" and distance <= 7)
        group = -1
        if target:
            key = entry["path"], parent["index"]
            signature = [(m["name"], m["index"], m["kind"]) for m in members]
            if key in selected:
                assert is_chest_map and key not in overlaps and selected[key] == signature
                overlaps.add(key)
                continue
            group = len(selected)
            selected[key] = signature
        for j, member in enumerate(leaves(members)):
            marker = entry["path"], member["name"]
            assert marker not in seen, marker
            seen.add(marker)
            base, suffix = member["name"].rsplit("_", 1)
            number = int(suffix) + 1
            assert number == member["number"]
            actor = name(base) | (number << 32)
            kind = kinds.setdefault(member["kind"], len(kinds)) if target else 0
            if "Chest" in member["kind"] or "Coffer" in member["kind"]:
                counts["selected" if target else "excluded"] += 1
            if target:
                counts["points"] += 1
            for row in resources[member["kind"]]["rows"]:
                if target:
                    assert not row["lookup"]
                    if row["monster"]:
                        counts["mimic" if "Mimic" in row["monster"] else "monster"] += 1
                    elif not row["props"]:
                        assert row["loot"] == "ID_LootDropGroup_Trinkets"
                        counts["loose"] += 1
                    elif not row["loot"]:
                        counts["shrine"] += 1
                    else:
                        counts["hoard" if "Hoard" in row["props"] else "chest"] += 1
                values = (group, j, kind, name(entry["path"]), actor,
                          name(row["loot"]), name(row["monster"]), name(row["props"]))
                rows.append("    {%d,%d,%d,%d,%dULL,%d,%d,%d}," % values)
    assert len(selected) == 46 and len(overlaps) == 3
    assert counts == dict(points=107, selected=11, excluded=1569, shrine=92, chest=46,
                          mimic=37, monster=16, loose=2, hoard=1), counts
    strings = ",\n".join("    u" + json.dumps(key) for key in names)
    return ("static const char16_t* const names[] = {\n" + strings +
            "\n};\nstatic const Fixture cases[] = {\n" + "\n".join(rows) + "\n};\n")


def run():
    with tempfile.TemporaryDirectory(prefix="shrine-selector-") as tmp:
        work = Path(tmp)
        (work / "fixtures.inc").write_text(fixtures(), encoding="utf-8")
        env = dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(work / "cache"),
                   ZIG_GLOBAL_CACHE_DIR=str(work / "global-cache"))
        exe = work / "selector.exe"
        subprocess.run([ZIG, "cc", "-x", "c++", "-std=c++17", "-O2",
                        "-fno-exceptions", "-fno-rtti", "-Wall", "-Wextra", "-Werror",
                        "-I", NATIVE, "-I", work, HERE / "test_selector.cpp", "-o", exe],
                       cwd=work, env=env, check=True)
        subprocess.run([exe], cwd=work, check=True)


if __name__ == "__main__":
    run()
