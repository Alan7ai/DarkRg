"""Build the isolated native jeweler candidate from the exact accepted 3710 image."""

import argparse
import hashlib
import importlib
import json
import os
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools/affix-rework-3711-native.cpp"
PARENT = ROOT / "runtime/map-ui-3707-materials/DungeonCrawler.exe"
PARENT_SHA = "19ac0086f134c7b03164851a504e2e27887e1ba5e72160cb06124d46e5d62c40"
EVIDENCE = ROOT / "research/evidence/affix-rework-3711/client"
SITES = (
    (0x2C9E570, "e81bd1d51290", "DndFixedAffixRegister", 0xE8),
    (0x6CBC44A, "e821860000", "DndFixedAffixPlaced", 0xE8),
    (0x6CBB180, "48895c2408", "DndFixedIgnoreOldSocket", 0xE9),
    (0x6C85C0F, "e86ce2e9ff", "DndFixedAffixLabel", 0xE8),
    (0x6CC652D, "e83e9ea9ff", "DndFixedAffixRequirements", 0xE8),
    (0x6CB8CA3, "e8a8f3a6ff", "DndFixedAffixConfirmGate", 0xE8),
    (0x6CB8D66, "e86581abff", "DndFixedAffixDispatch", 0xE8),
    (0x6771179, "e892e4fdff", "DndFixedAffixValidate", 0xE8),
    (0x67711D7, "e864746300", "DndFixedAffixWire", 0xE8),
)
RAW_PATCHES = (
    (0x6CBAE3D, "c6815b07000000", "fe895b07000090", "ConsumeOnePendingFamily"),
)
RESERVE_UNWIND = True
INCLUDE_ART = False
ROLLBACK = "Use the exact 3710 EXE and remove the optional 3711 material overlay and Tags INI."


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sections(image):
    pe, = struct.unpack_from("<I", image, 60)
    optional_size, = struct.unpack_from("<H", image, pe + 20)
    count, = struct.unpack_from("<H", image, pe + 6)
    return {
        name.rstrip(bytes(1)): (size, rva, raw_size, raw)
        for index in range(count)
        for name, size, rva, raw_size, raw in (
            struct.unpack_from("<8s4I", image, pe + 24 + optional_size + index * 40),
        )
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="candidate")
    args = parser.parse_args()
    if not args.name.startswith("candidate") or not all(c.isascii() and (c.isalnum() or c == "-") for c in args.name):
        parser.error("Use a new candidate directory name")
    output = EVIDENCE / args.name
    parent = PARENT.read_bytes()
    assert sha(parent) == PARENT_SHA
    output.mkdir()
    temp = output / "temp"
    temp.mkdir()
    os.environ.update(TEMP=str(temp), TMP=str(temp))

    registry = importlib.import_module("affix-rework-3711-registry")
    registry_bytes = registry.SOURCE.read_bytes()
    operations = registry.load_registry(registry_bytes)
    header = output / "affix-rework-3711-operations.hpp"
    header.write_text(registry.cpp_registry(operations, include_art=INCLUDE_ART), encoding="utf-8")

    compiler = importlib.import_module("ruins-3x3-build")
    compiler.SOURCE = SOURCE
    obj = compiler.compile_object(output)
    reserve = importlib.import_module("ruins-2x2-build-3694").reserve_unwind_file_space
    linker = importlib.import_module("build-ruins-sky-hr-client-3686")
    offset = importlib.import_module("map-ui-3701-build").offset
    prepared, growth = reserve(parent) if RESERVE_UNWIND else (parent, {"bytes": 0, "reusedPadding": True})
    image = bytearray(prepared)
    linker.CALLS = tuple((rva, before[:10], label) for rva, before, label, _ in SITES)
    for rva, before, _, _ in SITES:
        expected = bytes.fromhex(before)
        for source in (parent, prepared):
            at = offset(source, rva, len(expected))
            assert source[at:at + len(expected)] == expected

    report = linker.link(image, obj)
    for patch, (rva, before, label, opcode) in zip(report["patches"], SITES, strict=True):
        at = patch["fileOffset"]
        length = len(before) // 2
        image[at] = opcode
        if length == 6:
            image[at + 5] = 0x90
            report["changedFileRanges"].append((at + 5, at + 6))
        target = rva + 5 + struct.unpack_from("<i", image, at + 1)[0]
        assert target == int(patch["entryRva"], 16)
        patch.update(before=before, after=image[at:at + length].hex(), label=label)
    for rva, before, after, label in RAW_PATCHES:
        length = len(before) // 2
        at = offset(image, rva, length)
        assert parent[offset(parent, rva, length):offset(parent, rva, length) + length].hex() == before
        assert image[at:at + length].hex() == before and len(after) == len(before)
        image[at:at + length] = bytes.fromhex(after)
        report["patches"].append({"rva": hex(rva), "fileOffset": at, "before": before, "after": after, "label": label})
        report["changedFileRanges"].append((at, at + length))

    report["changedFileRanges"].sort()
    cursor = 0
    for start, end in report["changedFileRanges"]:
        assert cursor <= start and image[cursor:start] == prepared[cursor:start]
        cursor = end
    assert cursor == len(image)
    before_sections, after_sections = sections(parent), sections(image)
    assert all(before_sections[name] == after_sections[name] for name in before_sections if name not in (b".dnim", b".fixdn"))
    assert any(rva <= 0x14570800 and 0x14570800 + 56 <= rva + size
               for name, (size, rva, _, _) in before_sections.items() if name not in (b".dnim", b".fixdn"))
    before_size, before_rva, _, before_offset = before_sections[b".fixdn"]
    _, after_rva, _, after_offset = after_sections[b".fixdn"]
    assert before_rva == after_rva
    assert image[after_offset:after_offset + before_size] == parent[before_offset:before_offset + before_size]
    original_getter = offset(image, 0x6B1EBB8, 5)
    assert image[original_getter:original_getter + 5].hex() == "e8e3cbfeff"

    candidate = output / "DungeonCrawler.exe"
    candidate.write_bytes(image)
    assert sha(candidate.read_bytes()) == sha(image)
    linker.check_mapping(PARENT)
    linker.check_mapping(candidate)
    report.update(
        parent=str(PARENT.relative_to(ROOT)), parentSHA256=PARENT_SHA,
        candidate=str(candidate.relative_to(ROOT)), candidateSHA256=sha(image),
        sourceSHA256=sha(SOURCE.read_bytes()), unwindGrowth=growth,
        operationRegistry={"file": str(registry.SOURCE.relative_to(ROOT)), "sha256": sha(registry_bytes),
                           "headerSHA256": sha(header.read_bytes()), "operations": [row["operationId"] for row in operations]},
        mapTraceSidecar={"rva": "0x14570800", "bytes": 56, "sectionMappingPreserved": True},
        affixTrace={"file": "affix-jeweler-3711.bin", "record": "4 little-endian uint32: 0x314A4641, stage, flags, count"},
        mapping="SEC_IMAGE_NO_EXECUTE passed for parent and candidate",
        rollback=ROLLBACK,
        clientAcceptance="pending controlled manual session",
    )
    (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(candidate, report["candidateSHA256"])


if __name__ == "__main__":
    main()
