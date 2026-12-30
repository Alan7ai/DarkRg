"""Measure the UOverlay fields in independent unversioned UE 5.8 assets."""
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "framework/ue"))
import build
import stash_icons as ui


def panel_exports(data):
    # This self-contained fixture has no dependent packages. It only needs
    # the export names and the corresponding unversioned property values.
    header = struct.unpack_from("<15I", data)
    names = ui.host.zen.decode(data, 60)[0]
    rows = {}
    for i in range(header[8], header[9], 72):
        offset, size, index, extra = struct.unpack_from("<QQII", data, i)
        name = names[index][0]
        if extra:
            name += "_" + str(extra - 1)
        start = header[1] + offset
        rows[name] = data[start:start+size]
    return rows


def check(project):
    for directory in ("Content", "Config", "Saved", "Temp", "User"):
        (project / directory).mkdir()
    origin = build.DIR
    descriptor = project / "OverlayCheck.uproject"
    shutil.copyfile(origin / "LowerFloor3744.uproject", descriptor)
    shutil.copyfile(origin / "Config/DefaultEngine.ini", project / "Config/DefaultEngine.ini")
    ue = build.ue
    build.DIR = ue.BRANCH = project
    ue.WORK = project / "Saved/Package3744"
    ue.WORK.mkdir()
    ue.PROJECT = descriptor
    ue.COOK = project / "Saved/Cooked/Windows"
    build.editor("overlay", "-run=pythonscript", "-script="+(HERE/"overlay_fixture.py").as_posix())
    build.editor("overlay-cook", "-run=cook", "-targetplatform=Windows", "-unversioned",
                 "-map=/Engine/Maps/Entry", "-CookDir="+str(project/"Content/LocalChecks"),
                 "-SkipZenStore", "-OutputDir="+str(project/"Saved/Cooked/[Platform]"))
    assets = list((ue.COOK / descriptor.stem / "Content/LocalChecks").glob("WBP_ArenaFixture.*"))
    assert assets
    folder = ue.WORK / "runtime"
    _, paths = ue.build_container(folder, assets, "pakchunk3744-Windows_22_P")
    key, = paths
    rows = panel_exports((folder/"readback/chunks"/key).read_bytes())
    result = {name: body.hex() for name, body in rows.items()
              if name.startswith("Fixture") and not name.endswith("Spacer")}
    print(result, flush=True)
    normal = rows["FixtureNormal"]
    variable = rows["FixtureVariable"]
    assert normal[:2].hex() == "0005" and variable[:4].hex() == "00040903"
    for label, visibility in (("FixtureCollapsed", 1), ("FixtureHidden", 2), ("FixtureHitTest", 3)):
        assert rows[label][:4].hex() == "00041103" and rows[label][-5] == visibility
    assert rows["FixtureBoth"][:6].hex() == "000409020703" and rows["FixtureBoth"][-6:-4] == b"\x01\x01"
    (HERE / "checked-overlays.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    # Retain the most recent commandlet logs locally, outside the launch package.
    with tempfile.TemporaryDirectory(dir=ROOT/"research", prefix="umg-") as temp:
        try:
            check(Path(temp))
        finally:
            for log in (Path(temp)/"Saved/Package3744").glob("*.log"):
                shutil.copyfile(log, HERE / log.name)
