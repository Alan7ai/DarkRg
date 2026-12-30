"""Build opt-in local 3661 candidates without the tutorial nickname mask."""
import hashlib
import json
import struct
from pathlib import Path


RUNTIME = Path(__file__).resolve().parents[1] / "runtime"
BASES = (
    ("3661-fixed-ruins-spawnfix", "b17fb990bfa8bd194ffcb5a8999a95db0d5b540106d21a85f8168eabc6b3e588",
     "3661-selected-character-name"),
    ("pedestal-blue-20261108-v2", "a0f56e879ab2f782fe764fa8994e202cb6e9c9b52bc27aca1d6b53933a8a4f04",
     "3661-selected-character-name-blue"),
)
CALL_SITES = (0x668A482, 0x668A4F0)
TUTORIAL_MODE_PREDICATE = 0x63E5A40
# The original code consumes AL as the bool value for the tutorial-name cache.
RETURN_FALSE = bytes.fromhex("31 c0 90 90 90")


def digest(image):
    return hashlib.sha256(image).hexdigest()


def text_location(image):
    pe = struct.unpack_from("<I", image, 60)[0]
    if image[pe:pe + 4] != b"PE\0\0":
        raise ValueError("Invalid PE signature")
    machine, count = struct.unpack_from("<HH", image, pe + 4)
    if machine != 0x8664:
        raise ValueError("Expected x64 image")
    optional_size = struct.unpack_from("<H", image, pe + 20)[0]
    for index in range(count):
        section = pe + 24 + optional_size + 40 * index
        name, _, rva, raw_size, raw = struct.unpack_from("<8sIIII", image, section)
        if name.rstrip(b"\0") == b".text":
            return rva, raw_size, raw
    raise ValueError("Missing PE .text section")


def build(parent, expected_hash, output):
    image = bytearray(parent.read_bytes())
    if digest(image) != expected_hash:
        raise ValueError(f"Parent hash mismatch: {parent}")
    text_rva, text_size, text_raw = text_location(image)
    changes = []
    for rva in CALL_SITES:
        offset = text_raw + rva - text_rva
        before = b"\xe8" + struct.pack("<i", TUTORIAL_MODE_PREDICATE - (rva + 5))
        if not text_rva <= rva <= text_rva + text_size - len(before) or image[offset:offset + len(before)] != before:
            raise ValueError(f"Unexpected call at {rva:#x}")
        image[offset:offset + len(before)] = RETURN_FALSE
        changes.append({"rva": hex(rva), "fileOffset": offset, "before": before.hex(), "after": RETURN_FALSE.hex()})
    output.mkdir()
    (output / "DungeonCrawler.exe").write_bytes(image)
    receipt = {
        "parent": str(parent.relative_to(RUNTIME)),
        "parentSHA256": expected_hash,
        "candidateSHA256": digest(image),
        "changes": changes,
        "rollback": "Omit -SelectedCharacterName to use the exact pinned parent. "
                    "For offline byte reversal, restore each before field at its fileOffset and verify parentSHA256.",
    }
    (output / "patch.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(output.name, receipt["candidateSHA256"])


if __name__ == "__main__":
    for parent_name, expected_hash, output_name in BASES:
        build(RUNTIME / f"tutorial-inventory-candidate-{parent_name}" / "DungeonCrawler.exe",
              expected_hash, RUNTIME / f"tutorial-inventory-candidate-{output_name}")
