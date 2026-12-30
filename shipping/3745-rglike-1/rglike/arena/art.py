"""Original art for the two existing brushes in the local mode selector."""
from pathlib import Path
import struct

SOURCE = Path(__file__).resolve().parents[2] / "research/lower-floor-3744/Saved/Package3744/ArenaArt"
ROOT = Path("Content/DungeonCrawler/UI/Resources")
# Each original UI control expects its own aspect ratio.
ART = (
    ("ThreePaths", "Worldmap", "WorldMap_TheArena_BG", 608, 700, "d96fc8110756239000000001"),
    ("ThreePathsWide", "IconDungeon", "Icon_Dungeon_Arena", 604, 232, "e82b74cf950aeb1c00000001"),
)


def author(u):
    library = u.EditorAssetLibrary
    for image, folder, name, width, height, _ in ART:
        directory = "/Game/" + (ROOT / folder).relative_to("Content").as_posix()
        file = SOURCE / (image + ".png")
        with file.open("rb") as stream:
            header = stream.read(24)
        assert header[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", header[-8:]) == (width, height)
        if not library.does_directory_exist(directory):
            assert library.make_directory(directory)
        task = u.AssetImportTask()
        for key, value in dict(filename=str(file), destination_path=directory, destination_name=name,
                               replace_existing=True, replace_existing_settings=True, automated=True,
                               save=False, factory=u.TextureFactory()).items():
            task.set_editor_property(key, value)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        texture, = task.get_objects()
        assert isinstance(texture, u.Texture2D)
        assert texture.get_path_name() == f"{directory}/{name}.{name}", texture.get_path_name()
        for key, value in (
            ("lod_group", u.TextureGroup.TEXTUREGROUP_UI),
            ("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON),
            ("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
            ("never_stream", True), ("srgb", True),
        ):
            texture.set_editor_property(key, value)
        assert (texture.blueprint_get_size_x(), texture.blueprint_get_size_y()) == (width, height)
        assert library.save_loaded_asset(texture, only_if_is_dirty=False)
        u.log(f"RGL mode art {width}x{height} {texture.get_path_name()}")


if __name__ == "__main__":
    import unreal
    author(unreal)
