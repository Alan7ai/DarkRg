"""Author UE5.8 Zen packages for the locally defined Roguelike merchant offers."""

import csv
import json
import re
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
ASSET_INDEX = Path(__file__).resolve().parents[2] / "research/evidence/asset-index.tsv"
STOCK_ROOT = "/Game/DNDLocal/Roguelike/Stock/"
ITEM_ROOT = "/Game/DungeonCrawler/Data/Generated/V2/Item/Item/"
GOLD = "Id_Item_GoldCoins"
SCRIPT = "/Script/DungeonCrawler"
STOCK_CLASS = "DCInGameMerchantStockBuyDataAsset"
SCRIPT_IMPORTS = (f"{SCRIPT}/{STOCK_CLASS}", f"{SCRIPT}/Default__{STOCK_CLASS}", SCRIPT)

PROBE = (
    ROOT / "tools/dotnet10/dotnet.exe",
    ROOT / "tools/jeweler-ui-3703-probe/bin/Debug/net10.0/JewelerProbe.dll",
    "hashes",
)
NAME_HASH_VERSION = 0xC1640000
PACKAGE_FLAGS = 0x80002200  # cooked, unversioned properties, filter editor-only
NULL_OBJECT = 0xFFFFFFFFFFFFFFFF
PACKAGE_TAG = bytes.fromhex("c1832a9e")


def _hashes(names):
    """Use the project's UE hash probe, batching below the Windows command-line limit."""
    result = {}
    batch = []
    chars = 0
    for name in sorted(set(names)):
        if chars + len(name) + 1 > 24_000:
            result.update((row["name"], row) for row in json.loads(subprocess.check_output([*PROBE, *batch])))
            batch.clear()
            chars = 0
        batch.append(name)
        chars += len(name) + 1
    if batch:
        result.update((row["name"], row) for row in json.loads(subprocess.check_output([*PROBE, *batch])))
    return result


def _fname(name):
    """Split UE's numbered FName suffix into the stored base name and internal number."""
    base, _, suffix = name.rpartition("_")
    if base and re.fullmatch(r"0|[1-9][0-9]{0,9}", suffix) and int(suffix) < 0x7fffffff:
        return base, int(suffix) + 1
    return name, 0


def _native_items():
    prefix = "../../../DungeonCrawler/Content/" + ITEM_ROOT.removeprefix("/Game/")
    with ASSET_INDEX.open(encoding="utf-8-sig", newline="") as stream:
        files = (row["AssetPath"] for row in csv.DictReader(stream, delimiter="\t"))
        return {file.removeprefix(prefix).removesuffix(".uasset") for file in files
                if file.startswith(prefix) and file.endswith(".uasset")}


def _prepare(rows):
    native_items = _native_items()
    registry = ASSET_INDEX.parents[2] / "runtime/lower-floor-3744/backend/config/affix-rework-3711-operations.v1.json"
    overlay_items = {op["assetName"] for op in json.loads(registry.read_text(encoding="utf8"))["operations"]}
    paths, ids = set(), set()
    prepared = []
    for row in rows:
        item, required = row["itemId"], row["requiredItemId"]
        asset, uid = row["asset"], row["uniqueId"]
        side = row["side"]
        overlay_buy = side == "buy" and item in overlay_items
        if (item not in native_items and not overlay_buy) or required not in native_items:
            raise ValueError(f"Missing native item reference for {asset}")
        if side == "buy" and required == GOLD and item != GOLD:
            expected = STOCK_ROOT + "DA_RglSupply_" + item.removeprefix("Id_Item_")
        elif side == "sell" and item == GOLD and required != GOLD:
            expected = STOCK_ROOT + "DA_RglTrade_" + required.removeprefix("Id_Item_")
        else:
            raise ValueError(f"Invalid stock exchange for {asset}")
        if asset != expected or not re.fullmatch(r"[A-Za-z0-9_]+", asset.rsplit("/", 1)[1]):
            raise ValueError(f"Invalid stock package path {asset}")
        if type(uid) is not int or not 0 < uid < 2**63 or uid in ids or asset.lower() in paths:
            raise ValueError(f"Invalid or duplicate stock identity for {asset}")
        for field, limit in (("itemCount", 0x7fffffff), ("itemRate", 1000),
                             ("stock", 0x7fffffff), ("requiredAmount", 0x7fffffff)):
            if type(row[field]) is not int or not 1 <= row[field] <= limit:
                raise ValueError(f"Invalid {field} for {asset}")
        paths.add(asset.lower())
        ids.add(uid)
        leaf = asset.rsplit("/", 1)[1]
        item_path, required_path = ITEM_ROOT + item, ITEM_ROOT + required
        names = list(dict.fromkeys(_fname(name)[0] for name in
                                   (item_path, required_path, item, required, leaf, asset)))
        prepared.append((row, leaf, item_path, required_path, names))
    return prepared


