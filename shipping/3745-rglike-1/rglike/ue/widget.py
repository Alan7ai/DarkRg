"""Build the choices widget in the headless authoring project."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from arena import tier_widget
assert tier_widget.author()
from ue_ui.author_ui import build_widget
from ue_minimap.asset import build_widget as build_map
assert build_widget(save=True)
assert build_map()
from shop.market_widget import build_widget as build_market
assert build_market(save=True)
