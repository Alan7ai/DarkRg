"""Validate the shared affix operation registry and emit its native C++ table."""

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "backend/config/affix-rework-3711-operations.v1.json"
PACKAGE_ROOTS = (
    "/Game/DungeonCrawler/Data/Generated/DT_Item/Item/",
    "/Game/DungeonCrawler/Data/Generated/V2/Item/Item/",
)
GEM_ART_ROOT = "/Game/DungeonCrawler/Item/Misc/Gems/"
TOKENS = {
    "operationId": r"[a-z][a-z0-9_]*",
    "wireToken": r"DndLocalAffixRework:[A-Za-z][A-Za-z0-9_]*",
    "effectId": r"[a-z][a-z0-9_]*",
    "assetName": r"Id_Item_[A-Za-z][A-Za-z0-9_]*",
    "donorAssetName": r"Id_Item_[A-Za-z][A-Za-z0-9_]*",
}


def load_registry(raw):
    registry = json.loads(raw)
    if not isinstance(registry, dict) or type(registry.get("schemaVersion")) is not int or registry["schemaVersion"] != 1:
        raise ValueError("Expected affix operation registry schemaVersion 1")
    operations = registry.get("operations")
    if not isinstance(operations, list) or not 1 <= len(operations) <= 255:
        raise ValueError("Expected 1 to 255 affix operations")
    unique = {field: set() for field in ("operationId", "wireToken", "assetName", "nativeGroupKey")}
    for index, operation in enumerate(operations):
        if not isinstance(operation, dict):
            raise ValueError(f"Operation {index} must be an object")
        for field, pattern in TOKENS.items():
            token = operation.get(field)
            if not isinstance(token, str) or not re.fullmatch(pattern, token):
                raise ValueError(f"Operation {index} has an invalid {field}")
        label = operation.get("displayName")
        if not isinstance(label, str) or not label.strip() or not label.isprintable():
            raise ValueError(f"Operation {index} must have a printable displayName")
        if "flavorText" in operation:
            flavor = operation["flavorText"]
            if not isinstance(flavor, str) or not flavor.strip() or not flavor.isprintable():
                raise ValueError(f"Operation {index} must have a printable flavorText")
        minimum = operation.get("minimumSecondaryCount", 1)
        if type(minimum) is not int or not 0 <= minimum <= 128:
            raise ValueError(f"Operation {index} has an invalid minimumSecondaryCount")
        group = operation.get("nativeGroupKey")
        if type(group) is not int or not 0 < group <= 0x7fffffff:
            raise ValueError(f"Operation {index} has an invalid nativeGroupKey")
        for field, expected in (("materialCount", 1), ("goldCost", 0)):
            cost = operation.get(field)
            if type(cost) is not int or cost != expected:
                raise ValueError(f"Operation {index} requires {field}={expected} in schema 1")
        for field, seen in unique.items():
            value = operation[field]
            if field == "assetName":
                value = value.casefold()  # Unreal FName comparison ignores case.
            if value in seen:
                raise ValueError(f"Operation {index} duplicates {field}")
            seen.add(value)
    return operations


def utf16_size(value):
    return len(value.encode("utf-16-le")) // 2


def cpp_string(value):
    return "u" + json.dumps(value, ensure_ascii=False)


def art_name(asset_name):
    return "Art_" + asset_name.removeprefix("Id_Item_")


def donor_art_name(donor_asset_name):
    if not donor_asset_name.endswith("_1001"):
        raise ValueError("Custom art expects a base native gem donor")
    return donor_asset_name.removeprefix("Id_Item_").removesuffix("_1001")


def with_art(row):
    art = art_name(row["assetName"])
    donor = donor_art_name(row["donorAssetName"])
    return dict(row, artName=art, donorArtName=donor, artPath=GEM_ART_ROOT + art, donorArtPath=GEM_ART_ROOT + donor)


def cpp_registry(operations, include_art=False):
    fields = ("assetName", "donorAssetName", "displayName", "wireToken")
    if include_art:
        operations = [with_art(row) for row in operations]
        fields += ("artName", "donorArtName", "artPath", "donorArtPath")
    declarations = [
        f"    char16_t {field}[{1 + max(utf16_size(row[field]) for row in operations)}];"
        for field in fields
    ]
    path_size = 1 + max(utf16_size(root + row[field]) for root in PACKAGE_ROOTS
                        for row in operations for field in fields[:2])
    lines = [
        "// Generated from the shared affix operation registry.",
        "struct AffixOperation {",
        "    int nativeGroupKey;",
        "    int materialCount;",
        "    int minimumSecondaryCount;",
        "    int displayLength;",
        "    int wireLength;",
        *declarations,
        f"    char16_t assetPaths[2][{path_size}];",
        f"    char16_t donorPaths[2][{path_size}];",
        "};",
        "",
        "constexpr AffixOperation AffixOperations[]{",
    ]
    for operation in operations:
        lines.append(f"    {{ // {operation['operationId']}")
        lines.append(f"        {operation['nativeGroupKey']}, {operation['materialCount']}, "
                     f"{operation.get('minimumSecondaryCount', 1)}, "
                     f"{utf16_size(operation['displayName'])}, {utf16_size(operation['wireToken']) + 1},")
        lines.append("        " + ", ".join(cpp_string(operation[field]) for field in fields) + ",")
        for field in fields[:2]:
            paths = ", ".join(cpp_string(root + operation[field]) for root in PACKAGE_ROOTS)
            lines.append("        {" + paths + "},")
        lines.append("    },")
    lines.extend(("};", ""))
    return "\n".join(lines)