def _name_batch(names, hashes):
    strings = [name.encode("ascii") for name in names]
    return (struct.pack("<IIQ", len(names), sum(map(len, strings)), NAME_HASH_VERSION)
            + b"".join(struct.pack("<Q", hashes[name]["ascii"]) for name in names)
            + b"".join(struct.pack(">H", len(name)) for name in strings)
            + b"".join(strings))


def _make_package(entry, hashes, imports):
    row, leaf, item_path, required_path, names = entry
    name_indices = {name: index for index, name in enumerate(names)}

    def mapped_name(name):
        base, suffix = _fname(name)
        return struct.pack("<II", name_indices[base], suffix)

    def soft_path(package, name):
        return mapped_name(package) + mapped_name(name) + struct.pack("<i", 0)

    # One stock row with fully populated properties and no UObject GUID.
    body = (b"\x00\x03" + struct.pack("<I", 1) + b"\x00\x0f" + struct.pack("<q", row["uniqueId"])
            + soft_path(item_path, row["itemId"])
            + struct.pack("<iii", row["itemCount"], row["itemRate"], row["stock"])
            + soft_path(required_path, row["requiredItemId"])
            + struct.pack("<iI", row["requiredAmount"], 0))

    name_batch = _name_batch(names, hashes)
    padding = (-(60 + len(name_batch))) % 8
    names_and_bulk = name_batch + struct.pack("<Q", padding) + bytes(padding) + struct.pack("<q", 0)
    imports_at = 60 + len(names_and_bulk)
    export_at = imports_at + len(imports)
    export = (struct.pack("<QQ", 0, len(body)) + mapped_name(leaf)
              + struct.pack("<QQQQQIB3x", NULL_OBJECT, struct.unpack_from("<Q", imports)[0],
                            NULL_OBJECT, struct.unpack_from("<Q", imports, 8)[0],
                            hashes[leaf]["wide"], 3, 0))
    bundles_at = export_at + len(export)
    bundles = struct.pack("<4I", 0, 0, 0, 1)
    dep_headers_at = bundles_at + len(bundles)
    dep_entries_at = dep_headers_at + 20
    packages_at = dep_entries_at
    header_size = packages_at + 4  # An empty imported package name batch.
    summary = (struct.pack("<II", 0, header_size) + mapped_name(row["asset"])
               + struct.pack("<11I", PACKAGE_FLAGS, header_size, imports_at, imports_at,
                             export_at, bundles_at, dep_headers_at, dep_entries_at,
                             packages_at, bundles_at, bundles_at))
    return summary + names_and_bulk + imports + export + bundles + bytes(24) + body + PACKAGE_TAG


def build_packages(rows):
    """Return each offer's raw Zen package, keyed by its full /Game package path."""
    entries = _prepare(rows)
    hashes = _hashes([*SCRIPT_IMPORTS, *(name for _, leaf, _, _, names in entries for name in [leaf, *names])])
    imports = b"".join(struct.pack("<Q", (hashes[name]["wide"] & ((1 << 62) - 1)) | (1 << 62))
                       for name in SCRIPT_IMPORTS)
    return {entry[0]["asset"]: _make_package(entry, hashes, imports) for entry in entries}


def build_store_records(packages):
    """Return container store entries. Item references are soft and require no store dependencies."""
    ids = [row["id"] for row in _hashes(packages).values()]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate stock package ID")
    return dict.fromkeys(ids, ())
