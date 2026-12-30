"""Original campaign art. Keep the source pixels and an editor-reimportable texture."""
from pathlib import Path
import struct

ART = ("WarRoom", "RelicCard", "Astrolabe", "HeraldPlate", "TraitAtlas")
FOLDER = "/Game/DNDLocal/Roguelike"
ASSETS = tuple(f"T_DNDRgl{name}" for name in ART)
SOURCE = Path(__file__).resolve().parents[1] / "ui_art"


def texture(u, name):
    assert name in ART
    value = u.load_asset(f"{FOLDER}/T_DNDRgl{name}")
    assert isinstance(value, u.Texture2D), name
    return value


def import_textures(u):
    library = u.EditorAssetLibrary
    tasks = []
    data = {}
    if not library.does_directory_exist(FOLDER):
        assert library.make_directory(FOLDER)
    for name, asset in zip(ART, ASSETS):
        png = SOURCE / (name + ".png")
        with png.open("rb") as f:
            header = f.read(24)
        assert header[:8] == b"\x89PNG\r\n\x1a\n"
        data[name] = struct.unpack(">II", header[-8:])
        task = u.AssetImportTask()
        for key, val in dict(filename=str(png), destination_path=FOLDER, destination_name=asset,
                             replace_existing=True, replace_existing_settings=True, automated=True,
                             save=False, factory=u.TextureFactory()).items():
            task.set_editor_property(key, val)
        tasks.append(task)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for name, task in zip(ART, tasks):
        imported = task.get_objects()
        assert len(imported) == 1 and isinstance(imported[0], u.Texture2D), (name, imported)
        t = imported[0]
        assert t.get_name() == "T_DNDRgl" + name, t.get_path_name()
        for prop, value in (
            ("lod_group", u.TextureGroup.TEXTUREGROUP_UI),
            ("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON),
            ("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
            ("never_stream", True), ("srgb", True)):
            t.set_editor_property(prop, value)
        assert (t.blueprint_get_size_x(), t.blueprint_get_size_y()) == data[name], (name, data[name])
        assert library.save_loaded_asset(t, only_if_is_dirty=False), name
        u.log(f"RGL artwork {name} {data[name]} {t.get_path_name()}")


if __name__ == "__main__":
    import unreal
    import_textures(unreal)
