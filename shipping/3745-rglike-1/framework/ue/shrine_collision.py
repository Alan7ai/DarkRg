"""Keep the stock Fortune statue's complete Chaos and navigation exports.

Only the staged, standalone container is rebuilt. The stock BP, its physics
responses, its orb, and the rest of the game remain in the original packages.
"""
import hashlib
import importlib
import json
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parents[1] / "tools"))
host = importlib.import_module("idle-sleep-3716-map")
MESH = "SM_Cursed_Shrine_Fortune_01"
MESH_PATH = "/Game/DungeonCrawler/Props/Common/Statue/Meshes/" + MESH
BASE = "/Game/DungeonCrawler/Props/Common/Statue/Materials/MI_Cursed_Shrine_Fortune_01"
MATERIALS = {"/Game/DNDLocal/Shrine/M_GPT" + n for n in ("Ivory", "Limestone", "Basalt")}
SOURCE = ROOT / "qa/shrine-reference" / (MESH + ".uasset.bin")
PIN = "303668f77d007c802fae2645ab8309211d1b3d2b8cafd67b120953ca7787502c"
PROOF = ROOT / "qa/shrine-ue"
FOOTER = bytes.fromhex("c1832a9e")
# Fixed offsets are valid only for the exact game package pinned above.
# BodyInstance profile, six FResponseChannel entries, FFormatContainer names.
NAMES = (
    {11904: 0, 11920: 3, 11931: 5, 11942: 4, 11953: 7, 11964: 6, 11975: 2, 12016: 1},
    {38: 9},
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original():
    if not __debug__:
        raise RuntimeError("Shrine verification requires assertions")
    data = SOURCE.read_bytes()
    if sha(data) != PIN:
        raise ValueError("Recheck Fortune statue physics for this client revision")
    return host.Package(data)


def bulk_map(pkg):
    # UE5.8 stores one indexed, 32-byte FBulkDataMapEntry per payload.
    offset = pkg.name_end + 8 + struct.unpack_from("<Q", pkg.data, pkg.name_end)[0]
    size, = struct.unpack_from("<Q", pkg.data, offset)
    assert size >= 64 and size % 32 == 0 and offset + 8 + size == pkg.h[6]
    return pkg.data[offset + 8:pkg.h[6]]


def check_layout(pkg, stock):
    assert pkg.h[0] == 0 and pkg.h[4] & 0x2000 and pkg.version == stock.version
    assert pkg.names[pkg.h[2]][0] == MESH_PATH and pkg.data[-4:] == FOOTER
    assert [pkg.name(i) for i in range(len(pkg.rows))] == ["BodySetup", "NavCollision", MESH]
    for i in range(3):
        # Public hash, outer, script class and archetype must agree.
        assert pkg.rows[i][24:64] == stock.rows[i][24:64], pkg.name(i)
    for i in (0, 1):
        assert pkg.deps(i) == stock.deps(i) == ([1, 0, 0, 0], (3,))
        start, duplicate, size, flags, _ = struct.unpack_from("<qqqII", bulk_map(pkg), i * 32)
        assert duplicate == -1 and flags == 72 and start + size + 4 * i == len(pkg.payload(i))
        assert struct.unpack_from("<I", pkg.payload(i), start - 4)[0] == i
        name_id, number = struct.unpack_from("<II", pkg.payload(i), start - 12)
        assert number == 0 and pkg.names[name_id][0] == ("Chaos", "NavCollision_Chaos")[i]


def transplant(data):
    stock = original()
    pkg = host.Package(data)
    check_layout(pkg, stock)
    names = pkg.names.copy()
    parts = [bytearray(stock.payload(0)), bytearray(stock.payload(1)), pkg.payload(2)]
    for i, locations in enumerate(NAMES):
        for offset, source_idx in locations.items():
            assert struct.unpack_from("<II", parts[i], offset) == (source_idx, 0)
            index = host.append_once(names, stock.names[source_idx])
            struct.pack_into("<I", parts[i], offset, index)

    rows = [r.copy() for r in pkg.rows]
    body = bytearray()
    previous_end = 0
    for i in sorted(range(3), key=lambda j: struct.unpack_from("<Q", rows[j])[0]):
        start, size = struct.unpack_from("<QQ", rows[i])
        assert start == previous_end
        previous_end += size
        struct.pack_into("<QQ", rows[i], 0, len(body), len(parts[i]))
        body.extend(parts[i])
    assert previous_end + pkg.h[1] + len(FOOTER) == len(data)
    # Offsets of inline physics data are relative to each export. Render
    # buffers and external bulk records retain the donor's original indices.
    bulk = bulk_map(stock)[:64] + bulk_map(pkg)[64:]
    out = bytearray(data[:60] + host.zen.batch(names, pkg.version))
    pad = (-len(out)) % 8
    out.extend(struct.pack("<Q", pad) + bytes(pad) + struct.pack("<Q", len(bulk)) + bulk)
    delta = len(out) - pkg.h[6]
    out.extend(data[pkg.h[6]:pkg.h[8]] + b"".join(rows) + data[pkg.h[9]:pkg.h[1]])
    for i in (1, *range(6, 15)):
        struct.pack_into("<I", out, 4 * i, pkg.h[i] + delta)
    out.extend(body + FOOTER)
    updated = host.Package(bytes(out))
    check_layout(updated, stock)
    assert updated.names == names and updated.packages == pkg.packages
    assert updated.hashes == pkg.hashes and updated.imports == pkg.imports
    assert all(updated.section(i) == pkg.section(i) for i in (9, 10, 11))
    assert bulk_map(updated) == bulk and updated.payload(2) == pkg.payload(2)
    verify_stock(updated, stock)
    return updated


def verify_stock(pkg, stock):
    assert bulk_map(pkg)[:64] == bulk_map(stock)[:64]
    for i, locations in enumerate(NAMES):
        normalized = bytearray(pkg.payload(i))
        for offset, source_idx in locations.items():
            index, number = struct.unpack_from("<II", normalized, offset)
            assert number == 0 and pkg.names[index] == stock.names[source_idx]
            struct.pack_into("<I", normalized, offset, source_idx)
        assert normalized == stock.payload(i), pkg.name(i)


def install(ue, toc, paths, *, mode_art=False):
    raw = toc.parent / "readback"
    chunks = raw / "chunks"
    selected = {"/Game/" + path.split("/Content/", 1)[1][:-7]: key
                for key, path in paths.items() if path.endswith(".uasset")}
    assert {MESH_PATH, *MATERIALS} <= selected.keys()
    allowed = {MESH_PATH}
    if mode_art:
        allowed.update(("/Game/DungeonCrawler/UI/Resources/Worldmap/WorldMap_TheArena_BG",
                        "/Game/DungeonCrawler/UI/Resources/IconDungeon/Icon_Dungeon_Arena"))
    assert {p for p in selected if p.startswith("/Game/DungeonCrawler/")} == allowed
    mesh = chunks / selected[MESH_PATH]
    pkg = transplant(mesh.read_bytes())
    assert {name for name, _ in pkg.packages} == {BASE, *MATERIALS}, pkg.packages
    assert "MI_Statue01_Var1" in [name for name, _ in pkg.names]
    stock = original()
    assert stock.hashes[0] in pkg.hashes
    with tempfile.TemporaryDirectory(dir=ue.WORK) as directory:
        work = Path(directory)
        staging = work / "raw"
        shutil.copytree(raw, staging)
        (staging / "chunks" / mesh.name).write_bytes(pkg.data)
        trial = work / toc.name
        ue.run("shrine-pack", [ue.RETOC, "pack-raw", staging, trial])
        # Allow a standalone shrine pack as well as a later stash-icon pass.
        # Guard UE's 16-byte reads at the end of the last uncompressed block.
        util = runpy.run_path(str(ROOT.parents[1] / "tools/affix-rework-3711-materials.py"))
        store, = chunks.glob("*00000006")
        alignment = util["ensure_header_window"](trial, trial.with_suffix(".ucas"), store.name,
            store.stat().st_size, len(list(chunks.iterdir())), all_blocks=True)
        ue.run("shrine-verify", [ue.RETOC, "verify", trial])
        readback = work / "verified"
        ue.run("shrine-readback", [ue.RETOC, "unpack-raw", trial, readback])
        assert json.loads((readback / "manifest.json").read_text()) == json.loads((raw / "manifest.json").read_text())
        actual = readback / "chunks"
        assert {p.name for p in actual.iterdir()} == {p.name for p in chunks.iterdir()}
        for original_chunk in chunks.iterdir():
            compared = (actual / original_chunk.name).read_bytes()
            assert compared == (pkg.data if original_chunk == mesh else original_chunk.read_bytes())
        verify_stock(host.Package((actual / mesh.name).read_bytes()), stock)
        for ext in (".ucas", ".utoc"):
            trial.with_suffix(ext).replace(toc.with_suffix(ext))
        (actual / mesh.name).replace(mesh)
    assert subprocess.check_output([ue.RETOC, "get", toc, mesh.name]) == pkg.data
    record = dict(asset=MESH_PATH, nativeSHA256=PIN, meshSHA256=sha(pkg.data),
                  chunk=mesh.name, dependencies=[n for n, _ in pkg.packages],
                  nativePayloads={stock.name(i): sha(stock.payload(i)) for i in (0, 1)},
                  verifiedNameRemap=True, verifiedOtherChunks=True, unchangedRenderExport=True,
                  alignment=alignment,
                  containerSHA256=sha(toc.with_suffix(".ucas").read_bytes()))
    PROOF.mkdir(exist_ok=True)
    (PROOF / "collision.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print("Fortune shrine stock BodySetup and NavCollision verified", mesh.name)


if __name__ == "__main__":
    stock = original()
    assert transplant(stock.data).data == stock.data
    print("Fortune shrine stock round-trip is byte identical")
