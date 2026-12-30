"""Retain the accepted R2 entry and select Lobby in local tutorial completion."""

import importlib
import json
import os
import struct
import sys

sys.dont_write_bytecode = True
base = importlib.import_module("highroller-entry-3713-build")
SOURCE = base.ROOT / "tools/highroller-entry-3713-r4-exit.cpp"
R2 = base.EVIDENCE / "candidate-r2"
R2_SHA = "9b55b23a0050dbf0b431aa1fabeb5e36b58128061fec9cf13c720f537fe94812"
EXIT_CALL = 0x66B5DDF
EXIT_BEFORE = "e89c0d6d00"


def main():
    output = base.EVIDENCE / "candidate-r4"
    build = importlib.import_module("ruins-3x3-build")
    offset = importlib.import_module("map-ui-3701-build").offset
    linker = importlib.import_module("build-ruins-sky-hr-client-3686")
    r2_path = R2 / "DungeonCrawler.exe"
    parent = r2_path.read_bytes()
    r2 = json.loads((R2 / "verification.json").read_bytes())
    assert build.digest(parent) == r2["candidateSHA256"] == R2_SHA
    assert r2["parentSHA256"] == base.PARENT_SHA and r2["tutorialEntryRva"] == "0x6d82db0"
    at = offset(parent, EXIT_CALL, 5)
    assert parent[at:at + 5].hex() == EXIT_BEFORE
    assert EXIT_CALL + 5 + struct.unpack_from("<i", parent, at + 1)[0] == 0x6D86B80

    output.mkdir()
    temp = output / "temp"
    temp.mkdir()
    os.environ.update(TEMP=str(temp), TMP=str(temp))
    build.SOURCE = SOURCE
    obj = build.compile_object(output)

    image = bytearray(parent)
    symbol = "DndFixedHighRollerExitMode3713R4"
    linker.CALLS = ((EXIT_CALL, EXIT_BEFORE, symbol),)
    report = linker.link(image, obj)
    patch = report["patches"][0]
    patch["label"] = symbol
    assert EXIT_CALL + 5 + struct.unpack_from("<i", image, at + 1)[0] == int(patch["entryRva"], 16)
    cursor = 0
    for start, end in report["changedFileRanges"]:
        assert cursor <= start and image[cursor:start] == parent[cursor:start]
        cursor = end
    assert cursor == len(image)
    entry_rva, entry_size = int(r2["codeRva"], 16), r2["codeBytes"]
    entry_at = offset(image, entry_rva, entry_size)
    assert build.digest(image[entry_at:entry_at + entry_size]) == r2["codeSHA256"]

    candidate = output / r2_path.name
    with candidate.open("xb") as file:
        file.write(image)
    assert candidate.read_bytes() == image
    linker.check_mapping(r2_path)
    linker.check_mapping(candidate)
    report.update(
        patches=[*r2["patches"], patch],
        parent=base.PARENT.relative_to(base.ROOT).as_posix(), parentSHA256=base.PARENT_SHA,
        immediateParent=r2_path.relative_to(base.ROOT).as_posix(), immediateParentSHA256=R2_SHA,
        candidate=candidate.relative_to(base.ROOT).as_posix(), candidateSHA256=build.digest(image),
        sourceSHA256=build.digest(SOURCE.read_bytes()), entrySourceSHA256=r2["sourceSHA256"],
        entryPayload={key: r2[key] for key in ("codeRva", "codeBytes", "codeSHA256")},
        originalStartRva=r2["originalStartRva"], tutorialEntryRva=r2["tutorialEntryRva"], tutorialEntryMode=2,
        tutorialLocalExitMode=3, payloadPositionIndependent=True, inheritedNativeRangesPreserved=True,
        mapping="SEC_IMAGE_NO_EXECUTE passed for R2 and R4",
        rollback=f"Select exact R2 {R2_SHA}, or accepted 3712 base {base.PARENT_SHA}.",
        clientAcceptance="pending manual entry and lobby-return confirmation", gameLaunched=False,
    )
    report["changedFileRangesAgainstImmediateParent"] = report.pop("changedFileRanges")
    (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(candidate, report["candidateSHA256"], report["codeSHA256"])


if __name__ == "__main__":
    main()
