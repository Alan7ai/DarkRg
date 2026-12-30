"""Manager-side basket and localized sale labels for the rest merchant."""
import json
from functools import lru_cache
from pathlib import Path
if __package__:
    from .ledger_items import item_metadata
else:
    from ledger_items import item_metadata


def declare_source():
    return '''
for _sale_field, _sale_kind in (
    ("Uids", "string[]"), ("Deals", "string[]"), ("Tiles", "string[]"), ("Prices", "int[]"),
    ("Left", "int[]"), ("Top", "int[]"), ("Right", "int[]"), ("Bottom", "int[]"),
    ("Start", "int"), ("Cell", "int"), ("Blocked", "bool"),
    ("Width", "int"), ("Height", "int"), ("Art", "string"), ("Row", "int"),
    ("Key", "string"), ("Name", "string"), ("Item", "string"), ("Uid", "string"),
    ("Hint", "string"), ("Prefix", "string"), ("Total", "int"), ("Sold", "int"), ("Gold", "int"),
):
    _sale_type = L.get_basic_type_by_name(_sale_kind.rstrip("[]"))
    if _sale_kind.endswith("[]"):
        _sale_type = L.get_array_type(_sale_type)
    assert L.add_member_variable(bp, "RglSale" + _sale_field + "3745", _sale_type), _sale_field
L.add_function_graph(bp, "RglMarketHandle3745")
'''


@lru_cache(maxsize=1)
def graph_source():
    # Use the cooked Name key verbatim, including spelling exceptions.
    here = Path(__file__).resolve()
    index = Path("research/evidence/3094-native-all-item-catalog.json")
    catalog = next(parent / index for parent in here.parents if (parent / index).is_file())
    keys = {}
    for record in json.loads(catalog.read_text(encoding="utf-8-sig"))["records"]:
        asset = record["decoded"]
        name = asset["Properties"]["Name[3]"]
        key = name["Key"]
        assert name["Namespace"] == "DC" and key == name["SourceString"] and key and "|" not in key
        keys[asset["Name"]] = key
    # Bound each Blueprint string literal and only parse the matched page.
    rows = []
    for asset, (w, h, rarity, icon) in sorted(item_metadata().items()):
        assert 1 <= w <= 10 and 1 <= h <= 6 and "|" not in icon
        assert "|" not in asset and isinstance(rarity, int)
        rows.append((asset, keys[asset], str(w), str(h), str(rarity), icon))
    assert rows
    pages = [tuple("|".join(column) for column in zip(*rows[i:i+160]))
             for i in range(0, len(rows), 160)]
    assert all(len(column) < 60000 for page in pages for column in page)
    setup = f'\n_RGL_SALE_PAGES = {pages!r}\n'
    return setup + here.with_name("sale_graph.py").read_text(encoding="utf-8")
