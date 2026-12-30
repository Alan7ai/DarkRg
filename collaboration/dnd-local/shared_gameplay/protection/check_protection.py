"""Read-only catalog and generated manager checks. Run with python -B."""
import json
from pathlib import Path
import subprocess
import sys
import textwrap

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
import protection
sys.path.insert(0, str(ROOT / "candidates/3745-rglike-1/rglike/tests/director"))
from graph_runtime import GraphRuntime, Node


CHANNELS = ("PhysicalShield", "MagicalShield", "MaxPhysicalShield", "MaxMagicalShield")
EVENTS = {"PotionConsume": "Ability.Player.Act.Item.Consume", "DrinkStart": "Event.Item.Consume.Start",
          "DrinkEnd": "Event.Item.Consume.End", "DrinkSuccess": "State.Character.Act.Drink.Success"}
TASKS = CHANNELS + ("PotionUse", "PhysicalPotion", "MagicalPotion") + tuple(EVENTS)


class PotionRuntime(GraphRuntime):
    """Execute the generated branches. Only UE's async delegates are simulated."""
    def __init__(self):
        super().__init__(None)
        self.active = {}
        self.notes = []
        self.callbacks["QueueSkillTrace3745"] = lambda Row: self.notes.append(Row)
        self.env["u"].Vector2D = lambda: None
        self.env["pin"] = lambda n, label, output: (n, label)
        self.env.update(actions=["WaitForAttributeChanged"], gas="GAS",
                        hallway_text=lambda _, pin: self.value("test", "Text", obj=pin),
                        crypt_actor_field=lambda row, label, data: self.value("test", "Field", row=row, label=label, data=data))
        for field in ("EndingRound3744", "SkillTraceClosed3745"):
            self.declare(None, field, "bool")
        for field in ("RoundPawn3744", *(k+"Trace3745" for k in TASKS)):
            self.declare(None, field, "object")
        self.declare(None, "Attributes", "array")
        self.state.update(Attributes=["DCAttributeSet."+k for k in (*CHANNELS, "Health")],
                          RoundPawn3744=self.player)

    def operation(self, node, frame):
        if node.name == "BreakGameplayEventData":
            return self.read(node.inputs["GameplayEventData"], frame)
        if node.name.startswith("Wait"):
            target = self.read(node.inputs["TargetActor"], frame)
            assert target is self.player
            assert node not in self.active
            self.active[node] = {k: self.read(v, frame) for k, v in node.inputs.items()}
            return {"AsyncTaskProxy": node}
        if node.name == "EndAction":
            del self.active[self.read(node.inputs["self"], frame)]
            return {}
        return super().operation(node, frame)

    def return_value(self, name, a):
        if name == "IsValid" and "Attribute" in a:
            return bool(a["Attribute"])
        if name == "GetDebugStringFromGameplayAttribute":
            return a["Attribute"]
        if name == "GetDebugStringFromGameplayTagContainer":
            return ",".join(a["TagContainer"])
        if name == "Text":
            return str(a["obj"])
        if name == "Field":
            return a["row"]+" | "+a["label"]+"="+a["data"]
        return super().return_value(name, a)

    def graph_code(self, name, code, origin):
        self.add_graph(None, name)
        graph = self.env["g"] = self.graphs[name]
        graph.list_available_nodes = lambda _: ["WaitGameplayEventToActor","WaitGameplayTagCountChangedOnActor","BreakGameplayEventData"]
        graph.create_node_from_name = lambda key, *_: Node(key)
        self.env[origin] = graph.entry, "then"
        exec(textwrap.dedent(code), self.env)


def exercise(source):
    rt = PotionRuntime()
    assert protection._SHIELDS in source and protection._RETIRE in source and protection._QUEUE in source
    rt.graph_code("Attach", protection._SHIELDS, "attach")
    rt.graph_code("Retire", protection._RETIRE, "end_retirement")
    rt.graph_code("CheckQueue", protection._QUEUE + '    after(source,call("manager","QueueSkillTrace3745",Row=(entry()[0],"Row")))\n', "source")
    rt.graphs["CheckQueue"].parameters["Row"] = "string"
    rt.run("Attach")
    assert len(rt.active) == len(TASKS) == 11
    for task, event in EVENTS.items():
        args = rt.active[rt.state[task+"Trace3745"]]
        assert args["EventTag"] == f'(TagName="{event}")'
        assert args["OnlyMatchExact"] == "true" and args["OnlyTriggerOnce"] == "false"
    def emit(task, pin, **payload):
        node = rt.state[task+"Trace3745"]
        assert node in rt.active
        rt.walk(node, pin, {node: payload})
    for closed in (False, True):
        rt.state["SkillTraceClosed3745"] = closed
        rt.notes.clear()
        rt.run("CheckQueue", Row="SkillAction3745=other")
        assert bool(rt.notes) != closed
        rt.run("CheckQueue", Row="Protection3745=Consume")
        assert rt.notes[-1] == "Protection3745=Consume"
        rt.notes.clear()
        emit("DrinkStart", "EventReceived")
        emit("DrinkEnd", "EventReceived")
        assert [s.split(" | ")[0] for s in rt.notes] == ["Protection3745=DrinkStart", "Protection3745=DrinkEnd"]
        for item in ("Id.Item.ProtectionPotion","Id.Item.MagicProtectionPotion","Id.Item.HealingPotion"):
            emit("DrinkSuccess", "EventReceived", Payload={"InstigatorTags":[item]})
            assert rt.notes[-1].startswith("Protection3745=DrinkSuccess | ")
            assert rt.notes[-1].endswith(" | instigatorTags="+item)
        emit("PotionUse", "TagCountChanged", TagCount=1)
        emit("PotionConsume", "EventReceived")
        emit("PotionUse", "TagCountChanged", TagCount=0)
        for kind in ("Physical", "Magical"):
            emit(kind+"Potion", "TagCountChanged", TagCount=1)
            for field in (kind+"Shield", "Max"+kind+"Shield"):
                emit(field, "Changed", OldValue=0, NewValue=10)
                emit(field, "Changed", OldValue=10, NewValue=0)
            emit(kind+"Potion", "TagCountChanged", TagCount=0)
        assert len(rt.notes) == 20
        assert all(row.startswith("Protection3745=") for row in rt.notes)
    rt.player = object()
    emit("PotionConsume","EventReceived")
    assert len(rt.notes) == 20
    rt.run("Retire")
    rt.run("Retire")
    assert not rt.active and not rt.timers


