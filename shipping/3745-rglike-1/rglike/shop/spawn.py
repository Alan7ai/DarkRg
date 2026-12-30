"""Author the Roguelike manager's isolated native shop spawn functions."""

from pathlib import Path


_SPAWNER_CLASS = ('/Game/DungeonCrawler/Core/Game/Spawner/'
                  'BP_GameSpawner.BP_GameSpawner_C')
_SMUGGLER_CLASS = ('/Game/DungeonCrawler/Characters/Npc/GoblinSmuggler/'
                   'BP_GoblinSmuggler.BP_GoblinSmuggler_C')
_SPAWNER_DATA = ('/Game/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/'
                 'Id_Spawner_New_NPC_GoblinSmuggler.Id_Spawner_New_NPC_GoblinSmuggler')


def declare_source():
    return '''
for _shop_name, _shop_type in (
    ("RglSmuggler3745", L.get_object_reference_type(u.Actor)),
    ("RglSmugglerSpawner3745", L.get_object_reference_type(u.Actor)),
    ("RglSmugglerOwner3745", L.get_object_reference_type(u.PlayerController)),
    ("RglSmugglerActorClass3745", L.get_class_reference_type(u.Actor)),
    ("RglSmugglerSpawnerClass3745", L.get_class_reference_type(u.Actor)),
    ("RglSmugglerCandidate3745", L.get_object_reference_type(u.Actor)),
    ("RglSmugglerReady3745", L.get_basic_type_by_name("bool")),
    ("RglSmugglerBusy3745", L.get_basic_type_by_name("bool")),
    ("RglSmugglerClosePending3745", L.get_basic_type_by_name("bool")),
    ("RglSmugglerAttempted3745", L.get_basic_type_by_name("bool")),
    ("RglSmugglerMatches3745", L.get_basic_type_by_name("int")),
):
    assert L.add_member_variable(bp, _shop_name, _shop_type), _shop_name
for _shop_name in ("RglOpenSmuggler3745", "RglCloseSmuggler3745", "RglFindOwnedSmuggler3745"):
    L.add_function_graph(bp, _shop_name)
'''


def graph_source():
    paths = (f'\n_RGL_SPAWNER_CLASS = {_SPAWNER_CLASS!r}\n'
             f'_RGL_SMUGGLER_CLASS = {_SMUGGLER_CLASS!r}\n'
             f'_RGL_SMUGGLER_SPAWNER_DATA = {_SPAWNER_DATA!r}\n')
    return paths + Path(__file__).with_name('spawn_graph.py').read_text(encoding='utf-8')
