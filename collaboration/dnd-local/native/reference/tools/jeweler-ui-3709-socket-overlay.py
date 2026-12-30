"""Build the isolated Goldsmith socket-only service overlay."""

import json
import runpy
import shutil
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = runpy.run_path(str(ROOT / "tools/jeweler-ui-3708-native-overlay.py"))
BASE = PREVIOUS["BASE"]
OUT = ROOT / "research/evidence/jeweler-native-restore-20261109/client-socket-r2/overlay"
STEM = "pakchunk3709-Windows_0_P"
PACKAGE = PREVIOUS["PACKAGE"]
PREVIOUS_EXPORT_SHA = "6a3a156dd874faee1904095939a788bd582c5fef8f99e7378c26fc34af270005"


def socket_only(original):
    previous = BASE["make_goldsmith"](original, False)
    assert BASE["sha"](previous) == PREVIOUS_EXPORT_SHA
    read_services = PREVIOUS["body_and_services"]
    before, services = read_services(previous, 3)
    assert services == ["Craft", "Quest", "EnchantItem"]
    names, version, end = BASE["ZEN"]["decode"](previous, 60)
    name_index = next(i for i, (name, _) in enumerate(names) if name == "EDCMerchantServiceType::EnchantItem")
    patched = BASE["rebuild"](previous, names, version, end, before + struct.pack("<4I", 1, name_index, 0, 0))
    assert read_services(patched, 1) == (before, ["EnchantItem"])
    return patched


def main():
    assert BASE["sha"](PREVIOUS["CLIENT"].read_bytes()) == PREVIOUS["CLIENT_SHA"]
    original = BASE["load"](BASE["WORK"] / "Id_Merchant_Goldsmith.bin", "goldsmith")
    patched = socket_only(original)
    ids = BASE["hashes"]([PACKAGE, STEM])
    package_id, container = ids[PACKAGE]["id"], ids[STEM]["id"]
    package_chunk = struct.pack("<Q", package_id).hex() + "00000001"
    assert package_chunk == "a5314aee298bae9c00000001"
    store_chunk = struct.pack("<Q", container).hex() + "00000006"

    OUT.mkdir()
    chunks = OUT / "raw/chunks"
    chunks.mkdir(parents=True)
    (chunks / package_chunk).write_bytes(patched)
    (chunks / store_chunk).write_bytes(BASE["build_store"](container, {package_id: ()}))
    manifest = {
        "chunk_paths": {package_chunk: "../../../DungeonCrawler/Content/" + PACKAGE.removeprefix("/Game/") + ".uasset"},
        "version": "ReplaceIoChunkHashWithIoHash",
        "mount_point": "../../../",
    }
    BASE["write_json"](OUT / "raw/manifest.json", manifest)

    toc = OUT / (STEM + ".utoc")
    readback = OUT / "readback"
    commands = (("pack-raw", OUT / "raw", toc), ("verify", toc), ("unpack-raw", toc, readback),
                ("list", "--path", "--store", toc))
    with (OUT / "build.log").open("xb") as log:
        for args in commands:
            subprocess.run([BASE["RETOC"], *args], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
    assert json.loads((readback / "manifest.json").read_text("utf-8")) == manifest
    for chunk in chunks.iterdir():
        assert chunk.read_bytes() == (readback / "chunks" / chunk.name).read_bytes()

    pak = PREVIOUS["OUT"] / "pakchunk3708-Windows_0_P.pak"
    assert BASE["sha"](pak.read_bytes()) == "de504da7095b6d0e007b9abece3b12f07147fdba6852cdd81c400445ec1ccc8c"
    shutil.copyfile(pak, OUT / (STEM + ".pak"))
    BASE["write_json"](OUT / "checkpoint-hashes.json", [
        {"File": file.name, "Hash": BASE["sha"](file.read_bytes()).upper()}
        for file in sorted(OUT.glob(STEM + ".*"))
    ])
    BASE["write_json"](OUT / "verification.json", {
        "client": PREVIOUS["CLIENT"].relative_to(ROOT).as_posix(), "clientSHA256": PREVIOUS["CLIENT_SHA"],
        "package": PACKAGE, "beforeSHA256": PREVIOUS_EXPORT_SHA, "afterSHA256": BASE["sha"](patched),
        "servicesBefore": ["Craft", "Quest", "EnchantItem"], "servicesAfter": ["EnchantItem"],
        "rollback": "Swap the 3709 three-file checkpoint for the pinned 3708 checkpoint.",
        "deploymentPerformed": False, "clientAcceptance": "pending",
    })


if __name__ == "__main__":
    main()
