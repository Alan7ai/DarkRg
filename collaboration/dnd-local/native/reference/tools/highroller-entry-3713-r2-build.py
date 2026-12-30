"""Build the direct Start-button route from the accepted 3712 executable."""

import importlib
import json
import os
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
base = importlib.import_module("highroller-entry-3713-build")
SOURCE = base.ROOT / "tools/highroller-entry-3713-r2.cpp"
HOOK = 0x63B70C5
ORIGINAL = 0x6D24C10
BEFORE = "e946db9600"


def main():
    output = base.EVIDENCE / "candidate-r2"
    build = importlib.import_module("ruins-3x3-build")
    offset = importlib.import_module("map-ui-3701-build").offset
    linker = importlib.import_module("build-ruins-sky-hr-client-3686")
    parent = base.PARENT.read_bytes()
    assert build.digest(parent) == base.PARENT_SHA
    catalog = base.CATALOG.read_bytes()
    assert build.digest(catalog) == base.CATALOG_SHA
    at = offset(parent, HOOK, 5)
    assert parent[at:at + 5].hex() == BEFORE
    assert HOOK + 5 + struct.unpack_from("<i", parent, at + 1)[0] == ORIGINAL

    output.mkdir()
    temp = output / "temp"
    temp.mkdir()
    os.environ.update(TEMP=str(temp), TMP=str(temp))
    (output / base.CATALOG.name).write_bytes(catalog)
    build.SOURCE = SOURCE
    obj = build.compile_object(output)

    image = bytearray(parent)
    symbol = "DndFixedStartHighRoller3713R2"
    linker.CALLS = ((HOOK, BEFORE, symbol),)
    report = linker.link(image, obj)
    image[at] = 0xE9
    patch = report["patches"][0]
    patch.update(after=image[at:at + 5].hex(), label=symbol)
    assert HOOK + 5 + struct.unpack_from("<i", image, at + 1)[0] == int(patch["entryRva"], 16)

    cursor = 0
    for start, end in report["changedFileRanges"]:
        assert cursor <= start and image[cursor:start] == parent[cursor:start]
        cursor = end
    assert cursor == len(image)
    r1_hook_at = offset(image, base.HOOK, len(base.BEFORE))
    assert image[r1_hook_at:r1_hook_at + len(base.BEFORE)] == base.BEFORE

    candidate = output / base.PARENT.name
    with candidate.open("xb") as file:
        file.write(image)
    assert candidate.read_bytes() == image
    linker.check_mapping(base.PARENT)
    linker.check_mapping(candidate)
    report.update(
        parent=base.PARENT.relative_to(base.ROOT).as_posix(), parentSHA256=base.PARENT_SHA,
        candidate=candidate.relative_to(base.ROOT).as_posix(), candidateSHA256=build.digest(image),
        sourceSHA256=build.digest(SOURCE.read_bytes()), catalogSHA256=base.CATALOG_SHA,
        originalStartRva=hex(ORIGINAL), tutorialEntryRva="0x6d82db0",
        payloadPositionIndependent=True, inheritedNativeRangesPreserved=True,
        mapping="SEC_IMAGE_NO_EXECUTE passed for parent and candidate",
        rollback=f"Select the unmodified accepted 3712 parent EXE {base.PARENT_SHA}.",
        clientAcceptance="pending manual local session", gameLaunched=False,
    )
    (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(candidate, report["candidateSHA256"], report["codeSHA256"])


if __name__ == "__main__":
    main()
