"""Reuse the local player's existing inventory page for the native merchant."""

from pathlib import Path


def declare_source():
    return '''
for _page_name, _page_type in (
    ("RglShopPageWidget3745", L.get_object_reference_type(u.CommonActivatableWidget)),
    ("RglShopPagePanel3745", L.get_object_reference_type(u.UserWidget)),
    ("RglShopPageController3745", L.get_object_reference_type(u.PlayerController)),
    ("RglShopPagePawn3745", L.get_object_reference_type(u.Pawn)),
    ("RglShopPageMerchant3745", L.get_object_reference_type(u.Actor)),
    ("RglShopPageStage3745", L.get_basic_type_by_name("int")),
    ("RglShopPageMatches3745", L.get_basic_type_by_name("int")),
    ("RglShopPageTransition3745", L.get_basic_type_by_name("bool")),
    ("RglShopPageActivated3745", L.get_basic_type_by_name("bool")),
    ("RglShopPageChangedVisibility3745", L.get_basic_type_by_name("bool")),
    ("RglShopPagePreviousVisibility3745", visibility_type),
):
    assert L.add_member_variable(bp, _page_name, _page_type), _page_name
for _page_name in ("RglOpenShopPage3745", "RglPollShopPage3745", "RglCloseShopPage3745",
                   "RglFindShopPage3745", "RglResetShopPage3745"):
    L.add_function_graph(bp, _page_name)
'''


def graph_source():
    return Path(__file__).with_name('page_graph.py').read_text(encoding='utf-8')
