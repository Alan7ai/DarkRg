"""Build an isolated UE5.8 material and Goldsmith service overlay from cooked source packages."""
import hashlib
import json
import os
import runpy
import shutil
import struct as s
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "runtime/jeweler-ui-3703-work"
OUT = ROOT / "runtime/jeweler-ui-3703-candidate"
EVIDENCE = ROOT / "research/evidence/map-stash-jeweler-20261109/jeweler-client"
STEM = "pakchunk3703-Windows_0_P"
TOOLS = ROOT / "tools"
RETOC = TOOLS / "retoc-v0.1.5/retoc.exe"
PROBE = [TOOLS / "dotnet10/dotnet.exe", TOOLS / "jeweler-ui-3703-probe/bin/Debug/net10.0/JewelerProbe.dll"]
ZEN = runpy.run_path(str(TOOLS / "build-stables-sky-3635.py"))
V1 = "/Game/DungeonCrawler/Data/Generated/DT_Item/Item/"
V2 = "/Game/DungeonCrawler/Data/Generated/V2/Item/Item/"
STOCK_PATH = "/Game/DungeonCrawler/Data/Generated/V2/Merchant/StockBuy/"
OLD_STOCK = "Id_StockBuy_SlingStone_01"
NEW_STOCK = "Id_StockBuy_AffixCrystal_01"
GOLDSMITH = "/Game/DungeonCrawler/Data/Generated/V2/Merchant/Merchant/Id_Merchant_Goldsmith"
OLD_BASE = "Id_Item_Diamond"
OLD = OLD_BASE + "_1001"
NEW = "Id_Item_AffixCrystal"
SOURCE_HASHES = {
    "v1": "8a70289c77204c566988a33b31647b1f0e5d87cd1b3d8b25ac3f0b7030aacf84",
    "v2": "c7769af2b0054bb16d22e5a63daa670fca13b4d369a796cfb33de630fc0a50d0",
    "goldsmith": "2dd66395e062fb6d650b0258225205cef94503eda4ca94a4fcb32f351886faf9",
    "stock": "08d836565afcd0dfc805c8f130316c548d1771ef6b1dbd6dfbe70d24a6fd321e",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hashes(names):
    values = subprocess.check_output([*PROBE, "hashes", *names], cwd=ROOT, text=True)
    return {row["name"]: row for row in json.loads(values)}


def load(path, role):
    data = path.read_bytes()
    if sha(data) != SOURCE_HASHES[role]:
        raise ValueError(f"Unexpected pinned {role} source: {path}")
    return data


def rebuild(data, names, version, old_name_end, body, new_identity=None):
    header = bytearray(data[:60])
    name_batch = ZEN["batch"](names, version)
    padding = (-(60 + len(name_batch))) % 8
    old_padding, = s.unpack_from("<Q", data, old_name_end)
    assert old_padding == (-old_name_end) % 8
    new_end = 60 + len(name_batch) + 8 + padding
    old_end = old_name_end + 8 + old_padding
    offset_delta = new_end - old_end
    old_header_size, = s.unpack_from("<I", header, 4)
    old_export_at, = s.unpack_from("<I", header, 32)
    old_size, = s.unpack_from("<Q", data, old_export_at + 8)
    assert old_header_size + old_size + 4 == len(data)
    assert data[-4:] == b"\xc1\x83\x2a\x9e"
    for at in (4, 24, 28, 32, 36, 40, 44, 48, 52, 56):
        value, = s.unpack_from("<I", header, at)
        s.pack_into("<I", header, at, value + offset_delta)
    tail = bytearray(data[old_end:old_header_size])
    export_at = old_export_at - old_end
    s.pack_into("<Q", tail, export_at + 8, len(body))
    if new_identity:
        old_name, new_name, old_number = new_identity
        h = hashes([old_name, new_name])
        original_hash, = s.unpack_from("<Q", tail, export_at + 56)
        assert original_hash == h[old_name]["wide"]
        for array, at in ((header, 12), (tail, export_at + 20)):
            assert s.unpack_from("<I", array, at)[0] == old_number
            s.pack_into("<I", array, at, 0)
        s.pack_into("<Q", tail, export_at + 56, h[new_name]["wide"])
    result = bytes(header) + name_batch + s.pack("<Q", padding) + bytes(padding) + tail + body + data[-4:]
    assert s.unpack_from("<I", result, 4)[0] + len(body) + 4 == len(result)
    return result


def fstring(value):
    if value.isascii():
        encoded = value.encode("ascii") + b"\0"
        return s.pack("<i", len(encoded)) + encoded
    encoded = value.encode("utf-16le") + b"\0\0"
    return s.pack("<i", -(len(encoded) // 2)) + encoded


def replace_fstring(body, original, replacement):
    old = fstring(original)
    assert body.count(old) == 2
    return body.replace(old, fstring(replacement))


def make_material(data, label, flavor):
    names, version, end = ZEN["decode"](data, 60)
    h, = s.unpack_from("<I", data, 4)
    replacements = {
        OLD_BASE: NEW,
        V1 + OLD_BASE: V1 + NEW,
        V2 + OLD_BASE: V2 + NEW,
        "Id.Item.Diamond": "Id.Item.AffixCrystal",
    }
    calculated = hashes([*replacements, *replacements.values()])
    assert sum(name in replacements for name, _ in names) == len(replacements)
    for name, encoded in names:
        if name in replacements:
            assert encoded == s.pack("<Q", calculated[name]["ascii"])
    adjusted = [
        (replacements[name], s.pack("<Q", calculated[replacements[name]]["ascii"]))
        if name in replacements else (name, encoded)
        for name, encoded in names
    ]
    index_by_name = {name: i for i, (name, _) in enumerate(names)}
    object_index = index_by_name[OLD_BASE]
    v1_index = index_by_name[V1 + OLD_BASE]
    v2_index = index_by_name[V2 + OLD_BASE]
    body = data[h:-4]
    package_index, = s.unpack_from("<I", data, 8)
    for index in (object_index, v1_index, v2_index):
        original = s.pack("<II", index, 1002)
        expected = 2 if index == object_index else int(index != package_index or package_index == v2_index)
        assert body.count(original) == expected
        body = body.replace(original, s.pack("<II", index, 0))
    body = replace_fstring(body, f"Text_DesignData_Item_Item_{OLD_BASE[8:]}_1001", label)
    body = replace_fstring(body, f"Text_DesignData_Item_Flavor_{OLD_BASE[8:]}_1001", flavor)
    return rebuild(data, adjusted, version, end, body, (OLD, NEW, 1002))


def make_goldsmith(data, purchase):
    names, version, end = ZEN["decode"](data, 60)
    by_name = {name: i for i, (name, _) in enumerate(names)}
    craft = by_name["EDCMerchantServiceType::Craft"]
    quest = by_name["EDCMerchantServiceType::Quest"]
    additions = ["EDCMerchantServiceType::EnchantItem"]
    if purchase:
        additions.append("EDCMerchantServiceType::Buy")
    assert all(name not in by_name for name in additions)
    services = s.pack("<5I", 2, craft, 0, quest, 0)
    h, = s.unpack_from("<I", data, 4)
    body = data[h:-4]
    assert body.endswith(services + bytes(4))
    calculated = hashes(additions)
    encoded = [(name, s.pack("<Q", calculated[name]["ascii"])) for name in additions]
    added_services = b"".join(s.pack("<II", len(names) + i, 0) for i in range(len(additions)))
    body = body[:-24] + s.pack("<5I", 2 + len(additions), craft, 0, quest, 0) + added_services + bytes(4)
    return rebuild(data, names + encoded, version, end, body)


def make_stock(data, stock_uid, coin_price):
    names, version, end = ZEN["decode"](data, 60)
    h, = s.unpack_from("<I", data, 4)
    replacements = {
        OLD_STOCK: NEW_STOCK,
        STOCK_PATH + OLD_STOCK: STOCK_PATH + NEW_STOCK,
        "Id_Item_SlingStone": NEW,
        V2 + "Id_Item_SlingStone": V2 + NEW,
    }
    calculated = hashes([*replacements, *replacements.values()])
    assert sum(name in replacements for name, _ in names) == len(replacements)
    for name, encoded in names:
        if name in replacements:
            assert encoded == s.pack("<Q", calculated[name]["ascii"])
    adjusted = [
        (replacements[name], s.pack("<Q", calculated[replacements[name]]["ascii"]))
        if name in replacements else (name, encoded)
        for name, encoded in names
    ]
    body = bytearray(data[h:-4])
    assert h == 584 and s.unpack_from("<Q", body, 10)[0] == 1357
    s.pack_into("<Q", body, 10, stock_uid)
    target_at = 0x36E - h
    assert s.unpack_from("<12I", body, target_at) == (1, 2002, 3, 2002, 0, 1, 0, 0, 2, 0, 0, 1)
    s.pack_into("<I", body, target_at + 4, 0)
    s.pack_into("<I", body, target_at + 12, 0)
    s.pack_into("<I", body, target_at + 44, coin_price)
    body = replace_fstring(bytes(body), "Text_DesignData_Merchant_StockBuy_Conversation_Woodsman_01",
                           "购买词缀晶石")
    body = replace_fstring(body, "Text_DesignData_Merchant_StockBuy_SaleComplete_Woodsman_01",
                           "已购买词缀晶石。")
    return rebuild(data, adjusted, version, end, body, (OLD_STOCK, NEW_STOCK, 0))


def build_store(container, rows):
    package_ids = sorted(rows)
    entries = bytearray(16 * len(package_ids))
    for index, package in enumerate(package_ids):
        deps = rows[package]
        row_offset = 16 * index
        s.pack_into("<4I", entries, row_offset, len(deps), len(entries) - row_offset if deps else 0, 0, 0)
        entries.extend(s.pack(f"<{len(deps)}Q", *deps))
    prefix = s.pack("<IIQI", 0x496F436E, 5, container, len(package_ids))
    prefix += s.pack(f"<{len(package_ids)}QI", *package_ids, len(entries)) + entries
    # Header v5 trailer, following the existing zero-optional-data overlay format.
    return prefix + bytes(20) + s.pack("<2Q", len(prefix) + 36, 4) + bytes(4)


def write_json(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main():
    global OUT
    os.environ.update(TEMP=str(WORK), TMP=str(WORK), PYTHONDONTWRITEBYTECODE="1")
    purchase = sys.argv[1:] == ["--purchase"]
    if purchase:
        OUT = ROOT / "runtime/jeweler-ui-3703-purchase"
    label = "词缀晶石"
    flavor = "珠宝商可消耗此材料改变装备词缀。"
    original_v1 = load(WORK / (f"v1-{OLD}.bin"), "v1")
    original_v2 = load(WORK / (f"v2-{OLD}.bin"), "v2")
    original_goldsmith = load(WORK / "Id_Merchant_Goldsmith.bin", "goldsmith")
    packages = {
        V1 + NEW: make_material(original_v1, label, flavor),
        V2 + NEW: make_material(original_v2, label, flavor),
        GOLDSMITH: make_goldsmith(original_goldsmith, purchase),
    }
    if purchase:
        contract = json.loads((EVIDENCE / "affix-crystal-contract-014.json").read_text(encoding="utf-8"))
        original_stock = load(WORK / (OLD_STOCK + ".bin"), "stock")
        assert contract["stockBuyId"] == "DesignDataStockBuy:" + NEW_STOCK
        assert contract["stockPriceItemId"] == "DesignDataItem:Id_Item_GoldCoins"
        packages[STOCK_PATH + NEW_STOCK] = make_stock(original_stock, contract["stockUniqueId"], contract["stockPrice"])
    holder = "/Game/DungeonCrawler/Core/Item/BP_StaticMeshItemHolder"
    values = hashes([*packages, holder, STEM])
    holder_id = values[holder]["id"]
    assert holder_id == 2976029380748791931
    assert values[GOLDSMITH]["id"] == int.from_bytes(bytes.fromhex("a5314aee298bae9c"), "little")
    container = values[STEM]["id"]
    if sys.argv[1:] == ["--finalize"]:
        for name, data in packages.items():
            chunk = s.pack("<Q", values[name]["id"]).hex() + "00000001"
            assert (OUT / "readback/chunks" / chunk).read_bytes() == data
        finalize(packages)
        return
    if sys.argv[1:] and not purchase:
        raise SystemExit("Expected no arguments, --finalize or --purchase")
    OUT.mkdir()
    chunks = OUT / "raw/chunks"
    chunks.mkdir(parents=True)
    chunk_paths = {}
    store = {}
    for name, data in packages.items():
        key = values[name]["id"]
        chunk = s.pack("<Q", key).hex() + "00000001"
        chunk_paths[chunk] = "../../../DungeonCrawler/Content/" + name.removeprefix("/Game/") + ".uasset"
        store[key] = () if name == GOLDSMITH or name.startswith(STOCK_PATH) else (holder_id,)
        (chunks / chunk).write_bytes(data)
    store_chunk = s.pack("<Q", container).hex() + "00000006"
    (chunks / store_chunk).write_bytes(build_store(container, store))
    manifest = {"chunk_paths": chunk_paths, "version": "ReplaceIoChunkHashWithIoHash", "mount_point": "../../../"}
    write_json(OUT / "raw/manifest.json", manifest)
    toc = OUT / (STEM + ".utoc")
    readback = OUT / "readback"
    with (OUT / "build.log").open("xb") as log:
        for args in (("pack-raw", OUT / "raw", toc), ("verify", toc), ("unpack-raw", toc, readback), ("list", "--path", "--store", toc)):
            subprocess.run([RETOC, *args], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
    assert json.loads((readback / "manifest.json").read_text()) == manifest
    for chunk in chunks.iterdir():
        assert chunk.read_bytes() == (readback / "chunks" / chunk.name).read_bytes()
    finalize(packages)


def finalize(packages):
    empty_pak = ROOT / "research/gpt-model-branch/MonsterOverlay/pakchunk3651-Windows_P.pak"
    assert empty_pak.stat().st_size == 339
    assert not (OUT / (STEM + ".pak")).exists()
    assert not (OUT / "status.json").exists()
    shutil.copyfile(empty_pak, OUT / (STEM + ".pak"))
    write_json(OUT / "status.json", {
        "stage": "isolated asset candidate, not deployable",
        "itemId": "DesignDataItem:" + NEW,
        "itemTag": "Id.Item.AffixCrystal",
        "assets": {name: sha(data) for name, data in packages.items()},
        "originalZenSha256": SOURCE_HASHES,
        "files": {f.name: sha(f.read_bytes()) for f in sorted(OUT.glob(STEM + ".*"))},
        "assetManagerRegistration": "pending",
        "operationUi": "pending",
        "purchaseUi": "pending",
        "clientAcceptance": "awaiting user approval after offline completion",
        "rollback": "No deployed files. Remove this optional three-file overlay if later installed."
    })


if __name__ == "__main__":
    main()
