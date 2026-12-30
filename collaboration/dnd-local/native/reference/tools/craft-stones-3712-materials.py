"""Build and independently read back the three new registry materials."""

import argparse
import importlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
materials = importlib.import_module("affix-rework-3711-materials")
registry = importlib.import_module("affix-rework-3711-registry")
ROOT = registry.ROOT
EVIDENCE = ROOT / "research/evidence/craft-stones-3712/client"
STEM = "pakchunk3712-Windows_0_P"
TAG_INI = Path("Config/Tags/DndCraftStones3712.ini")
SOURCE = EVIDENCE / "source-assets-r1"
PROBE = EVIDENCE / "probe-r1/affix-rework-3711-probe.dll"
ICON_SOURCE = EVIDENCE / "source-assets-r2"
ICON_PROBE = EVIDENCE / "probe-r3/affix-rework-3711-probe.dll"
DONORS = {
    "Id_Item_BlueSapphire_1001": (
        "26226431d924d84f7e5276b880c1235fe96fa9a6e4b6b615d630beebe153cf4d",
        "0f33024a3d9da2aa89a348a1866294c841f5e3b781de4a507105a0d31ac00940",
    ),
    "Id_Item_Emerald_1001": (
        "6326ddaa9b1e48af0ed70b23ef3f60cba584abbf884d8b627dfe55ff19924e6f",
        "a8e5ca39d0ce3c8857b983c8e155d802266965d8325e915e5035bb0673532401",
    ),
    "Id_Item_Ruby_1001": (
        "8bf0d561cadea3079f25bb8a29bc7310a2ab8b3e80656f75324797cd43661120",
        "6fd874b4ec1273187e03b8411f2e7111c93a75b589625abdf7749d459101938d",
    ),
    "Id_Item_Diamond_1001": (
        materials.BASE["SOURCE_HASHES"]["v1"], materials.BASE["SOURCE_HASHES"]["v2"],
    ),
}
ART_HASHES = {
    "BlueSapphire": "ae4b72b7ccc90d83f785fc8dba148e18791b614870e79be8c1011ffbba286396",
    "Diamond": "b935b942876d43b92bf9b4467d897efd15de2e4100c106fe2a3989139ce74ecd",
    "Emerald": "2da968978afe993a27d96d3461e3dbb52a5a7694c606738cad6bd43175f4ef84",
    "Ruby": "72b95084984918a52d435e62386abe84bcee63443e9f3cdb45d92844459033d0",
}
CONTENT = "DungeonCrawler/Content/"
GEMS = CONTENT + "DungeonCrawler/Item/Misc/Gems/"
TEXTURE_ROOT = "/Game/DNDLocal/CraftingStones/"


def clone_art(operation, icon):
    """Retarget only the existing icon hard import in the native ArtDataMisc."""
    donor = operation["donorArtName"]
    art = operation["artName"]
    data = (ICON_SOURCE / f"art-{donor}.bin").read_bytes()
    assert materials.sha(data) == ART_HASHES[donor]
    original_path = operation["donorArtPath"]
    path = operation["artPath"]
    original_icon = "Item_Icon_" + donor
    original_texture = registry.GEM_ART_ROOT + "Icon/" + original_icon
    h = materials.hashes([donor, art, original_path, path, original_icon, original_texture, icon["packagePath"]])
    names, version, name_end = materials.decode(data, 60)
    assert [name for name, _ in names] == [donor, original_path]
    assert [encoded for name, encoded in names] == [struct.pack("<Q", h[name]["ascii"]) for name, _ in names]
    header_size, = struct.unpack_from("<I", data, 4)
    body = data[header_size:-4]
    assert body == bytes.fromhex("02020403fafffffff9ffffff00000000")
    clone = bytearray(materials.BASE["rebuild"](data, [(name, struct.pack("<Q", h[name]["ascii"])) for name in (art, path)],
                                                version, name_end, body, (donor, art, 0)))
    header_size, = struct.unpack_from("<I", clone, 4)
    public_hash_at, imports_at = struct.unpack_from("<II", clone, 24)
    imports_names_at, = struct.unpack_from("<I", clone, 48)
    imported, version, imports_end = materials.decode(clone, imports_names_at)
    imported_paths = [name for name, _ in imported]
    assert len(imported_paths) == 2 and clone[imports_end:header_size] == bytes(8)
    assert any(name.startswith(registry.GEM_ART_ROOT + "SM_Gems_") for name in imported_paths)
    package_index = imported_paths.index(original_texture)
    # The serialized icon is import -7. Preserve the same import slot,
    # package index and export-hash index used by the donor export.
    reference, = struct.unpack_from("<Q", clone, imports_at + 6 * 8)
    assert reference >> 62 == 2 and ((reference >> 32) & 0x3fffffff) == package_index
    hash_slot = public_hash_at + 8 * (reference & 0xffffffff)
    assert hash_slot < imports_at and struct.unpack_from("<Q", clone, hash_slot)[0] == h[original_icon]["wide"]
    struct.pack_into("<Q", clone, hash_slot, int(icon["publicExportHash"], 16))
    assert imported[package_index][1] == struct.pack("<Q", h[original_texture]["ascii"])
    imported_paths[package_index] = icon["packagePath"]
    imported[package_index] = (icon["packagePath"], struct.pack("<Q", h[icon["packagePath"]]["ascii"]))
    batch = materials.BASE["ZEN"]["batch"](imported, version)
    struct.pack_into("<I", clone, 4, header_size + len(batch) - (imports_end - imports_names_at))
    clone[imports_names_at:imports_end] = batch
    return bytes(clone), imported_paths, {
        "class": "ArtDataMisc", "objectName": art, "publicExportHash": f"{h[art]['wide']:016x}",
        "icon": icon["packagePath"] + "." + icon["objectName"], "unchangedDonorSHA256": ART_HASHES[donor],
    }


