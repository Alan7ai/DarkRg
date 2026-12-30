"""Offline check of the actual authored room caption nodes and native exit receipts."""
from itertools import product
from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parents[2]
project = root.parents[1]
sys.path.insert(0, str(root / "framework/ue"))
from room_adapter import floor_captions, generate

plan = json.loads((root / "framework/layout/campaign-three.json").read_text(encoding="utf-8"))
labels = floor_captions(plan)
assert labels == {"crypt": "正在进入第二层…", "inferno": "正在进入第三层…"}
plan["floors"].reverse()
assert floor_captions(plan) == labels
plan["floors"][0]["transit"] = {"target": "ruins"}
try:
    floor_captions(plan)
except ValueError as error:
    assert "cycle" in str(error)
else:
    raise AssertionError("A cyclic campaign cannot generate numbered labels")

source = generate()
assert source.count("due = show_next_floor(due)") == 1
assert source.count("advance=show_next_floor(advance)") == 1
assert source.count('ready=store(ready,"NextFloorShown3745","false")') == 1
assert "正在返回大厅" not in source  # handled by the native portal
start = source.index('_,show = branch(entry(),get("NextFloorShown3745"))')
end = source.index("\n", source.index("Caption=", source.index("after(lower,call(", start)))
fragment = compile(source[start:end], "<ShowNextFloor3745>", "exec")


def replay(shown, sealed, ready, inferno):
    state = dict(NextFloorShown3745=shown, PlanVisitSealed=sealed,
                 PlanReady=ready, InfernoActive3745=inferno)
    seen = []

    def store(edge, name, value):
        if edge:
            state[name] = value == "true"
        return edge

    def call(owner, function, Caption):
        assert function == "ShowRoomTime"
        return Caption

    class Library:
        @staticmethod
        def generated_class(bp):
            return Library

        @staticmethod
        def get_path_name():
            return "manager"

    graph = dict(entry=lambda: True, get=state.__getitem__, store=store, L=Library, bp=None,
                 branch=lambda edge, test: (edge and test, edge and not test),
                 call=call, after=lambda edge, caption: edge and seen.append(caption))
    for _ in range(5):
        exec(fragment, graph)
    expected = labels["inferno" if inferno else "crypt"]
    assert seen == ([expected] if not shown and ready and sealed else []), (state, seen)


for combination in product((False, True), repeat=4):
    replay(*combination)

# All three captures took the stock extraction edge. They do not contain
# localized HUD text or display duration. Do not infer either from these files.
samples = {
    "ruins": project / "runtime/runs/InventoryRoundtrip-20261208-195207801",
    "crypt": project / "runtime/runs/InventoryRoundtrip-20261219-103714399/round-f0a5953e-bc68-4bb0-b3dd-42ad34298909",
    "inferno": root / "runtime/runs/InventoryRoundtrip-20261219-140231174",
}
for floor, directory in samples.items():
    data = json.loads((directory / "escape-call-observation.json").read_text(encoding="utf-8-sig"))
    assert data["status"] == "native_edge_returned" and data["finalStatus"] == 100, floor
    assert data["calls"] == data["completed"] == data["accepted"] == 1, floor
print(json.dumps(dict(captionCases=16, polls=5, nativeExitReceipts=list(samples),
                      nativeCaptionObservedByScript=False)))
