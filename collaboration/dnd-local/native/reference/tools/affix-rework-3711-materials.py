"""Build and verify the two local affix materials in a fresh 3711 evidence directory."""

import json
import os
import runpy
import struct
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "research/evidence/affix-rework-3711/client"
BASE = runpy.run_path(str(ROOT / "tools/jeweler-ui-3703-build.py"))
STEM = "pakchunk3711-Windows_0_P"
TAG_INI = Path("Config/Tags/DndAffixRework3711.ini")
HOLDER = "/Game/DungeonCrawler/Core/Item/BP_StaticMeshItemHolder"
SOURCES = (
    ("Diamond", "AffixDivineStone", "神圣石", "珠宝商可消耗此石重掷装备现有副词缀的数值。",
     ROOT / "runtime/jeweler-ui-3703-work", BASE["SOURCE_HASHES"]["v1"], BASE["SOURCE_HASHES"]["v2"]),
    ("Ruby", "AffixChaosStone", "混沌石", "珠宝商可消耗此石随机替换装备的一条副词缀。",
     EVIDENCE / "source-assets",
     "8bf0d561cadea3079f25bb8a29bc7310a2ab8b3e80656f75324797cd43661120",
     "6fd874b4ec1273187e03b8411f2e7111c93a75b589625abdf7749d459101938d"),
)
sha = BASE["sha"]
hashes = BASE["hashes"]
write_json = BASE["write_json"]
decode = BASE["ZEN"]["decode"]


def clone_material(data, donor, material, label, flavor, art=None):
    old = "Id_Item_" + donor
    new = "Id_Item_" + material
    v1, v2 = BASE["V1"], BASE["V2"]
    replacements = {old: new, v1 + old: v1 + new, v2 + old: v2 + new,
                    "Id.Item." + donor: "Id.Item." + material}
    names, version, name_end = decode(data, 60)
    positions = {name: index for index, (name, _) in enumerate(names)}
    header_size, package_index = struct.unpack_from("<II", data, 4)
    body = data[header_size:-4]
    additional_names = []
    if art:
        gem_root = "/Game/DungeonCrawler/Item/Misc/Gems/"
        short_name = struct.pack("<II", positions[donor], 0)
        new_short_name = struct.pack("<II", len(names), 0)
        additional_names.append(art)
        if package_index == positions[v2 + old]:
            art_reference = struct.pack("<II", positions[gem_root + donor], 0) + short_name
            new_reference = struct.pack("<II", len(names) + 1, 0) + new_short_name
            additional_names.append(gem_root + art)
        else:
            art_type = struct.pack("<II", positions["ArtDataItem"], 0)
            art_reference = art_type + short_name
            new_reference = art_type + new_short_name
        assert body.count(art_reference) == 1
        body = body.replace(art_reference, new_reference)
    calculated = hashes([*replacements, *replacements.values(), *additional_names])
    for key in replacements:
        assert names[positions[key]][1] == struct.pack("<Q", calculated[key]["ascii"])
    adjusted = [
        (replacements[name], struct.pack("<Q", calculated[replacements[name]]["ascii"]))
        if name in replacements else (name, encoded)
        for name, encoded in names
    ]
    adjusted.extend((name, struct.pack("<Q", calculated[name]["ascii"])) for name in additional_names)
    for name in (old, v1 + old, v2 + old):
        index = positions[name]
        expected = 2 if name == old else int(index != package_index or name == v2 + old)
        original = struct.pack("<II", index, 1002)
        assert body.count(original) == expected
        body = body.replace(original, struct.pack("<II", index, 0))
    body = BASE["replace_fstring"](body, f"Text_DesignData_Item_Item_{donor}_1001", label)
    body = BASE["replace_fstring"](body, f"Text_DesignData_Item_Flavor_{donor}_1001", flavor)
    return BASE["rebuild"](data, adjusted, version, name_end, body, (old + "_1001", new, 1002))


def inspect_export(data, package, object_name, imports, wide_hash):
    header_size, name_index, name_number = struct.unpack_from("<III", data, 4)
    imports_at, export_at, export_end = struct.unpack_from("<III", data, 28)
    packages_at, = struct.unpack_from("<I", data, 48)
    names, _, _ = decode(data, 60)
    imported, _, imported_end = decode(data, packages_at)
    assert [name for name, _ in imported] == [HOLDER]
    assert data[imported_end:header_size] == bytes(4)
    assert names[name_index][0] == package and name_number == 0
    assert export_end - export_at == 72 and imports_at < export_at
    offset, size, export_name, export_number = struct.unpack_from("<QQII", data, export_at)
    public_hash, = struct.unpack_from("<Q", data, export_at + 56)
    assert (offset, size, export_number, public_hash) == (0, len(data) - header_size - 4, 0, wide_hash)
    assert names[export_name][0] == object_name
    return {"export": package + "." + object_name, "publicExportHash": f"{public_hash:016x}",
            "importedPackageIds": list(imports), "importedPackagePaths": [HOLDER]}


