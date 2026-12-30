"""Native placements for the two Stage 5 passages into the absent vault."""

MODULE_ROOT = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/"
STONE_MESH = ("/Game/DungeonCrawler/Props/Common/Door/DoubleStone/Meshes/"
              "SK_DoubleStone.SK_DoubleStone")

# Room-local centimeters. The exterior spawners sit one tile beyond the seam.
# Reuse their yaw and seat the seals at the nearer frame found in each A layer.
RUINS_GATES = {
    MODULE_ROOT + "Ruins_Barbican_01/Ruins_Barbican_01_D": {
        "marker": (5, 4820, -1600),
        "seal": (-1, 1582, -1600),
        "yaw": 0,
    },
    MODULE_ROOT + "Ruins_GreatHall_01_Destroyed/Ruins_GreatHall_01_Destroyed_D": {
        "marker": (4790, 0, -1596),
        "seal": (1542.805, 0, -1596),
        "yaw": 90,
    },
}

# Match the native door's width and height, with the collision plane seated
# between the two faces of the arch instead of extending down the corridor.
BLOCK_HEIGHT = 180
BLOCK_HALF_EXTENT = (137.5, 25, 179.25)
MATCH_RADIUS = 120
