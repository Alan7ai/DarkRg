"""Check the generated author script and shipped icon references without UE."""
import ast
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
UE = HERE.parents[1] / "framework/ue"
sys.path.insert(0, str(UE))
from room_adapter import generate


def constants(path):
    tree = ast.parse(path.read_text(encoding="utf8"), filename=str(path))
    return {statement.targets[0].id: ast.literal_eval(statement.value) for statement in tree.body
            if isinstance(statement, ast.Assign) and isinstance(statement.value, (ast.Constant, ast.Dict))}


def main():
    for name in ("map_adapter", "map_widgets", "map_check", "exit_map_manager", "exit_map_widget"):
        path = UE / f"{name}.py"
        compile(path.read_text(encoding="utf8"), str(path), "exec")
    layer = constants(UE / "exit_map_widget.py")
    catalog = (HERE.parent / "icon-catalog/package-links.txt").read_text(encoding="utf-8-sig")
    roles = {"blue": "EscapePortalSolo", "red": "DownPortalSolo",
             "escape": "EscapeStair", "down": "DownStair"}
    for kind, role in roles.items():
        entry = catalog.split(f"/Art/MapIcon/MapIcon_{role}.uasset ", 1)[1].split("ASSET ", 1)[0]
        assert f'IMPORTED_PACKAGE 0 {layer["ICON_ROOT"]}{layer["TEXTURES"][kind]}\n' in entry, role
    assert layer["EXIT_LIMIT"] >= 50
    source = generate()
    header = source.index('g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ReadExitMap3745")')
    read = source[header:source.index('g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"OpenVisit3744")', header)]
    assert read.count('SlotName="DNDExitMap3745"') == 2
    assert '("DNDEXITS3745.1",get("PlanMatch"),get("PlanGeneration"),get("PlanDigest"))' in read
    assert read.index('"Array_Clear"') < read.index('"LoadGameFromSlot"') < read.index('"EqualEqual_StrStr"')
    assert 'store(source,"ExitRows3745",fields)' in read and '"SaveGameToSlot"' not in read
    assert 'PlanFields=get("PlanFields"), Ruins=phase(0), ExitRows=get("ExitRows3745")' in source
    assert 'native, attached = branch(attached, phase(0))' in source
    assert 'source = join(absent, unchanged, failed, native, no_label, text)' in source
    assert source.index('start = after(start,call(L.generated_class(bp).get_path_name(),"CloseCryptMaps"))') < (
        source.index('start = store(start, "Phase", "1")'))
    assert 'FunctionName="UpdateRuinsMap3745",Time=' in source
    assert source.count('"K2_ClearTimer",FunctionName="UpdateRuinsMap3745"') == 2
    print("Checked four original icon references, slot identity, native HUD branch and transition cleanup.")


if __name__ == "__main__":
    main()