def ensure_header_window(toc, ucas, chunk_id, raw_size, chunk_count, all_blocks=False):
    """Validate the known UE aligned read of the generated one-block ContainerHeader."""
    data = toc.read_bytes()
    assert data[:16] == b"-==--==--==--==-" and data[0x10] == 8
    size, chunks, blocks, entry_size, methods = struct.unpack_from("<5I", data, 0x14)
    assert (size, chunks, entry_size, methods) == (0x90, chunk_count, 12, 0) and blocks >= chunks
    block_size, = struct.unpack_from("<I", data, 0x2C)
    assert block_size == 0x10000
    assert struct.unpack_from("<I", data, 0x34)[0] == 1
    assert all(struct.unpack_from("<I", data, field)[0] == 0 for field in (0x54, 0x60))
    ids = [data[at:at + 12].hex() for at in range(size, size + chunks * 12, 12)]
    index = ids.index(chunk_id)
    length_at = size + chunks * 12 + index * 10
    logical_offset = int.from_bytes(data[length_at:length_at + 5], "big")
    chunk_length = int.from_bytes(data[length_at + 5:length_at + 10], "big")
    assert logical_offset % block_size == 0
    block_at = size + chunks * 22 + logical_offset // block_size * entry_size
    entry = data[block_at:block_at + entry_size]
    offset = int.from_bytes(entry[:5], "little")
    assert raw_size == chunk_length == int.from_bytes(entry[5:8], "little")
    assert raw_size == int.from_bytes(entry[8:11], "little") and entry[11] == 0
    read_size = (raw_size + 15) & -16
    original_size = ucas.stat().st_size
    largest_read_end = offset + read_size
    if all_blocks:
        first = size + chunks * 22
        for block in range(blocks):
            at = first + block * entry_size
            entry = data[at:at + entry_size]
            start = int.from_bytes(entry[:5], "little")
            length = int.from_bytes(entry[5:8], "little")
            assert length == int.from_bytes(entry[8:11], "little") and entry[11] == 0
            assert start + length <= original_size
            largest_read_end = max(largest_read_end, start + ((length + 15) & -16))
    padding = max(0, largest_read_end - original_size)
    with ucas.open("r+b") as stream:
        stream.seek(0, 2)
        stream.write(bytes(padding))
        stream.seek(offset)
        assert len(stream.read(read_size)) == read_size
    return {"chunk": chunk_id, "physicalOffset": offset, "rawBytes": raw_size,
            "alignedReadBytes": read_size, "alignedReadEnd": offset + read_size,
            **({"largestAlignedReadEnd": largest_read_end, "verifiedBlocks": blocks} if all_blocks else {}),
            "ucasBeforePadding": original_size, "appendedHex": bytes(padding).hex(),
            "ucasBytes": ucas.stat().st_size}