def icon_assets(operations, manifest):
    manifest = manifest.resolve()
    icon_evidence = EVIDENCE.parent / "icons"
    assert manifest.is_relative_to(icon_evidence)
    textures = json.loads(manifest.read_text(encoding="utf-8"))["textures"]
    assert len(textures) == len(operations)
    icons = {row["operationId"]: row for row in textures}
    assert set(icons) == {row["operationId"] for row in operations}
    ids = materials.hashes([row["packagePath"] for row in textures])

    def read_chunk(row):
        path = (manifest.parent / row["chunkPath"]).resolve()
        assert path.is_relative_to(icon_evidence)
        data = path.read_bytes()
        assert materials.sha(data) == row["sha256"].lower()
        return data

    packages, bulk_chunks = {}, {}
    for operation in operations:
        icon = icons[operation["operationId"]]
        path = icon["packagePath"]
        object_name = "T_CraftStone_" + operation["wireToken"].split(":", 1)[1]
        assert icon["objectName"] == object_name and path == TEXTURE_ROOT + object_name
        package_id = ids[path]["id"]
        assert package_id == int(icon["packageId"])
        chunk_prefix = struct.pack("<Q", package_id).hex()
        assert icon["chunkId"].lower() == chunk_prefix + "00000001"
        assert all(dep.startswith("/Game/") for dep in icon["importedPackagePaths"])
        packages[path] = (read_chunk(icon), icon["importedPackagePaths"], {
            "class": "Texture2D", "objectName": object_name, "publicExportHash": f"{int(icon['publicExportHash'], 16):016x}",
        })
        for bulk in icon.get("bulkChunks", []):
            chunk = bulk["chunkId"].lower()
            assert chunk.startswith(chunk_prefix) and chunk != icon["chunkId"].lower() and chunk not in bulk_chunks
            bulk_chunks[chunk] = read_chunk(bulk)
        packages[operation["artPath"]] = clone_art(operation, icon)
    return packages, bulk_chunks


