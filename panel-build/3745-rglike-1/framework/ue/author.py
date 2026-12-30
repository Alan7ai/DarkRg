"""Headless UE editor entry point. Only local assets are saved to the sandbox project."""
import json
import sys
from pathlib import Path
import unreal as u

base = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from room_adapter import generate
from guard_spawn_queue import install as install_guard_queue
from guard_spawn_check import install_spawn_check
from map_adapter import build as build_map
from dev_widget import build_widget
L=u.BlueprintEditorLibrary
chest = u.EditorAssetLibrary.load_asset('/Game/DungeonCrawler/Props/Common/Chest/ChestSmall/BP_WoodChestSmall_N0')
chest_class = L.generated_class(chest)
proxy_class = L.generated_class(u.EditorAssetLibrary.load_asset('/Game/DungeonCrawler/Characters/Npc/Expressman/BP_Expressman'))
map_class = build_map(base)
dev_widget_class = build_widget()
assert dev_widget_class
assert chest_class and map_class and proxy_class
LAYOUT = json.loads((base/'framework/core/grid.json').read_text(encoding='utf-8'))
assert (LAYOUT['width'], LAYOUT['height']) == (5, 5)
work = base/'research/lower-floor-3744/Saved/Package3744'
source = generate()
# The separate RGL author consumes this pinned, unmodified baseline.
(work/'room_graph_3744.py').write_text(source,encoding='utf-8')
from shared_runtime import install_world
from cooldown import install_whirlwind_cooldown
source = install_world(install_guard_queue(install_spawn_check(source)), single_room=False)
source = install_whirlwind_cooldown(source)
out = work/'room_graph_3745_ordinary.py'
out.write_text(source,encoding='utf-8')
exec(compile(source,str(out),'exec'))
