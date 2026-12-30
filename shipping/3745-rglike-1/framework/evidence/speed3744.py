"""Compare recorded dungeon and real clocks without starting a client."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import runpy
import statistics
import sys


ROOT = Path(__file__).resolve().parents[2]
RANGE = runpy.run_path(str(ROOT / "tools/read-range-3721.py"))["read_windows"]
TRANSIT = runpy.run_path(str(ROOT / "research/lower-floor-3728/verify_round.py"))["read_events"]
STAGES = {"ruins-leave", "room-arrive", "room-stable", "room-leave", "crypt-arrive"}
ATTRIBUTES = (
    "MoveSpeedBase", "MoveSpeed", "MoveSpeedWithModifier", "ActionSpeed",
    "ItemEquipSpeed", "SpellCastingSpeed", "RegularInteractionSpeedBase",
    "RegularInteractionSpeed", "MagicalInteractionSpeed",
)


def timestamp(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def modified(path):
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Non-finite observation {value}")
    return result


def range_clocks(rows, arrival):
    if len(rows) < 2:
        raise ValueError("The range journal contains fewer than two samples")
    samples = [(number(row["WorldTime"]), number(row["RealTime"])) for row in rows]
    offsets = [real - world for world, real in samples]
    intervals = []
    for (world_before, real_before), (world, real) in zip(samples, samples[1:]):
        real_delta, world_delta = real - real_before, world - world_before
        if real_delta <= 0 or world_delta < 0:
            raise ValueError("The range clock regressed or the real clock repeated")
        intervals.append((world_delta / real_delta, world, real))
    min_ratio = min(intervals)
    max_ratio = max(intervals)
    return {
        "samples": len(samples),
        "phaseCoverage": ("after-crypt-arrival" if samples[0][0] >= arrival else
                          "through-crypt-arrival" if samples[-1][0] >= arrival else "before-crypt-arrival"),
        "worldStart": samples[0][0],
        "worldEnd": samples[-1][0],
        "realStart": samples[0][1],
        "realEnd": samples[-1][1],
        "worldSecondsPerRealSecond": (samples[-1][0] - samples[0][0]) / (samples[-1][1] - samples[0][1]),
        "adjacentRatioMedian": statistics.median(ratio for ratio, _, _ in intervals),
        "adjacentRatioMin": {"ratio": min_ratio[0], "endWorldSeconds": min_ratio[1]},
        "adjacentRatioMax": {"ratio": max_ratio[0], "endWorldSeconds": max_ratio[1]},
        "maximumAdjacentDeviationPercent": 100 * max(abs(min_ratio[0] - 1), abs(max_ratio[0] - 1)),
        "worldVsRealOffsetSpreadSeconds": max(offsets) - min(offsets),
    }


def parse_transit(events):
    stages = {}
    action_rows = []
    current = None
    for event in events:
        if event.startswith("@"):
            stage, seconds = event[1:].split(" ", 1)
            current = None
            if stage in STAGES:
                if stage in stages:
                    raise ValueError(f"Duplicate transition stage {stage}")
                current = stages[stage] = {"worldSeconds": number(seconds), "attributes": {}}
            continue
        key, _, value = event.partition("=")
        if key == "ActionMontage3744":
            subject, *fields = value.split(" | ")
            sample = {"subject": subject}
            for field in fields:
                name, separator, datum = field.partition("=")
                if not separator:
                    raise ValueError(f"Malformed action observation {field}")
                sample[name] = datum if name in ("actor", "montage") else number(datum)
            action_rows.append(sample)
        elif current is not None and key.startswith("DCAttributeSet."):
            attribute = key.split(".", 1)[1]
            if attribute in ATTRIBUTES:
                current["attributes"][attribute] = number(value)
    if "ruins-leave" not in stages or "crypt-arrive" not in stages:
        raise ValueError("The transit journal lacks a completed Ruins to Crypt transfer")
    times = [stage["worldSeconds"] for stage in stages.values()]
    if times != sorted(times):
        raise ValueError("Transition clock regressed")
    return stages, action_rows


def registry_clocks(inventory, stages):
    entry = read_json(inventory / "entry-request.json")
    before = timestamp(entry["capture"]["capturedAt"])
    end = timestamp(read_json(inventory / "inventory-controller-status.json")["Utc"])
    match = entry["matchId"]
    markers = {}
    registry = inventory / "crypt-monster-registry.jsonl"
    if registry.exists():
        for line in registry.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("status") != "same_round_registry" or row.get("matchId") != match:
                continue
            saved, captured = (timestamp(row[field]) for field in ("saveModifiedUtc", "capturedUtc"))
            if before <= saved <= captured <= end:
                for marker in row["milestones"]:
                    markers.setdefault(marker, saved)
    report = {"matchId": match, "firstRegistrySaveUtc": {key: value.isoformat() for key, value in markers.items()}}
    if {"RuinsTransit", "CryptArrival"} <= markers.keys():
        real_delta = (markers["CryptArrival"] - markers["RuinsTransit"]).total_seconds()
        if real_delta > 0:
            world_delta = stages["crypt-arrive"]["worldSeconds"] - stages["ruins-leave"]["worldSeconds"]
            report.update(transitionWorldSeconds=world_delta, registryWriteIntervalSeconds=real_delta,
                          worldSecondsPerRegistryWriteSecond=world_delta / real_delta)
    return report, before, end


def run_report(save, inventory=None):
    transit = save / "DNDCryptTransit3728.sav"
    sampling = save / "DNDRange3721.sav"
    stages, action_rows = parse_transit(TRANSIT(transit.read_bytes()))
    arrival = stages["crypt-arrive"]["worldSeconds"]
    report = {
        "saveDirectory": str(save),
        "transitSavedUtc": modified(transit).isoformat(),
        "rangeSavedUtc": modified(sampling).isoformat(),
        "stages": stages,
        "clock": range_clocks(RANGE(sampling.read_bytes()), arrival),
        "actionObservations": action_rows,
    }
    if inventory is not None:
        report["inventory"], before, end = registry_clocks(inventory, stages)
        for path in (transit, sampling):
            if not before <= modified(path) <= end:
                raise ValueError(f"{path.name} was last saved outside the inventory session")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("save", type=Path, help="Client SaveGames directory")
    parser.add_argument("inventory", type=Path, help="InventoryRoundtrip run directory")
    parser.add_argument("--baseline", type=Path, action="append", default=[], help="Optional comparison SaveGames directory")
    args = parser.parse_args()
    try:
        result = run_report(args.save, args.inventory)
        if args.baseline:
            result["baselines"] = [run_report(path) for path in args.baseline]
        print(json.dumps(result, indent=2, ensure_ascii=True, allow_nan=False))
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