def catalog():
    evidence = ROOT / "research/evidence"
    paths = set(protection.resources())
    assert len(paths) == len(list(protection.resources())) == 40
    assert "Data/Generated/V2/Item/ItemEffect/Id_ItemEffect_DrinkPotionActivateState" in paths
    for prefix in ("", "Magic"):
        assert f"Data/Generated/V2/MovementModifier/MovementModifier/Id_MovementModifier_{prefix}ProtectionPotionConsume" in paths
    with (evidence / "asset-index.tsv").open(encoding="utf-8") as f:
        for line in f:
            asset = line.split("\t")[1]
            paths.discard(asset.partition("/Content/DungeonCrawler/")[2].removesuffix(".uasset"))
    assert not paths, paths
    items = json.loads((evidence / "3094-native-all-item-catalog.json").read_text(encoding="utf-8"))
    records = {row["id"]: row for row in items["records"]}
    for family in ("ProtectionPotion", "MagicProtectionPotion", "HealingPotion"):
        for quality in range(1, 8):
            props = records[f"DesignDataItem:Id_Item_{family}_{quality}001"]["decoded"]["Properties"]
            assert props["IdTag[1]"]["TagName"] == "Id.Item." + family
    expected = set(map(protection.object_path, protection.resources()))
    for name in ("ProtectionPotion", "MagicProtectionPotion"):
        for quality in range(1, 8):
            key = f"DesignDataItem:Id_Item_{name}_{quality}001"
            props = records[key]["decoded"]["Properties"]
            assert props["UtilityType[10]"]["TagName"] == "Type.Item.Utility.Drink"
            for field, ability in (("SelfAbilities[36]", "DrinkPotionActivate"),
                                   ("Abilities[38]", f"{name}Consume_{quality}001")):
                ref, = props[field]
                path = ref["AssetPathName"]
                assert path in expected and path.endswith(".Id_ItemAbility_" + ability), key


def manager(version):
    sys.path.insert(0, str(ROOT / "candidates" / version / "framework/ue"))
    import room_adapter
    source = protection.install(room_adapter.generate())
    compile(source, version, "exec")
    assert protection.install(source) == source
    assert source.count("# SharedPotionProtection3745") == 1
    assert source.count("|".join(map(protection.object_path, protection.resources()))) == 1
    assert source.index("Protection3745=applied") < source.index('flow,_=branch(flow,get("SkillTraceHitSeen3745"))')
    assert source.count('stop,_=branch(entry(),valid(get("SkillTraceEffects3745")))') == 1
    name = "room_graph_3744.py" if version == "3745" else "rgl_graph.py"
    actual = ROOT / "candidates" / version / "research/lower-floor-3744/Saved/Package3744" / name
    installed = protection.install(actual.read_text(encoding="utf-8-sig"))
    compile(installed, name, "exec")
    exercise(installed)
    for code in (protection._PREPARE, protection._SHIELDS, protection._EFFECT):
        assert all(api not in code for api in ("ApplyGameplayEffect", "SetNumericAttribute",
                                               "ExecuteGameplayCue", "RemoveActiveGameplayEffect"))
    print(version, "generated manager OK")


if __name__ == "__main__":
    if sys.argv[1:] == ["--author-only"]:
        catalog()
        exercise(protection._SHIELDS + protection._RETIRE + protection._QUEUE)
        print("Author-only: 40 paths and 11 subscriptions OK. Candidate managers not checked.")
    elif len(sys.argv) == 2:
        manager(sys.argv[1])
    else:
        catalog()
        for candidate in ("3745", "3745-rglike-1"):
            subprocess.run([sys.executable, "-B", __file__, candidate], check=True)
        print("14 potion records, 40 package paths and 11 subscriptions OK")
