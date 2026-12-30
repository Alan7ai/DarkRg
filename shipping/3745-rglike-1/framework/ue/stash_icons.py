"""Add four character stash IDs to the two native tab brush selectors."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT.parents[1]
TOOLS = PROJECT / "tools"
PROOF = ROOT / "qa/stash-price"
sys.path.insert(0, str(TOOLS))
host = importlib.import_module("idle-sleep-3716-map")
util = runpy.run_path(str(TOOLS / "affix-rework-3711-materials.py"))
SOURCE = PROOF / "DCUIFunctionLibrary.bin"
STOCK = PROJECT / "runtime/client/DungeonCrawler/Content/Paks/pakchunk1700-Windows.utoc"
PIN = "34ed22643b54a44a44fa435ed78228bd9d8aef94c85bc5aa71226573a1093a18"
CHUNK = "4228d3e5b5186a4f00000001"
PATH = "../../../DungeonCrawler/Content/DungeonCrawler/UI/DCUIFunctionLibrary.uasset"
FUNCTIONS = {12: "GetInventoryTabButtonOffIcon", 13: "GetInventoryTabButtonOnIcon"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def extend(body):
    """Keep the original dispatch intact. Its old default now checks 10..13."""
    # Kismet indexes are VM offsets, different from serialized byte offsets.
    # The original 29 enum tests each occupy 45 VM bytes and 65 on disk.
    assert len(body) == 3576 and struct.unpack_from("<II", body, 443) == (2237, 3113)
    assert body[3561:3564] == b"\x04\x0b\x53"  # return, nothing, end
    assert body[2336:2341] == body[3136:3141] == b"\x06" + struct.pack("<I", 2234)
    # The native 4 branch assigns Stash_00, with matching on/off state.
    comparison = body[711:776]
    assert comparison[40:48] == b"\x24\x04\x16\x07" + struct.pack("<I", 1898)
    more = b"".join(comparison[:41] + bytes([id_]) + comparison[42:] for id_ in range(10, 14))
    out = bytearray(body[:3561] + more + body[3561:])
    struct.pack_into("<II", out, 443, 2237 + 4 * 45, 3113 + len(more))
    # Successful brush creation must bypass these extra tests on its way out.
    struct.pack_into("<I", out, 3137, 2234 + 4 * 45)
    return bytes(out)


def prepare():
    if not __debug__:
        raise RuntimeError("Stash icon verification requires assertions")
    data = SOURCE.read_bytes()
    if sha(data) != PIN:
        raise ValueError("Recheck the stock UI library for this client revision")
    pkg = host.Package(data)
    assert len(pkg.rows) == 32 and len(pkg.packages) == 76
    assert pkg.data[pkg.pkg_end:pkg.h[1]] == bytes(4 * len(pkg.packages))
    raw = bytearray(data[:pkg.h[1]])
    prev = 0
    for i, row in enumerate(pkg.rows):
        start, size = struct.unpack_from("<QQ", row)
        assert start == prev
        prev += size
        body = pkg.payload(i)
        if i in FUNCTIONS:
            assert pkg.name(i) == FUNCTIONS[i]
            body = extend(body)
        struct.pack_into("<QQ", raw, pkg.h[8] + 72*i, len(raw) - pkg.h[1], len(body))
        raw.extend(body)
    footer = data[pkg.h[1]+prev:]
    assert footer == bytes.fromhex("c1832a9e")
    patched = host.Package(bytes(raw) + footer)
    assert patched.h == pkg.h and patched.packages == pkg.packages
    assert patched.data[:pkg.h[8]] == pkg.data[:pkg.h[8]]
    assert patched.data[pkg.h[9]:pkg.h[1]] == pkg.data[pkg.h[9]:pkg.h[1]]
    for i, row in enumerate(pkg.rows):
        assert patched.rows[i][16:] == row[16:]
        assert patched.payload(i) == (extend(pkg.payload(i)) if i in FUNCTIONS else pkg.payload(i))
    return patched


def parse_store(data):
    magic, version, container, count = struct.unpack_from("<IIQI", data)
    assert (magic, version) == (0x496F436E, 5)
    ids = struct.unpack_from(f"<{count}Q", data, 20)
    result = {}
    for idx, package in enumerate(ids):
        where = 24 + count * 8 + idx * 16
        n, offset, shader_count, _ = struct.unpack_from("<IIII", data, where)
        assert shader_count == 0
        result[package] = struct.unpack_from(f"<{n}Q", data, where + offset)
    # Fail closed if there are extra store sections, shaders or noncanonical data.
    assert util["BASE"]["build_store"](container, result) == data
    return container, result


def install(ue, toc, paths):
    """Merge into the isolated cook, then publish only after full readback."""
    if os.getenv("DND3745_STOCK_STASH_ICONS") == "1":
        assert CHUNK not in paths
        print("Stash tab icons kept at stock per DND3745_STOCK_STASH_ICONS")
        return
    pkg = prepare()
    result = merge_widgets(ue, toc, paths, {CHUNK: (PATH, pkg)}, "stash")
    record = dict(package="/Game/" + PATH.split("/Content/", 1)[1][:-7], chunk=CHUNK,
                  stockSHA256=PIN, extendedSHA256=sha(pkg.data),
                  unchangedExports=len(pkg.rows)-len(FUNCTIONS), iconFunctions=list(FUNCTIONS.values()),
                  appendedIds=[10, 11, 12, 13], iconSourceId=4, originalDependencies=len(pkg.packages), **result)
    (PROOF / "icons.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print("Stash icon functions and unchanged container members verified", CHUNK)


def merge_widgets(ue, toc, paths, additions, label, *, local_stock=None, verify_trial=None, stock_toc=STOCK):
    """Verify existing widget dependencies or strictly isolated new merchant data."""
    assert additions and not (set(paths) & additions.keys())
    assert not set(paths.values()).intersection(path for path, _ in additions.values())
    previous_sha = sha(toc.with_suffix(".ucas").read_bytes())
    raw = toc.parent / "readback"
    manifest = json.loads((raw / "manifest.json").read_bytes())
    assert paths == manifest["chunk_paths"] and manifest["mount_point"] == "../../../"
    chunks = raw / "chunks"
    store_key, = [p.name for p in chunks.iterdir() if p.name.endswith("00000006")]
    container, entries = parse_store((chunks / store_key).read_bytes())
    assert store_key == struct.pack("<Q", container).hex() + "00000006"
    assert set(paths) == {struct.pack("<Q", k).hex() + "00000001" for k in entries}
    # Optional mesh bulk is stored by chunk ID, without a directory-index row.
    originals = {p.name for p in chunks.iterdir()} - {store_key}
    bulk = originals - set(paths)
    assert set(paths) <= originals
    assert all(len(bytes.fromhex(k)) == 12 and k[-2:] in {"02", "03", "04"} and
               k[:16] + "00000001" in paths for k in bulk)
    # Confirm order as well as membership against the original package store.
    if local_stock is None:
        listing = subprocess.check_output([ue.RETOC, "list", "--path", "--store", stock_toc]).decode()
    else:
        assert callable(verify_trial) and len(local_stock) == len(additions)
        assert util["hashes"]([toc.stem])[toc.stem]["id"] == container
    updated = dict(entries)
    for chunk_id, (asset, pkg) in additions.items():
        names = [name for name, _ in pkg.packages]
        package = "/Game/" + asset.split("/Content/", 1)[1][:-7]
        if local_stock is not None:
            assert re.fullmatch(r"/Game/DNDLocal/Roguelike/Stock/DA_Rgl(?:Trade|Supply)_[A-Za-z0-9_]+", package)
            assert not names and package in local_stock
            key, deps = local_stock[package], ()
        else:
            hashed = util["hashes"]([package, *names, toc.stem])
            key = hashed[package]["id"]
            assert hashed[toc.stem]["id"] == container
            deps = tuple(hashed[n]["id"] for n in names)
            line, = [s for s in listing.splitlines() if asset in s]
            assert chunk_id in line and "shader_map_hashes: []" in line
            stock_deps = tuple(map(int, re.findall(r"FPackageId\((\d+)\)", line)))
            if label == 'arena' and chunk_id == '6ed3834d07e786f500000001':
                # Preserve every original import in order. The embedded, cooked
                # difficulty picker is the only permitted local dependency.
                tier = '/Game/DNDLocal/LowerFloor/WBP_DNDRglTier3745'
                assert names[-1] == tier and names.count(tier) == 1
                assert deps[-1] in entries and paths[struct.pack('<Q', deps[-1]).hex()+'00000001'].endswith(
                    '/DNDLocal/LowerFloor/WBP_DNDRglTier3745.uasset')
                assert stock_deps == deps[:-1]
            else:
                assert stock_deps == deps
        assert struct.pack("<Q", key).hex() + "00000001" == chunk_id
        assert key not in updated
        updated[key] = deps
        manifest["chunk_paths"][chunk_id] = asset
    store = util["BASE"]["build_store"](container, updated)
    with tempfile.TemporaryDirectory(dir=ue.WORK) as tmp:
        work = Path(tmp)
        staging, readback = work / "raw", work / "verified"
        shutil.copytree(raw, staging)
        for chunk_id, (_, pkg) in additions.items():
            (staging / "chunks" / chunk_id).write_bytes(pkg.data)
        (staging / "chunks" / store_key).write_bytes(store)
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        trial = work / toc.name
        ue.run(label+"-pack", [ue.RETOC, "pack-raw", staging, trial])
        alignment = util["ensure_header_window"](trial, trial.with_suffix(".ucas"), store_key,
                                                 len(store), len(updated) + len(bulk) + 1, all_blocks=True)
        ue.run(label+"-verify", [ue.RETOC, "verify", trial])
        ue.run(label+"-readback", [ue.RETOC, "unpack-raw", trial, readback])
        actual = readback / "chunks"
        assert json.loads((readback / "manifest.json").read_bytes()) == manifest
        assert {p.name for p in actual.iterdir()} == {*originals, *additions, store_key}
        assert parse_store((actual / store_key).read_bytes()) == (container, updated)
        for chunk_id, (_, pkg) in additions.items():
            assert (actual / chunk_id).read_bytes() == pkg.data
        for chunk in originals:
            assert (actual / chunk).read_bytes() == (chunks / chunk).read_bytes()
        if verify_trial:
            verify_trial(trial)
        for ext in (".ucas", ".utoc"):
            trial.with_suffix(ext).replace(toc.with_suffix(ext))
        for key_ in (*additions, store_key):
            (actual / key_).replace(chunks / key_)
        (readback / "manifest.json").replace(raw / "manifest.json")
    paths.update(manifest["chunk_paths"])
    return dict(originalStoreRows=len(entries), verifiedOtherChunks=len(entries), alignment=alignment,
                verifiedBulkChunks=sorted(bulk), previousContainerSHA256=previous_sha,
                containerSHA256=sha(toc.with_suffix(".ucas").read_bytes()))
