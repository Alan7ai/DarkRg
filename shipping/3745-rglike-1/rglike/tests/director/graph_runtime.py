"""Record and interpret the Blueprint nodes used by the offline director tests."""

from dataclasses import dataclass, field
from operator import add, eq, ge, gt, le, lt, mul, ne, sub
from types import SimpleNamespace as Object


@dataclass(eq=False)
class Node:
    name: str
    inputs: dict = field(default_factory=dict)
    edges: dict = field(default_factory=dict)
    owner: str = ""


class Graph:
    def __init__(self):
        self.entry = Node("entry")
        self.parameters = {}

    def add_get_member_variable_node(self, name, _owner):
        return Node("member", {"field": name})

    def add_graph_input_parameter(self, name, kind):
        assert name not in self.parameters, name
        self.parameters[name] = kind


DEFAULTS = {"int": 0, "real": 0.0, "bool": False, "string": "", "object": None, "array": list}
NUMBER_OPS = {"Add": add, "Subtract": sub, "Multiply": mul, "EqualEqual": eq, "NotEqual": ne,
              "Greater": gt, "GreaterEqual": ge, "Less": lt, "LessEqual": le}


def as_bool(value):
    if isinstance(value, str):
        assert value in ("true", "false"), value
        return value == "true"
    assert isinstance(value, bool), value
    return value


