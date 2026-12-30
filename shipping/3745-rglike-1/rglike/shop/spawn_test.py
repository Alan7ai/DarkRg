"""Check spawn authorship without loading the game or Unreal Editor."""

from dataclasses import dataclass
from types import SimpleNamespace
import unittest

import spawn


@dataclass(frozen=True)
class Node:
    graph: str
    operation: str
    args: dict


class SpawnAuthorTest(unittest.TestCase):
    def test_graph_ownership_and_spawn_sequence(self):
        env = {"g": "EventGraph", "bp": object(), "manager_class": "Manager"}
        emitted = []

        def check(item):
            if isinstance(item, Node):
                self.assertEqual(item.graph, env["g"], item.operation)
            if isinstance(item, (tuple, list)):
                for value in item:
                    check(value)

        def node(operation, **args):
            for argument in args.values():
                check(argument)
            result = Node(env["g"], operation, args)
            emitted.append(result)
            return result

        env.update(
            u=SimpleNamespace(BlueprintGraphEditor=SimpleNamespace(get_graph_editor_by_name=lambda _bp, name: name)),
            call=lambda owner, operation, **args: node(operation, owner=owner, **args),
            value=lambda owner, operation, **args: node(operation, owner=owner, **args),
            get=lambda name: node("get", name=name),
            entry=lambda: (node("entry"), "then"),
            after=lambda source, target: (node("after", source=source, target=target), "then"),
            branch=lambda source, condition: tuple((node("branch", source=source, condition=condition), result)
                                                   for result in ("true", "false")),
            join=lambda *sources: (node("join", sources=sources), "then"),
            valid=lambda target: node("valid", target=target),
            equal=lambda a, b: node("equal", a=a, b=b),
            foreach=lambda source, array: node("foreach", source=source, array=array),
            store=lambda source, name, target: (node("store", source=source, name=name, target=target), "then"),
            reset_ref=lambda source, name: (node("reset", source=source, name=name), "then"),
            current_manager=lambda: node("self"),
        )
        exec(compile(spawn.graph_source(), "spawn_graph.py", "exec"), env)
        self.assertEqual(env["g"], "EventGraph")
        operations = [item.operation for item in emitted]
        self.assertEqual(operations.count("BeginDeferredActorSpawnFromClass"), 1)
        for prohibited in ("LoadLevelInstance", "SpawnMonster", "SpawnManually"):
            self.assertNotIn(prohibited, operations)
        native_config = next(item for item in emitted if item.operation == "SetObjectPropertyByName")
        self.assertEqual(native_config.args["PropertyName"], "SpawnerDataAsset")
        self.assertLess(operations.index("BeginDeferredActorSpawnFromClass"), emitted.index(native_config))
        self.assertLess(emitted.index(native_config), operations.index("FinishSpawningActor"))
        class_paths = [item.args["PathString"] for item in emitted if item.operation == "MakeSoftClassPath"]
        self.assertEqual(class_paths, [spawn._SMUGGLER_CLASS, spawn._SPAWNER_CLASS])
        config_paths = [item.args["PathString"] for item in emitted if item.operation == "MakeSoftObjectPath"]
        self.assertEqual(config_paths, [spawn._SPAWNER_DATA])
        ready = [item for item in emitted if item.operation == "store" and item.args["name"] == "RglSmugglerReady3745"]
        self.assertEqual([(item.graph, item.args["target"]) for item in ready], [
            ("RglCloseSmuggler3745", "false"), ("RglOpenSmuggler3745", "false"),
            ("RglOpenSmuggler3745", "true"),
        ])


if __name__ == "__main__":
    unittest.main()