def build_materials(out, sources, stem, tag_ini, verification_fields=None, art_names=None, extra_packages=None,
                    extra_chunks=None):
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    art_names = art_names or {}
    extra_packages = extra_packages or {}
    extra_chunks = extra_chunks or {}
    packages = {}
    for donor, material, label, flavor, source, *pinned in sources:
        for version, expected in zip(("v1", "v2"), pinned, strict=True):
            path = source / f"{version}-Id_Item_{donor}_1001.bin"
            original = path.read_bytes()
            assert sha(original) == expected
            asset = "Id_Item_" + material
            package = BASE[version.upper()] + asset
            packages[package] = (clone_material(original, donor, material, label, flavor, art_names.get(asset)),
                                 asset, donor, material, label, flavor, path, expected)
    dependencies = {path for _, imports, _ in extra_packages.values() for path in imports}
    hash_rows = hashes([*packages, *(row[1] for row in packages.values()), *extra_packages, *dependencies, HOLDER, stem])
    deps = (hash_rows[HOLDER]["id"],)
    assert deps == (2976029380748791931,)
    container = hash_rows[stem]["id"]
    raw = out / "raw"
    chunks = raw / "chunks"
    out.mkdir()
    chunks.mkdir(parents=True)
    chunk_paths, store, details = {}, {}, {}

    def stage_package(package, data, package_deps):
        package_id = hash_rows[package]["id"]
        chunk = struct.pack("<Q", package_id).hex() + "00000001"
        assert chunk not in chunk_paths
        chunk_paths[chunk] = "../../../DungeonCrawler/Content/" + package.removeprefix("/Game/") + ".uasset"
        store[package_id] = package_deps
        (chunks / chunk).write_bytes(data)
        return {"packageId": package_id, "chunk": chunk, "sha256": sha(data)}

    for package, (data, asset, donor, material, label, flavor, path, expected) in packages.items():
        details[package] = {
            **inspect_export(data, package, asset, deps, hash_rows[asset]["wide"]),
            **stage_package(package, data, deps),
            "source": path.relative_to(ROOT).as_posix(), "sourceSHA256": expected,
            "itemId": "DesignDataItem:" + asset, "idTag": "Id.Item." + material,
            "displayName": label, "flavor": flavor, "donor": donor,
        }
        if asset in art_names:
            details[package]["artName"] = art_names[asset]
    additional = {}
    for package, (data, imported_paths, record) in extra_packages.items():
        imported_ids = tuple(hash_rows[path]["id"] for path in imported_paths)
        additional[package] = {**stage_package(package, data, imported_ids), **record,
                               "importedPackagePaths": imported_paths, "importedPackageIds": imported_ids}
    for chunk, data in extra_chunks.items():
        assert len(bytes.fromhex(chunk)) == 12 and not (chunks / chunk).exists()
        (chunks / chunk).write_bytes(data)
    store_chunk = struct.pack("<Q", container).hex() + "00000006"
    store_data = BASE["build_store"](container, store)
    (chunks / store_chunk).write_bytes(store_data)
    manifest = {"chunk_paths": chunk_paths, "version": "ReplaceIoChunkHashWithIoHash", "mount_point": "../../../"}
    write_json(raw / "manifest.json", manifest)
    toc, ucas, pak = (out / (stem + suffix) for suffix in (".utoc", ".ucas", ".pak"))
    readback = out / "readback"
    with (out / "retoc.log").open("xb") as log:
        subprocess.run([BASE["RETOC"], "pack-raw", raw, toc], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
        header = ensure_header_window(toc, ucas, store_chunk, len(store_data), len(chunk_paths) + len(extra_chunks) + 1,
                                      all_blocks=bool(extra_packages))
        for args in (("verify", toc), ("unpack-raw", toc, readback), ("list", "--path", "--store", toc)):
            subprocess.run([BASE["RETOC"], *args], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
    assert json.loads((readback / "manifest.json").read_text()) == manifest
    assert {p.name for p in chunks.iterdir()} == {p.name for p in (readback / "chunks").iterdir()}
    for chunk in chunks.iterdir():
        assert chunk.read_bytes() == (readback / "chunks" / chunk.name).read_bytes()
    empty_pak = (ROOT / "research/gpt-model-branch/MonsterOverlay/pakchunk3651-Windows_P.pak").read_bytes()
    assert sha(empty_pak) == "de504da7095b6d0e007b9abece3b12f07147fdba6852cdd81c400445ec1ccc8c"
    pak.write_bytes(empty_pak)
    ini = out / tag_ini
    ini.parent.mkdir(parents=True)
    tags = '[/Script/GameplayTags.GameplayTagsList]\n'
    for _, material, *_ in sources:
        tags += f'GameplayTagList=(Tag="Id.Item.{material}",DevComment="Local jeweler affix material")\n'
    ini.write_bytes(tags.encode("ascii"))
    write_json(out / "checkpoint-hashes.json", [
        {"File": path.relative_to(out).as_posix(), "Hash": sha(path.read_bytes()).upper()}
        for path in (pak, ucas, toc, ini)
    ])
    write_json(out / "verification.json", {
        "stage": "retoc and physical container-header read verified",
        "containerId": container, "containerHeader": header, "packages": details,
        **({"additionalPackages": additional} if additional else {}),
        **({"bulkChunks": {chunk: sha(data) for chunk, data in extra_chunks.items()}} if extra_chunks else {}),
        "builderSHA256": sha(Path(__file__).read_bytes()),
        "clientAcceptance": "pending", "deploymentPerformed": False,
        "rollback": "Remove the four checkpoint files if later installed. Source assets were read only.",
        **(verification_fields or {}),
    })


def main():
    out = EVIDENCE / (sys.argv[1] if len(sys.argv) == 2 else "materials")
    if len(sys.argv) > 2 or out.parent != EVIDENCE or not out.name.startswith("materials"):
        raise SystemExit("Expected an unused materials evidence directory name.")
    build_materials(out, SOURCES, STEM, TAG_INI)


if __name__ == "__main__":
    main()
