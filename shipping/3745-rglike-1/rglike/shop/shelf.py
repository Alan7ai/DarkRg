"""Author the in-memory stock binding for the Roguelike rest stop."""

import json
from pathlib import Path
import re
import subprocess


_MERCHANT = '/Game/DungeonCrawler/Data/Generated/V2/InGameMerchant'
_PROFILE = 'Id_InGameMerchant_GoblinSmuggler_Crypts_N'
_SCHEDULE = 'Id_InGameMerchantSchedule_GoblinSmuggler_Crypts_N'
_STOCK = 'Id_InGameMerchantStockBuy_GoblinSmuggler_'
_LOCAL_STOCK = '/Game/DNDLocal/Roguelike/Stock'


def _object_path(directory, name):
    return f'{directory}/{name}.{name}'


# The schedule's original order is Crypts_N_01–09, its indexed FNames 11–13
# (displayed as _10–12), then three Equip_N rows. Keep the soft paths even if
# those vanilla assets have not been loaded in the current dungeon.
_ORIGINAL = tuple(
    _object_path(f'{_MERCHANT}/InGameMerchantStockBuy', _STOCK + suffix)
    for suffix in (
        *(f'Crypts_N_{number:02}' for number in range(1, 13)),
        *(f'Equip_N_{number:02}' for number in range(1, 4)),
    )
)


def declare_source():
    return '''
_rgl_shelf_object_type = L.get_object_reference_type(u.Object)
_rgl_shelf_soft_type = L.get_object_reference_type(u.Object)
_rgl_type_text = _rgl_shelf_object_type.export_text()
assert 'PinCategory=' in _rgl_type_text and 'object' in _rgl_type_text, _rgl_type_text
_rgl_shelf_soft_type.import_text(_rgl_type_text.replace('object', 'softobject', 1))
assert 'softobject' in _rgl_shelf_soft_type.export_text(), _rgl_shelf_soft_type.export_text()
for _rgl_shelf_name, _rgl_shelf_type in (
    ("RglShopBound3745", L.get_basic_type_by_name("bool")),
    ("RglShopOffers3745", L.get_basic_type_by_name("int")),
    ("RglShopMerchantData3745", _rgl_shelf_object_type),
    ("RglShopSchedule3745", _rgl_shelf_object_type),
    ("RglShopShelfRefs3745", L.get_array_type(_rgl_shelf_soft_type)),
    ("RglShopLoadedOffers3745", L.get_array_type(_rgl_shelf_object_type)),
):
    assert L.add_member_variable(bp, _rgl_shelf_name, _rgl_shelf_type), _rgl_shelf_name
for _rgl_shelf_name in ("RglBindShelf3745", "RglRestoreShelf3745"):
    L.add_function_graph(bp, _rgl_shelf_name)
'''


def supply_paths():
    catalog = Path(__file__).with_name('offer_rows.cjs')
    paths = json.loads(subprocess.check_output(['node', str(catalog), '--supplies'], encoding='utf-8'))
    for path in paths:
        package, separator, name = path.partition('.')
        if not separator or package != f'{_LOCAL_STOCK}/{name}' or not re.fullmatch(r'DA_RglSupply_[A-Za-z0-9_]+', name):
            raise ValueError(f'Unexpected supply asset path: {path!r}')
    if not paths or len(paths) != len(set(paths)):
        raise ValueError('Supply asset names must be nonempty and unique')
    return paths


def graph_source():
    schedule = _object_path(f'{_MERCHANT}/InGameMerchantSchedule', _SCHEDULE)
    profile = _object_path(f'{_MERCHANT}/InGameMerchant', _PROFILE)
    supplies = [path.rsplit('.', 1)[1] for path in supply_paths()]
    setup = (f'\n_RGL_SHELF_SCHEDULE = {schedule!r}\n'
             f'_RGL_SHELF_PROFILE = {profile!r}\n'
             f'_RGL_SHELF_SUPPLIES = {"|".join(supplies)!r}\n'
             f'_RGL_SHELF_SUPPLY_COUNT = {len(supplies)}\n'
             f'_RGL_SHELF_ORIGINAL = {_ORIGINAL!r}\n'
             f'_RGL_SHELF_TRADE_ROOT = {_LOCAL_STOCK + "/"!r}\n')
    return setup + Path(__file__).with_name('shelf_graph.py').read_text(encoding='utf-8')
