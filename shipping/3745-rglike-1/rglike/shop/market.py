"""Author the manager's merchant overlay, scoped to the native inventory page."""

from pathlib import Path


def declare_source():
    return '''
for _market_name, _market_type in (
    ("RglMarketWidget3745", L.get_object_reference_type(rgl_market_class)),
    ("RglMarketAction3745", L.get_basic_type_by_name("int")),
    ("RglMarketPanelGrace3745", L.get_basic_type_by_name("real")),
):
    assert L.add_member_variable(bp, _market_name, _market_type), _market_name
for _market_name in ("RglSyncMarket3745", "RglDetachMarket3745"):
    L.add_function_graph(bp, _market_name)
'''


def graph_source():
    return Path(__file__).with_name('market_graph.py').read_text(encoding='utf-8')
