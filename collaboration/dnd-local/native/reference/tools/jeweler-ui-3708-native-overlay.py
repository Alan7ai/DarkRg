"""Package the Goldsmith menu with the native socket page and no preview stock."""

import json
import runpy
import shutil
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE = runpy.run_path(str(ROOT / "tools/jeweler-ui-3703-build.py"))
OUT = ROOT / "research/evidence/jeweler-native-restore-20261109/client-restore-r1/overlay"
STEM = "pakchunk3708-Windows_0_P"
PACKAGE = BASE["GOLDSMITH"]
CLIENT = ROOT / "runtime/map-ui-3707-materials/DungeonCrawler.exe"
CLIENT_SHA = "19ac0086f134c7b03164851a504e2e27887e1ba5e72160cb06124d46e5d62c40"


def body_and_services(data, count):
    names, _, _ = BASE["ZEN"]["decode"](data, 60)
    body = data[struct.unpack_from("<I", data, 4)[0]:-4]
    start = len(body) - 8 - 8 * count
    assert body[-4:] == bytes(4) and struct.unpack_from("<I", body, start)[0] == count
    services = []
    for index in range(count):
        name, number = struct.unpack_from("<II", body, start + 4 + 8 * index)
        assert not number
        enum, service = names[name][0].split("::", 1)
        assert enum == "EDCMerchantServiceType"
        services.append(service)
    return body[:start], services


def main():
    assert BASE["sha"](CLIENT.read_bytes()) == CLIENT_SHA
    original = BASE["load"](BASE["WORK"] / "Id_Merchant_Goldsmith.bin", "goldsmith")
    patched = BASE["make_goldsmith"](original, False)
    before, original_services = body_and_services(original, 2)
    after, candidate_services = body_and_services(patched, 3)
    assert before == after
    assert original_services == ["Craft", "Quest"]
    assert candidate_services == [*original_services, "EnchantItem"]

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

    pak = ROOT / "research/gpt-model-branch/MonsterOverlay/pakchunk3651-Windows_P.pak"
    assert BASE["sha"](pak.read_bytes()) == "de504da7095b6d0e007b9abece3b12f07147fdba6852cdd81c400445ec1ccc8c"
    shutil.copyfile(pak, OUT / (STEM + ".pak"))
    BASE["write_json"](OUT / "checkpoint-hashes.json", [
        {"File": path.name, "Hash": BASE["sha"](path.read_bytes()).upper()}
        for path in sorted(OUT.glob(STEM + ".*"))
    ])
    BASE["write_json"](OUT / "verification.json", {
        "client": CLIENT.relative_to(ROOT).as_posix(), "clientSHA256": CLIENT_SHA,
        "package": PACKAGE, "beforeSHA256": BASE["sha"](original), "afterSHA256": BASE["sha"](patched),
        "servicesBefore": original_services, "servicesAfter": candidate_services,
        "replacement": "Use the 3708 three-file checkpoint in place of the 3703 preview and its config INI.",
        "rollback": "Restore the pinned 3703 preview files and INI from the 3707 manifest if that revision is needed.",
        "deploymentPerformed": False, "clientAcceptance": "pending",
    })


if __name__ == "__main__":
    main()
