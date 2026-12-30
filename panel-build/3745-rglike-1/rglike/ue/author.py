"""UE editor entry point for the separate single-room actor."""
from pathlib import Path
import json
import gc
import sys
import unreal as u

sys.dont_write_bytecode=True
q=Path(__file__).resolve().parents[1]
base=q.parent
sys.path[:0]=[str(q),str(q/'ue'),str(base/'framework/ue')]
from assemble import compose, WORK
from dev_widget import RGL_WIDGET_PATH
from presentation import thumbnail_index, build_index, bonus_steps
from ue_input import author_input as rgl_input
from ue_host import holding_platform
from ue_boundary import rgl_boundary_adapter as rgl_boundary

L=u.BlueprintEditorLibrary
layout_path=base/'framework/core/grid.json'
LAYOUT=json.loads(layout_path.read_text(encoding='utf8'))
assert LAYOUT['width']==LAYOUT['height']==5
load=u.EditorAssetLibrary.load_asset
chest=load('/Game/DungeonCrawler/Props/Common/Chest/ChestSmall/BP_WoodChestSmall_N0')
chest_class=L.generated_class(chest)
proxy_class=L.generated_class(load('/Game/DungeonCrawler/Characters/Npc/Expressman/BP_Expressman'))
map_class=L.generated_class(load('/Game/DNDLocal/LowerFloor/WBP_DNDCryptMap3744'))
rgl_dev_widget=load(RGL_WIDGET_PATH)
assert rgl_dev_widget, RGL_WIDGET_PATH
rgl_dev_widget_class=L.generated_class(rgl_dev_widget)
rgl_view_class=L.generated_class(load('/Game/DNDLocal/LowerFloor/WBP_DNDRglikeChoices'))
rgl_market_class=L.generated_class(load('/Game/DNDLocal/LowerFloor/WBP_DNDRglMarket'))
rgl_hit_watch_class=L.generated_class(load('/Game/DNDLocal/LowerFloor/BP_DNDRglHitWatch3745'))
assert rgl_hit_watch_class
rgl_format=json.loads((q/'core/format.json').read_text(encoding='utf-8'))
rgl_previews=thumbnail_index()
rgl_builds=build_index()
rgl_bonus_steps=bonus_steps()
assert all((chest_class,proxy_class,map_class,rgl_dev_widget_class,rgl_view_class))
source=compose(include_map=not globals().get('rgl_preview_only',False))
if globals().get('rgl_preview_only',False):
    from probe_source import limited
    source=limited(source)
out=WORK/('rgl_probe.py' if globals().get('rgl_preview_only',False) else 'rgl_graph.py')
out.write_text(source,encoding='utf8')
u.log('RGL authoring input actor')
rgl_input_class=rgl_input.build_actor()
assert rgl_input_class
u.log('RGL authoring enclosed holding point')
rgl_hold_class=holding_platform.author(u)
assert rgl_hold_class
u.log('RGL authoring dungeon manager')
environment=globals().copy()
exec(compile(source,str(out),'exec'),environment)
environment.clear()
gc.collect()
