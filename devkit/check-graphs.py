"""Generate and compile both author scripts as Python. Does not open Unreal."""
import hashlib
import json
from pathlib import Path
import sys
base=Path(__file__).resolve().parents[1]/'panel-build/3745-rglike-1'
sys.path[:0]=[str(base/'rglike'),str(base/'rglike/ue'),str(base/'framework/ue')]
from room_adapter import generate
from guard_spawn_queue import install as install_guard_queue
from guard_spawn_check import install_spawn_check
from shared_runtime import install_world
from cooldown import install_whirlwind_cooldown
from assemble import compose, WORK
expected=json.loads((Path(__file__).with_name('baseline.json')).read_text('utf8'))['graphs']
WORK.mkdir(exist_ok=True,parents=True)
source=generate()
(WORK/'room_graph_3744.py').write_text(source,encoding='utf8')
ordinary=install_whirlwind_cooldown(install_world(install_guard_queue(install_spawn_check(source)),single_room=False))
rogue=compose()
for name,body in [('room_graph_3745_ordinary.py',ordinary),('rgl_graph.py',rogue)]:
    compile(body,name,'exec')
    f=WORK/name
    f.write_text(body,encoding='utf-8')
    actual=hashlib.sha256(f.read_bytes()).hexdigest()
    print('Assembled',name,len(body.splitlines()),'lines',actual,
          'matches baseline' if expected[name]==actual else 'changed from baseline')
