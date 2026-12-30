"""Native item footprints and cooked art references for the rest merchant.

Regenerate ledger_icons.json with ledger_icons.ps1 -OutputFile <shop>/ledger_icons.json
under PowerShell 7, then run this module to validate the join.
"""
import json
from pathlib import Path


RARITIES = ("Poor", "Common", "Uncommon", "Rare", "Epic", "Legend", "Unique", "Artifact")


def item_metadata():
    """Return raw item id -> (columns, rows, rarity 1..8, texture object path)."""
    here = Path(__file__).resolve()
    index = Path("research/evidence/3094-native-all-item-catalog.json")
    catalog = next(parent / index for parent in here.parents if (parent / index).is_file())
    data = json.loads(catalog.read_text(encoding="utf-8-sig"))
    icons = json.loads(here.with_name("ledger_icons.json").read_text(encoding="utf-8-sig"))
    result = {}
    for record in data["records"]:
        asset = record["decoded"]
        key = asset["Name"]
        if key in {"Id_Item_BareHandRight", "Id_Item_BareHands"}:
            continue  # Neither bare-hand state has an inventory footprint.
        props = asset["Properties"]
        width, height = props["InventoryWidth[33]"], props["InventoryHeight[34]"]
        rarity = RARITIES.index(props["RarityType[13]"]["TagName"].split(".")[-1]) + 1
        art = props["ArtData[28]"]["AssetPathName"].split(".")[0]
        icon = icons[art]
        if key in result or not (1 <= width <= 10 and 1 <= height <= 6):
            raise ValueError(f"Invalid native inventory row {key}")
        if not icon.startswith("/Game/") or "|" in icon:
            raise ValueError(f"Invalid icon for {key}: {icon}")
        result[key] = (width, height, rarity, icon + "." + icon.rsplit("/", 1)[-1])
    if data["failedCount"] or len(result) != data["indexedCount"] - 2:
        raise ValueError("Incomplete native item catalogue")
    return result


if __name__ == "__main__":
    rows = item_metadata()
    print(len(rows), "inventory items,", len({row[3] for row in rows.values()}), "distinct icons")
