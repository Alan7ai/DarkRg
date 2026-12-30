"""UE 5.8 commandlet for the single Cursed Fortune statue in the isolated project."""
import hashlib
import json
from pathlib import Path

import unreal as u


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "qa/shrine-model/GPTFortune.fbx"
PROOF = ROOT / "qa/shrine-ue"
MESH = "SM_Cursed_Shrine_Fortune_01"
STATUE = "/Game/DungeonCrawler/Props/Common/Statue"
BASE = "MI_Cursed_Shrine_Fortune_01"
SLOT = "MI_Statue01_Var1"
LOCAL = "/Game/DNDLocal/Shrine"
STONES = {
    "Ivory": ((.70, .65, .53), .73),
    "Limestone": ((.43, .385, .31), .81),
    "Basalt": ((.115, .095, .09), .66),
}
LIB = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
# Commandlets may not instantiate the interactive mesh editor subsystem.
# These mesh-only operations have no dependency on an open editor or its state.
EDITOR = (u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
          or u.get_default_object(u.StaticMeshEditorSubsystem))
MAT = u.MaterialEditingLibrary


def configure(obj, **values):
    for name, value in values.items():
        obj.set_editor_property(name, value)
    return obj


def local_asset(folder, name, kind, factory):
    path = f"{folder}/{name}"
    asset = (LIB.load_asset(path) if LIB.does_asset_exist(path)
             else TOOLS.create_asset(name, folder, kind, factory()))
    assert isinstance(asset, kind), path
    return asset


def stone(name, rgb, roughness):
    mat = local_asset(LOCAL, "M_GPT" + name, u.Material, u.MaterialFactoryNew)
    MAT.delete_all_material_expressions(mat)
    configure(mat, two_sided=True)
    def node(kind, x, y, **properties):
        return configure(MAT.create_material_expression(mat, kind, x, y), **properties)
    tint = node(u.MaterialExpressionConstant3Vector, -680, -200, constant=u.LinearColor(*rgb, 1))
    baked = node(u.MaterialExpressionVertexColor, -680, 40)
    multiply = node(u.MaterialExpressionMultiply, -350, -110)
    rough = node(u.MaterialExpressionConstant, -300, 180, r=roughness)
    assert MAT.connect_material_expressions(tint, "", multiply, "A")
    assert MAT.connect_material_expressions(baked, "", multiply, "B")
    assert MAT.connect_material_property(multiply, "", u.MaterialProperty.MP_BASE_COLOR)
    assert MAT.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MAT.recompile_material(mat)
    assert LIB.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def import_statue():
    # Match the Blender FBX unit conversion, split normals and the nine original UCX hulls.
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "Interchange.FeatureFlags.Import.FBX 0")
    options = configure(u.FbxImportUI(), automated_import_should_detect_type=False,
                        mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,
                        import_mesh=True, import_as_skeletal=False, import_animations=False,
                        import_materials=False, import_textures=False, override_full_name=True)
    configure(options.static_mesh_import_data, convert_scene=True, convert_scene_unit=True,
              force_front_x_axis=False, combine_meshes=True, auto_generate_collision=False,
              one_convex_hull_per_ucx=True, build_nanite=False, generate_lightmap_u_vs=False,
              reorder_material_to_fbx_order=True,
              normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
              vertex_color_import_option=u.VertexColorImportOption.REPLACE)
    task = configure(u.AssetImportTask(), filename=str(SOURCE), automated=True, save=False,
                     destination_path=STATUE + "/Meshes", destination_name=MESH,
                     options=options, factory=u.FbxFactory(), replace_existing=True,
                     replace_existing_settings=True)
    TOOLS.import_asset_tasks([task])
    objects = list(task.get_objects())
    assert len(objects) == 1 and isinstance(objects[0], u.StaticMesh), objects
    mesh = objects[0]
    assert mesh.get_path_name() == f"{STATUE}/Meshes/{MESH}.{MESH}", mesh.get_path_name()
    return mesh


def build():
    assert Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() == (
        ROOT / "research/lower-floor-3744").resolve()
    assert SOURCE.is_file()
    mesh = import_statue()
    box = mesh.get_bounding_box()
    bounds = {key: [v.x, v.y, v.z] for key, v in (("min", box.min), ("max", box.max))}
    expected = json.loads(SOURCE.with_name("bounds.json").read_text(encoding="utf-8"))
    assert all(abs(bounds[k][i] - expected[k][i]) < .5 for k in bounds for i in range(3)), (bounds, expected)
    assert 175 < bounds["max"][2] - bounds["min"][2] < 235, bounds
    hulls = EDITOR.get_convex_collision_count(mesh)
    assert hulls == 9, hulls
    # The original MI is resolved by object path in the game. Never ship this editor proxy.
    base = local_asset(STATUE + "/Materials", BASE, u.MaterialInstanceConstant,
                       u.MaterialInstanceConstantFactoryNew)
    MAT.set_material_instance_parent(base, LIB.load_asset("/Engine/EngineMaterials/DefaultMaterial"))
    assert LIB.save_loaded_asset(base, only_if_is_dirty=False)
    slots = [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")]
    assert len(slots) == 4 and slots[0] == SLOT and set(slots[1:]) == set(STONES), slots
    for index, name in enumerate(slots):
        mesh.set_material(index, base if name == SLOT else stone(name, *STONES[name]))
    # Use the four distance thresholds of the stock statue, including its nearest full-detail LOD.
    levels = [(1., 1.), (.65, .8), (.35, .4), (.17, .25)]
    settings = [configure(u.StaticMeshReductionSettings(), percent_triangles=ratio, screen_size=size)
                for ratio, size in levels]
    options = configure(u.StaticMeshReductionOptions(), auto_compute_lod_screen_size=False,
                        reduction_settings=settings)
    assert EDITOR.set_lods(mesh, options) == len(levels)
    assert LIB.save_loaded_asset(mesh, only_if_is_dirty=False)
    lods = [dict(vertices=EDITOR.get_number_verts(mesh, i), sections=mesh.get_num_sections(i),
                 threshold=size) for i, (_, size) in enumerate(levels)]
    # The small dark eye accents can disappear in the last reduction.
    assert lods[0]["sections"] == 4
    assert all(3 <= row["sections"] <= 4 and row["vertices"] > 0 for row in lods), lods
    materials = {name: mesh.get_material(i).get_path_name() for i, name in enumerate(slots)}
    receipt = dict(asset=mesh.get_path_name(), bounds=bounds, materials=materials, hulls=hulls,
                   lods=lods, sourceSHA256=hashlib.sha256(SOURCE.read_bytes()).hexdigest())
    PROOF.mkdir(exist_ok=True)
    (PROOF / "author.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    u.log("3745 Cursed Fortune isolated static mesh " + json.dumps(receipt))


build()
