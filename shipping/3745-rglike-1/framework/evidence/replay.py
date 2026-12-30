"""Replay the sealed 3743 transition, registry, and process observations."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
IDENTITY = ("Pawn", "Controller", "PlayerState", "ASC")
STAGES = ("ruins-leave", "room-arrive", "room-stable", "room-leave", "crypt-arrive")


class Archive:
    def __init__(self):
        refs = json.loads(subprocess.check_output([
            "node", "-e", "const {archive,run,repeat,profile}=require('./framework/evidence/baselines.cjs');"
            "console.log(JSON.stringify({archive,run,repeat,profile}));"
        ], cwd=ROOT, text=True, encoding="utf-8"))
        self.directory = ROOT / refs["archive"]
        self.run = refs["run"]
        self.repeat = refs["repeat"]
        self.profile = refs["profile"]
        self.hashes = json.loads((self.directory / "files.json").read_text(encoding="utf-8-sig"))

    def read(self, name):
        data = (self.directory / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != self.hashes.get(name):
            raise ValueError(f"Missing or changed archived evidence: {name}")
        return data

    def json(self, name):
        return json.loads(self.read(name).decode("utf-8-sig"))

    def jsonl(self, name):
        return [json.loads(line) for line in self.read(name).decode("utf-8-sig").splitlines() if line.strip()]


def transition(events):
    samples = []
    current = None
    for event in events:
        if event.startswith("@"):
            name, seconds = event[1:].split(" ", 1)
            clock = float(seconds)
            if name not in STAGES or not math.isfinite(clock):
                raise ValueError(f"Invalid transition stage: {event}")
            current = {"stage": name, "seconds": clock}
            samples.append(current)
        elif current is not None:
            field, _, value = event.partition("=")
            if field in IDENTITY:
                if field in current:
                    raise ValueError(f"Duplicate identity field: {field}")
                current[field] = value
    if tuple(sample["stage"] for sample in samples) != STAGES:
        raise ValueError("Incomplete or out-of-order transition stages")
    if any(a["seconds"] > b["seconds"] for a, b in zip(samples, samples[1:])):
        raise ValueError("Transition clock regressed")
    for field in IDENTITY:
        seen = {sample.get(field) for sample in samples}
        if len(seen) != 1 or seen & {None, "", "None"}:
            raise ValueError(f"Unconfirmed identity throughout transition: {field}")
    room_seconds = samples[3]["seconds"] - samples[2]["seconds"]
    if room_seconds < 29.999:
        raise ValueError("Transit room departed before its recorded deadline")
    return {
        "identity": {field: samples[0][field].rsplit(":PersistentLevel.", 1)[-1] for field in IDENTITY},
        "cryptArrivalClock": samples[-1]["seconds"],
        "roomSecondsAfterStable": round(room_seconds, 3),
    }


def summarize_registry(rows):
    if not rows:
        raise ValueError("Missing registry snapshots")
    matches = {row["matchId"] for row in rows if row["status"] == "same_round_registry"}
    generations = {row["registry"]["round"] for row in rows}
    capacities = {row["registry"]["capacity"] for row in rows}
    if len(matches) != 1 or len(generations) != 1 or len(capacities) != 1:
        raise ValueError("Registry samples do not belong to one match, generation, and capacity")
    if any(row["status"] != "same_round_registry" or row["matchId"] not in matches for row in rows):
        raise ValueError("Uncorroborated registry sample")
    return {
        "matchId": matches.pop(), "registryRound": generations.pop(), "capacity": capacities.pop(),
        "milestoneOccupancy": {milestone: row["registry"]["count"] for row in rows for milestone in row["milestones"]},
        "peakSampledOccupancy": max(row["registry"]["count"] for row in rows),
        "peakSampledOverflow": max(row["registry"]["overflow"] for row in rows),
        "peakSampledInvalidated": max(row["registry"]["invalidated"] for row in rows),
        "lastSampleUtc": rows[-1]["capturedUtc"],
        "roundTotals": None,
    }


def summarize_appearance(events, arrival_clock):
    rows = []
    for event in events:
        if not event.startswith("CryptMonsterAppearance="):
            continue
        actor, *fields = event.partition("=")[2].split(" | ")
        rows.append((actor, dict(field.split("=", 1) for field in fields)))
    catacomb = [(actor, fields) for actor, fields in rows if "/Catacomb/" in fields["level"]]
    guard = [(actor, fields) for actor, fields in catacomb if "SkeletonGuardman" in fields["class"]]
    shield_attack = {(actor, fields["time"]) for actor, fields in guard if "AM_Shield_Attack" in fields["montage"]}
    return {
        "samples": len(rows),
        "distinctSampledActors": len({actor for actor, _ in rows}),
        "distinctSampledTutorialDummies": len({actor for actor, fields in rows
                                                if fields["class"] == "DCTutorialDummyCharacterBase"}),
        "catacombActors": len({actor for actor, _ in catacomb}) if catacomb else None,
        "catacombGuards": len({actor for actor, _ in guard}) if catacomb else None,
        "guardShieldAttackSamples": len(shield_attack) if catacomb else None,
        "secondsAfterArrivalAtLastSample": round(max(float(fields["time"]) for _, fields in rows) - arrival_clock, 3)
        if rows else None,
        "wholeFloorSubstitutionCount": None, "audio": None,
    }


def replay():
    archive = Archive()
    sys.dont_write_bytecode = True
    source = ROOT / "research/lower-floor-3743"
    sys.path.insert(0, str(source))
    try:
        verifier = runpy.run_path(str(source / "verify_round.py"))
    finally:
        sys.path.pop(0)
    read_events = verifier["baseline"]["read_events"]
    run = archive.run
    archive.read(run + "/layout-source-1.bin")
    archive.read(run + "/layout-source-2.bin")
    cleanup = {row["matchId"]: row for row in archive.jsonl(run + "/match-cleanup.json")}
    final = archive.json(run + "/final-receipt.json")
    courier = archive.json(run + "/courier-journal-receipt.json")
    native = archive.json(run + "/escape-call-observation.json")
    exit_report = archive.json("runtime/runs/FirewallStartup-20261211-234628/result.json")
    rounds = []
    inputs = (
        (run + "/crypt-transit-3743.sav", run + "/crypt-monster-registry.jsonl", run),
        (archive.profile + "/DNDCryptTransit3728.sav", run + "/" + archive.repeat + "/crypt-monster-registry.jsonl",
         run + "/" + archive.repeat),
    )
    for slot, registry_log, layout_directory in inputs:
        events = read_events(archive.read(slot))
        transfer = transition(events)
        streams = verifier["verify_streams"](events)
        generation = verifier["verify_saved_layout"](events, archive.directory / layout_directory)
        registry = summarize_registry(archive.jsonl(registry_log))
        match = registry["matchId"]
        if str(generation) != streams["layoutGeneration"] or generation != registry["registryRound"]:
            raise ValueError(f"Inconsistent layout and sampled registry generation for {match}")
        extracted = final["matchId"] == match
        backend = cleanup[match]
        if extracted and (backend["state"] != "extracted" or courier["matchId"] != match):
            raise ValueError(f"Inconsistent extraction and courier receipts for {match}")
        native_accepted = all(native[field] == 1 for field in
                              ("calls", "completed", "accepted", "accountMatches", "selectedCurrentPawn")) if extracted else None
        transfer.update(layoutGeneration=generation, publishedLayoutMatches=True,
                        ruinsStreamsRemoved=streams["unloadedRuinsInstances"],
                        removedTransitRoom=streams["removedTransitRoom"], cryptExitAttachmentVerified=True)
        rounds.append({
            "matchId": match, "characterIdInFinalReceipt": final["characterId"] if extracted else None,
            "slotAssociation": "archived-run-slot" if extracted else "profile-slot-correlated-by-layout-and-registry-generation",
            "transfer": transfer, "registry": registry,
            "appearance": summarize_appearance(events, transfer["cryptArrivalClock"]),
            "nativeEscapeAccepted": native_accepted, "courierSealed": courier["sealed"] if extracted else None,
            "backendState": backend["state"], "characterUnchangedAtCleanup": backend["characterUnchanged"],
            "crashVerifiedForMatch": None,
        })
    return {
        "rounds": rounds,
        "clientExit": {
            "pid": exit_report["Pid"], "code": exit_report["ExitCode"],
            "hex": f"0x{exit_report['ExitCode'] & 0xffffffff:08X}",
            "accessViolation": exit_report["ExitCode"] == -1073741819,
            "matchId": None, "exitedDuringCryptActivity": None, "cause": None,
        },
        "certainty": [
            "Ruins stream removals are verified by exact instance and saved layout. Actor registry samples are aggregate milestones.",
            "The profile transition save has no match ID. Its second-round association comes from layout generation 2 and the archived run's registry generation 2.",
            "The process result records an access violation but has no match ID or dated exit event. The second match has an explicit backend abort.",
            "Appearance counts describe nearby samples. Substitution causality and audio were not captured. The last sample offset is not an exit timestamp.",
        ],
    }


class ReplayTests(unittest.TestCase):
    def test_archived_rounds(self):
        result = replay()
        first, second = result["rounds"]
        self.assertNotEqual(first["matchId"], second["matchId"])
        self.assertNotEqual(first["transfer"]["identity"]["Pawn"], second["transfer"]["identity"]["Pawn"])
        self.assertEqual([row["transfer"]["layoutGeneration"] for row in result["rounds"]], [1, 2])
        self.assertEqual([row["transfer"]["ruinsStreamsRemoved"] for row in result["rounds"]], [73, 73])
        self.assertEqual([row["registry"]["peakSampledOccupancy"] for row in result["rounds"]], [512, 477])
        self.assertEqual([row["registry"]["peakSampledOverflow"] for row in result["rounds"]], [50, 0])
        self.assertIsNone(second["registry"]["roundTotals"])
        self.assertEqual(first["appearance"]["distinctSampledTutorialDummies"], 6)
        self.assertEqual(first["appearance"]["catacombGuards"], 6)
        self.assertIsNone(second["appearance"]["catacombGuards"])
        self.assertTrue(first["nativeEscapeAccepted"])
        self.assertEqual(second["backendState"], "aborted")
        self.assertEqual(result["clientExit"]["hex"], "0xC0000005")
        self.assertIsNone(result["clientExit"]["matchId"])
        self.assertIsNone(second["crashVerifiedForMatch"])

    def test_incomplete_transfer_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            transition(["@ruins-leave 0.0"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    arguments = parser.parse_args()
    if arguments.self_test:
        unittest.main(argv=[sys.argv[0]])
    else:
        print(json.dumps(replay(), indent=2))