def readback(out, source_assets, custom_icons):
    overlay = out / (STEM + ".utoc")
    cue = out / "cue"
    env = dict(os.environ, DOTNET_CLI_HOME=str(EVIDENCE), TEMP=str(EVIDENCE), TMP=str(EVIDENCE))
    flags = ["--craft-stones-3712", "--custom-icons"] if custom_icons else ["--craft-stones-3712"]
    probe = ICON_PROBE if custom_icons else PROBE
    with (out / "cue.log").open("xb") as log:
        subprocess.run([ROOT / "tools/dotnet10/dotnet.exe", probe, *flags, cue, overlay],
                       cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, env=env)
    verification = json.loads((out / "verification.json").read_text(encoding="utf-8"))
    packages = verification["packages"]
    original = {row["path"]: row for row in json.loads((source_assets / "receipt.json").read_text(encoding="utf-8"))}
    actual = {row["path"]: row for row in json.loads((cue / "receipt.json").read_text(encoding="utf-8"))}
    report = []
    assert len(packages) == len([row for row in actual.values() if "exports" in row])
    for package, expected in packages.items():
        path = CONTENT + package.removeprefix("/Game/")
        row = actual[path]
        asset = expected["itemId"].split(":")[1]
        legacy = "/DT_Item/" in package
        donor = expected["donor"]
        donor_path = path.rsplit("/", 1)[0] + "/Id_Item_" + donor + "_1001"
        source = original[donor_path]
        assert row["sha256"] == expected["sha256"] and source["sha256"] == expected["sourceSHA256"]
        assert row["packageId"] == expected["packageId"]
        export, = row["exports"]
        assert export["name"] == asset and export["type"] == ("DesignDataAssetItem" if legacy else "DCItemDataAsset")
        result = {"package": package, "sha256": row["sha256"], "donorSHA256": source["sha256"], "class": export["type"]}
        if custom_icons:
            art = expected["artName"]
            assert art in row["names"]
            if legacy:
                legacy_raw = (cue / ("v1-" + asset + ".bin")).read_bytes()
                header_size, = struct.unpack_from("<I", legacy_raw, 4)
                art_type = row["names"].index("ArtDataItem")
                art_index = row["names"].index(art)
                assert legacy_raw[header_size:-4].count(struct.pack("<IIII", art_type, 0, art_index, 0)) == 1
        if not legacy:
            obj = row["nativeObject"]
            assert obj["Name"] == asset and obj["Package"] == package
            properties = obj["Properties"]
            assert properties["IdTag[1]"]["TagName"] == expected["idTag"]
            assert properties["Name[3]"]["LocalizedString"] == expected["displayName"]
            assert properties["FlavorText[4]"]["LocalizedString"] == expected["flavor"]
            assert properties["OriginId[2]"]["AssetPathName"] == package + "." + asset
            v1 = package.replace("/V2/Item/Item/", "/DT_Item/Item/")
            assert properties["V1Data"]["AssetPathName"] == v1 + "." + asset
            assert (properties["InventoryWidth[33]"], properties["InventoryHeight[34]"], properties["MaxCount[14]"]) == (1, 1, 3)
            assert properties["MiscType[12]"]["TagName"] == "Type.Item.Misc.Gem"
            changed = {"IdTag[1]", "Name[3]", "FlavorText[4]", "OriginId[2]", "V1Data"}
            if custom_icons:
                assert properties["ArtData[28]"]["AssetPathName"] == registry.GEM_ART_ROOT + art + "." + art
                changed.add("ArtData[28]")
            preserved = lambda props: {key: value for key, value in props.items() if key not in changed}
            assert preserved(properties) == preserved(source["nativeObject"]["Properties"])
            dependencies = [GEMS + donor, GEMS + donor + "_Sound", GEMS + "Icon/Item_Icon_" + donor]
            assert all(actual[dep] == original[dep] for dep in dependencies)
            result.update(properties=properties, unchangedNativeDependencies=[actual[dep] for dep in dependencies])
        report.append(result)
    for package, expected in verification.get("additionalPackages", {}).items():
        row = actual[CONTENT + package.removeprefix("/Game/")]
        assert row["package"] == package and row["sha256"] == expected["sha256"]
        assert row["exportClass"] == expected["class"] and row["exportName"] == expected["objectName"]
        assert row["publicExportHash"] == expected["publicExportHash"]
        if expected["class"] == "ArtDataMisc":
            assert row["resolvedImports"][-1] == expected["icon"].rsplit(".", 1)[1]
        report.append(row)
    materials.write_json(out / "cue-readback.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="materials-r1")
    parser.add_argument("--icons", type=Path)
    args = parser.parse_args()
    if not args.name.startswith("materials-") or not args.name.isascii() or not args.name.replace("-", "").isalnum():
        parser.error("Use a new materials evidence directory name")
    raw_registry = registry.SOURCE.read_bytes()
    rows = registry.load_registry(raw_registry)
    custom_icons = args.icons is not None
    operations = [registry.with_art(row) for row in rows] if custom_icons else [row for row in rows if "flavorText" in row]
    assert operations and (custom_icons or len(operations) == 3)
    source_assets = ICON_SOURCE if custom_icons else SOURCE
    existing_flavors = {"Id_Item_" + row[1]: row[3] for row in materials.SOURCES}
    sources = [
        (registry.donor_art_name(row["donorAssetName"]), row["assetName"].removeprefix("Id_Item_"), row["displayName"],
         row.get("flavorText", existing_flavors.get(row["assetName"])), source_assets, *DONORS[row["donorAssetName"]])
        for row in operations
    ]
    out = EVIDENCE / args.name
    verification = {
        "operationRegistrySHA256": materials.sha(raw_registry),
        "materialEntryBuilderSHA256": materials.sha(Path(__file__).read_bytes()),
    }
    if custom_icons:
        packages, bulk = icon_assets(operations, args.icons)
        verification["textureManifestSHA256"] = materials.sha(args.icons.read_bytes())
        art_names = {row["assetName"]: row["artName"] for row in operations}
        materials.build_materials(out, sources, STEM, TAG_INI, verification, art_names, packages, bulk)
    else:
        materials.build_materials(out, sources, STEM, TAG_INI, verification)
    readback(out, source_assets, custom_icons)
    print(out)


if __name__ == "__main__":
    main()
