"""Build the isolated single-player High Roller Ruins entry on accepted 3712."""

import importlib
import json
import os
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "research/evidence/highroller-entry-3713/client"
PARENT = ROOT / "research/evidence/craft-stones-3712/client/candidate-popup-r1/DungeonCrawler.exe"
PARENT_SHA = "56aa2825ab012b959aa94d58f3065ff60d84e63289ec754be55bf5e1ef756bf3"
SOURCE = ROOT / "tools/highroller-entry-3713.cpp"
CATALOG = ROOT / "runtime/map-ui-3701-repeat-r2/round-catalog.generated.inc"
CATALOG_SHA = "5a0b8fbe931d4c794235f6c425831a54da39165dec79c597ac0fb4599887f9f8"
HOOK = 0x6D05050
ORIGINAL_CALL = 0x6D05053
AFTER_WRAPPER_CALL = 0x6D0505B
ORIGINAL_SUCCESS = 0x6D05069
ORIGINAL_RETURN = 0x6D05277
BEFORE = bytes.fromhex("488bcbe8e8030000488bcb84c0750ae88c410200e90e020000")


def main():
    output = EVIDENCE / "candidate-r1"
    build = importlib.import_module("ruins-3x3-build")
    offset = importlib.import_module("map-ui-3701-build").offset
    linker = importlib.import_module("build-ruins-sky-hr-client-3686")
    parent = PARENT.read_bytes()
    assert build.digest(parent) == PARENT_SHA
    accepted = json.loads((ROOT / "runtime/craft-stones-3712/accepted.json").read_bytes())
    assert accepted["ExecutableSHA256"] == PARENT_SHA
    manifest = json.loads((ROOT / accepted["Manifest"]).read_bytes())
    assert ROOT / manifest["client"]["path"] == PARENT
    catalog = CATALOG.read_bytes()
    assert build.digest(catalog) == CATALOG_SHA
    at = offset(parent, HOOK, len(BEFORE))
    assert parent[at:at + len(BEFORE)] == BEFORE

    output.mkdir()
    temp = output / "temp"
    temp.mkdir()
    os.environ.update(TEMP=str(temp), TMP=str(temp))
    (output / CATALOG.name).write_bytes(catalog)
    build.SOURCE = SOURCE
    obj = build.compile_object(output)

    image = bytearray(parent)
    linker.CALLS = ((ORIGINAL_CALL, BEFORE[3:8].hex(), "DndFixedStartSoloHighRoller3713"),)
    report = linker.link(image, obj)
    target = int(report["patches"][0]["entryRva"], 16)
    # Standard MS x64 call on the original aligned stack. AL=0 continues
    # into the untouched native success block. AL=1 uses the native return.
    after = bytes.fromhex("488bcb488bd6e8") + struct.pack("<i", target - AFTER_WRAPPER_CALL)
    after += bytes.fromhex("488bcb84c00f85")
    after += struct.pack("<i", ORIGINAL_RETURN - (HOOK + len(after) + 4))
    after += b"\x90" * (ORIGINAL_SUCCESS - HOOK - len(after))
    assert len(after) == len(BEFORE) == ORIGINAL_SUCCESS - HOOK
    image[at:at + len(after)] = after
    report["patches"] = [{
        "rva": hex(HOOK), "fileOffset": at, "before": BEFORE.hex(), "after": after.hex(),
        "entryRva": hex(target), "label": "DndFixedStartSoloHighRoller3713",
    }]
    prior_call_span = (at + ORIGINAL_CALL - HOOK, at + ORIGINAL_CALL - HOOK + 5)
    report["changedFileRanges"].remove(prior_call_span)
    report["changedFileRanges"].append((at, at + len(after)))
    report["changedFileRanges"].sort()
    cursor = 0
    for start, end in report["changedFileRanges"]:
        assert cursor <= start and image[cursor:start] == parent[cursor:start]
        cursor = end
    assert cursor == len(image)
    assert AFTER_WRAPPER_CALL + struct.unpack_from("<i", after, 7)[0] == target
    assert HOOK + 22 + struct.unpack_from("<i", after, 18)[0] == ORIGINAL_RETURN

    candidate = output / PARENT.name
    with candidate.open("xb") as file:
        file.write(image)
    assert candidate.read_bytes() == image
    linker.check_mapping(PARENT)
    linker.check_mapping(candidate)
    report.update(
        parent=PARENT.relative_to(ROOT).as_posix(), parentSHA256=PARENT_SHA,
        candidate=candidate.relative_to(ROOT).as_posix(), candidateSHA256=build.digest(image),
        sourceSHA256=build.digest(SOURCE.read_bytes()), catalogSHA256=CATALOG_SHA,
        originalSuccessRva=hex(ORIGINAL_SUCCESS), originalReturnRva=hex(ORIGINAL_RETURN),
        payloadPositionIndependent=True, inheritedNativeRangesPreserved=True,
        mapping="SEC_IMAGE_NO_EXECUTE passed for parent and candidate",
        rollback=f"Select the unmodified accepted 3712 parent EXE {PARENT_SHA}.",
        clientAcceptance="pending manual local session", gameLaunched=False,
    )
    (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(candidate, report["candidateSHA256"], report["codeSHA256"])


if __name__ == "__main__":
    main()