class GraphRuntime:
    def __init__(self, schema):
        self.graphs = {}
        self.fields = {}
        self.state = {}
        self.slots = {}
        self.after_save = None
        self.timers = set()
        self.effects = []
        self.callbacks = {}
        self.time = 0.0
        self.authority = True
        self.player = Object(PlayerState=object())
        self.controller = Object(pawn=self.player)
        self.manager = object()
        self.view = Object()
        self.env = {
            "u": Object(BlueprintGraphEditor=Object(get_graph_editor_by_name=self.graph)),
            "L": Object(add_member_variable=self.declare, get_basic_type_by_name=lambda t: t,
                        get_array_type=lambda _: "array", get_object_reference_type=lambda _: "object",
                        add_function_graph=self.add_graph, generated_class=lambda _: Object(get_path_name=lambda: "manager")),
            "bp": self.manager, "rgl_format": schema,
            "record_class": Object(get_path_name=lambda: "record"),
            "rgl_view_class": Object(get_path_name=lambda: "view"),
            "entry": lambda: (self.env["g"].entry, "then"), "call": self.call,
            "value": self.value, "wire": self.wire, "after": self.after, "join": self.join,
            "foreach": lambda edge, items: self.after(edge, Node("foreach", {"items": items}))[0],
            "get": self.get, "store": self.store, "branch": self.branch,
            "valid": lambda obj: self.value("KismetSystemLibrary", "IsValid", Object=obj),
            "equal": lambda a, b: self.value("KismetMathLibrary", "EqualEqual_ObjectObject", A=a, B=b),
            "now": lambda: self.value("GameplayStatics", "GetTimeSeconds"),
            "current_manager": lambda: self.manager,
            "length": lambda array: self.value("KismetArrayLibrary", "Array_Length", TargetArray=array),
            "item": lambda array, index: (self.call("KismetArrayLibrary", "Array_Get", TargetArray=array,
                                                    Index=index), "Item"),
            "plan_between": lambda n, lo, hi: self.value("KismetMathLibrary", "InRange_IntInt",
                Value=n, Min=lo, Max=hi, InclusiveMin="true", InclusiveMax="true"),
            "append": lambda src, name, data: self.after(src, self.call("KismetArrayLibrary", "Array_Add",
                TargetArray=self.get(name), NewItem=data)),
            "reset_ref": lambda src, name: self.store(src, name, None),
        }
        self.env["size_is"] = lambda ary, size: self.value("KismetMathLibrary", "EqualEqual_IntInt",
                                                           A=self.env["length"](ary), B=str(size))

    def load(self, path):
        exec(compile(path.read_text(encoding="utf8"), str(path), "exec"), self.env)

    def declare(self, _bp, name, kind):
        assert name not in self.fields, name
        self.fields[name] = kind
        self.state[name] = [] if kind == "array" else DEFAULTS[kind]
        return True

    def add_graph(self, _bp, name):
        assert name not in self.graphs, name
        self.graphs[name] = Graph()

    def graph(self, _bp, name):
        return self.graphs[name]

    @staticmethod
    def wire(node, name, data):
        assert name not in node.inputs, (node.name, name)
        node.inputs[name] = data

    @staticmethod
    def after(source, target):
        node, output = source
        assert output not in node.edges, (node.name, output, target.name)
        node.edges[output] = target
        return target, "then"

    def join(self, *sources):
        node = Node("branch", {"condition": "true"})
        for source in sources:
            self.after(source, node)
        return node, "then"

    def call(self, owner, name, /, **args):
        if owner == "manager" and name in self.graphs:
            assert args.keys() == self.graphs[name].parameters.keys(), (name, args.keys())
        return Node(name, args, owner=owner)

    def value(self, owner, name, /, **args):
        return self.call(owner, name, **args), "ReturnValue"

    def get(self, name):
        assert name in self.fields, ("undeclared field", name)
        return Node("get", {"field": name}), "value"

    def set(self, name, value):
        kind = self.fields[name]
        coerce = {"int": int, "real": float, "bool": as_bool, "string": str, "array": list}
        self.state[name] = coerce[kind](value) if kind in coerce else value

    def store(self, source, name, data):
        assert name in self.fields, ("undeclared field", name)
        return self.after(source, Node("set", {"field": name, "value": data}))

    def branch(self, source, condition):
        node = Node("branch", {"condition": condition})
        return self.after(source, node), (node, "else")

    def read(self, pin, frame):
        if isinstance(pin, tuple) and len(pin) == 2 and isinstance(pin[0], Node):
            node, output = pin
            return (frame[node] if node in frame else self.operation(node, frame))[output]
        return pin

    def operation(self, node, frame):
        name = node.name
        a = {key: self.read(value, frame) for key, value in node.inputs.items()}
        if name == "get":
            return {"value": self.state[a["field"]]}
        if name == "member":
            return {a["field"]: getattr(a["self"], a["field"])}
        if name == "set":
            self.set(a["field"], a["value"])
            return {}
        if name.startswith("Array_"):
            return self.array(name, a)
        if name == "Split":
            left, found, right = a["SourceString"].partition(a["InStr"])
            return {"ReturnValue": bool(found), "LeftS": left if found else "", "RightS": right}
        if node.owner == "manager":
            if name in self.graphs:
                self.run(name, **a)
            else:
                self.effects.append((name, a))
                self.callbacks[name](**a)
            return {}
        if node.owner == "view" or node.owner.startswith("/Script/UMG.") and name != "Create":
            assert a.pop("self") is self.view
            self.effects.append((name, a))
            if name in self.callbacks:
                self.callbacks[name](**a)
            return {}
        if name in ("K2_SetTimer", "K2_ClearTimer"):
            if name == "K2_SetTimer":
                self.timers.add(a["FunctionName"])
            else:
                self.timers.discard(a["FunctionName"])
            return {}
        if name == "SetObjectPropertyByName":
            assert a["Object"] is self.manager
            self.set(a["PropertyName"], a["Value"])
            return {}
        if name == "SaveGameToSlot":
            rows = list(a["SaveGameObject"].Events)
            self.effects.append((name, {"slot": a["SlotName"], "rows": rows}))
            self.slots[a["SlotName"]] = rows
            if self.after_save is not None:
                self.after_save(a["SlotName"], rows)
            return {"ReturnValue": True}
        return {"ReturnValue": self.return_value(name, a)}

    @staticmethod
    def array(name, a):
        target = a["TargetArray"]
        if name == "Array_Get":
            index = int(a["Index"])
            return {"Item": target[index] if 0 <= index < len(target) else ""}
        if name == "Array_Length":
            return {"ReturnValue": len(target)}
        if name == "Array_Add":
            target.append(a["NewItem"])
        elif name == "Array_Remove":
            target.pop(int(a["Index"]))
        elif name == "Array_Append":
            target.extend(a["SourceArray"])
        elif name == "Array_Clear":
            target.clear()
        else:
            raise AssertionError(name)
        return {}

    def return_value(self, name, a):
        if name == "IsValid":
            return a["Object"] is not None
        if name == "EqualEqual_ObjectObject":
            return a["A"] is a["B"]
        if name == "HasAuthority":
            return self.authority
        if name == "IsLocalController":
            return a["self"] is self.controller
        if name == "GetPlayerController":
            return self.controller
        if name == "GetPlayerPawn":
            return self.player
        if name == "K2_GetPawn":
            return a["self"].pawn
        if name == "GetTimeSeconds":
            return self.time
        if name == "Create":
            return self.view
        if name == "CreateSaveGameObject":
            return Object(Events=[])
        if name == "DoesSaveGameExist":
            return a["SlotName"] in self.slots
        if name == "LoadGameFromSlot":
            rows = self.slots.get(a["SlotName"])
            return Object(Events=list(rows)) if rows is not None else None
        if name == "EqualEqual_StrStr":
            return a["A"] == a["B"]
        if name == "Len":
            return len(a["S"])
        if name == "StartsWith":
            return a["SourceString"].startswith(a["InPrefix"])
        if name == "Concat_StrStr":
            return a["A"] + a["B"]
        if name == "SelectString":
            return a["A"] if as_bool(a["bPickA"]) else a["B"]
        if name == "Conv_StringToText":
            return a["InString"]
        if name == "Conv_StringToDouble":
            return float(a["InString"] or 0)
        if name == "Conv_IntToString":
            return str(int(a["InInt"]))
        if name == "FTrunc":
            return int(a["A"])
        if name == "MakeVector":
            return tuple(float(a[axis]) for axis in "XYZ")
        if name == "ParseIntoArray":
            entries = a["SourceString"].split(a["Delimiter"])
            return [part for part in entries if part or not as_bool(a["CullEmptyStrings"])]
        if name == "InRange_IntInt":
            assert as_bool(a["InclusiveMin"]) and as_bool(a["InclusiveMax"])
            return int(a["Min"]) <= int(a["Value"]) <= int(a["Max"])
        if name in ("BooleanOR", "BooleanAND", "EqualEqual_BoolBool", "NotEqual_BoolBool"):
            left, right = as_bool(a["A"]), as_bool(a["B"])
            return {"BooleanOR": left or right, "BooleanAND": left and right,
                    "EqualEqual_BoolBool": left == right, "NotEqual_BoolBool": left != right}[name]
        op, kind = name.split("_", maxsplit=1)
        number = {"IntInt": int, "DoubleDouble": float}[kind]
        return NUMBER_OPS[op](number(a["A"]), number(a["B"]))

    def run(self, name, **args):
        graph = self.graphs[name]
        assert args.keys() == graph.parameters.keys(), (name, args.keys())
        frame = {graph.entry: args}
        self.walk(graph.entry, "then", frame)

    def walk(self, source, edge, frame):
        while edge in source.edges:
            source = source.edges[edge]
            edge = "then"
            if source.name == "branch":
                edge = "then" if as_bool(self.read(source.inputs["condition"], frame)) else "else"
            elif source.name == "foreach":
                for index, row in enumerate(self.read(source.inputs["items"], frame)):
                    self.walk(source, "LoopBody", {**frame, source: {"Array Element": row, "Array Index": index}})
                edge = "Completed"
            else:
                frame[source] = self.operation(source, frame)
