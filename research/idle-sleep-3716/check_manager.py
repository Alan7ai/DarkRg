import unreal as u
import json
from pathlib import Path
L=u.BlueprintEditorLibrary
asset="/Game/DNDLocal/Performance/BP_DNDIdleSleep"
bp=u.load_asset(asset)
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"EventGraph")
assert L.compile_blueprint(bp)
cdo=u.get_default_object(L.generated_class(bp))
tick=cdo.get_editor_property("primary_actor_tick")
data={"tickCanStart":cdo.can_ever_tick() if hasattr(cdo,"can_ever_tick") else None,"startEnabled":tick.get_editor_property("start_with_tick_enabled"),"nodes":len(g.list_all_nodes()),"events":{}, "defaults":[]}
for ev in ("ReceiveBeginPlay","ReceiveTick","ReceiveEndPlay"):
    n=g.find_event_node(ev)
    data["events"][ev]=len(L.find_then_pin(n).list_connected_pins())
for node in g.list_all_nodes():
    for p in L.list_input_pins(node):
        v=str(p.get_pin_value())
        if any(x in v for x in ("4800","6400","TargetActor","CandidateActor","/Characters/Monster/","DNDIdleSleep3716","AIController","BP_DNDIdleSample")):
            data["defaults"].append([str(L.get_node_title(node)),str(p.get_pin_name()),v])
assert data["startEnabled"] and all(data["events"].values()),data
Path(__file__).with_name("compiled-manager.json").write_text(json.dumps(data,indent=2),encoding="utf8")
u.log("Verified persisted manager: "+str(data))

