"""Author the Crypt exit changes and stage a standalone 3743 gameplay package."""
from pathlib import Path
from shutil import copyfile, copytree, ignore_patterns
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.with_name("lower-floor-3742")


def initialize():
    copyfile(BASE / "LowerFloor3742.uproject", HERE / "LowerFloor3743.uproject")
    copytree(BASE / "Config", HERE / "Config", dirs_exist_ok=True)
    config = HERE / "Config/DefaultEngine.ini"
    settings = config.read_text(encoding="utf-8-sig").replace((BASE / "DerivedDataCache").as_posix(), (HERE / "DerivedDataCache").as_posix())
    settings = settings.replace("(ProjectCache, ", "(ProjectCache, PreviousFloor3742, ", 1)
    settings = settings.replace("[DerivedDataCacheStores]", "[DerivedDataCacheStores]\n"
                                f"PreviousFloor3742=(Type=FileSystem, Path={(BASE / 'DerivedDataCache').as_posix()}, ReadOnly=true, DeleteUnused=false)")
    config.write_text(settings, encoding="utf-8")
    copytree(BASE / "Content", HERE / "Content", dirs_exist_ok=True, ignore=ignore_patterns("BP_DNDTransit3723.uasset"))
    (HERE / "Saved/Package3743").mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["init"]:
        initialize()
    else:
        # The widget and the Hallways navigation level retain their asset names.
        # The widget is rebuilt using the accepted author. All three go into the new container.
        builder = (BASE / "build_gameplay.py").read_text(encoding="utf-8")
        builder = builder.replace('"3734", "3742"', '"3734", "3743"').replace("Windows_20_P", "Windows_21_P")
        builder = builder.replace("for check in ('verify_graph', 'verify_crypt_hallway', 'verify_floor_retirement'):", "for check in ('verify_graph', 'verify_crypt_portals', 'crypt_transit_verify', 'crypt_fixed_verify', 'verify_seam_repair'):")
        exec(compile(builder, str(BASE / "build_gameplay.py"), "exec"), {"__name__": "__main__", "__file__": __file__})
