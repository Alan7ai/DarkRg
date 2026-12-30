"""Extend the accepted Crypt manager in the 3743 project only."""
from pathlib import Path
import sys
import unreal as u

here = Path(__file__).resolve().parent
accepted = here.with_name("lower-floor-3742")
sys.path[:0] = [str(here), str(accepted)]
from crypt_fixed import patch_crypt_fixed_source
from crypt_portals import patch_crypt_portals_source
from crypt_transit import patch_crypt_transit_source
from crypt_monsters_fix import patch_crypt_monsters_source
from crypt_seam_repair import patch_crypt_seam_source
from ruins_floor_streaming import patch_ruins_floor_streaming_source
from ruins_keep_seams import patch_ruins_keep_seams_source

driver = (accepted / "room_author.py").read_text(encoding="utf-8")
anchor = "source = patch_monster_observation(source)"
assert driver.count(anchor) == 1
driver = driver.replace(anchor, "\n".join((anchor,
    "source = patch_crypt_monsters_source(source)",
    "source = patch_crypt_transit_source(source)",
    "source = patch_crypt_portals_source(source)",
    "source = patch_crypt_fixed_source(source)",
    "source = patch_crypt_seam_source(source)",
    "source = patch_ruins_keep_seams_source(source)",
    "source = patch_ruins_floor_streaming_source(source)",
)))
driver = driver.replace("Saved/Package3742/", "Saved/Package3743/")
anchor = 'map_class = runpy.run_path(str(here / "crypt_map.py"))["build"]()'
assert driver.count(anchor) == 1
driver = driver.replace(anchor, 'map_class = runpy.run_path(str(accepted / "crypt_map.py"))["build"]()')
exec(compile(driver, str(accepted / "room_author.py"), "exec"))
