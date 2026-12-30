"""Import the five original RGBA PNGs into the Windows UI Texture2D packages."""
import json
from pathlib import Path
import unreal

ROOT = Path(__file__).resolve().parent
CONTENT_PATH = "/Game/DNDLocal/CraftingStones"
STONES = ("Chaos", "Divine", "Exalt", "Annul", "Fracture")
def enum_value(enum_type, canonical_name):
    names = [name for name in dir(enum_type) if name.replace("_", "").lower() == canonical_name]
    name, = names
    return getattr(enum_type, name)


settings = {
    "compression_settings": unreal.TextureCompressionSettings.TC_EDITOR_ICON,
    "lod_group": enum_value(unreal.TextureGroup, "texturegroupui"),
    "mip_gen_settings": enum_value(unreal.TextureMipGenSettings, "tmgsnomipmaps"),
    "srgb": True,
    "compression_no_alpha": False,
    "never_stream": True,
    "virtual_texture_streaming": False,
}

tasks = []
for stone in STONES:
    name = f"T_CraftStone_{stone}"
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(ROOT / "SourcePNG" / f"{name}.png"))
    task.set_editor_property("destination_path", CONTENT_PATH)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("factory", unreal.TextureFactory())
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    tasks.append(task)

unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

report = []
for stone, task in zip(STONES, tasks, strict=True):
    name = f"T_CraftStone_{stone}"
    path = f"{CONTENT_PATH}/{name}.{name}"
    texture, = task.get_objects()
    if not isinstance(texture, unreal.Texture2D) or texture.get_path_name() != path:
        raise RuntimeError(f"Unexpected asset for {stone}: {texture.get_path_name()}")
    for key, value in settings.items():
        texture.set_editor_property(key, value)
    if not unreal.EditorAssetLibrary.save_loaded_asset(texture):
        raise RuntimeError(f"Could not save {path}")
    report.append({
        "stone": stone,
        "objectPath": path,
        "size": [texture.blueprint_get_size_x(), texture.blueprint_get_size_y()],
        "settings": {key: str(texture.get_editor_property(key)) for key in settings},
    })

(ROOT / "import-result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
