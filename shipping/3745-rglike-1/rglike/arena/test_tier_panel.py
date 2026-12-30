"""Check authored hit areas without a viewport, player, or local game save."""
from pathlib import Path
from types import SimpleNamespace
import base64
import struct
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arena import tier_widget


def controls():
    u = MagicMock()
    u.Vector2D.side_effect = lambda x=0, y=0: (x, y)
    items = {}

    def tool(method, args):
        if method == "GetWidgets":
            return SimpleNamespace(widgets=[])
        if method == "ToggleWidgetAsVariable":
            return
        assert method == "AddWidget"
        _, kind, name, parent, _ = args
        assert name not in items
        obj = MagicMock()
        item = items[name] = SimpleNamespace(widget=obj, slot=obj.slot, kind=kind, parent=parent)
        return item

    tier_widget.layout(u, SimpleNamespace(call_method=tool), object())
    return u, items


def bounds(item):
    x, y = item.slot.set_position.call_args.args[0]
    width, height = item.slot.set_size.call_args.args[0]
    return x, y, x + width, y + height


class TierPanelTest(unittest.TestCase):
    def test_three_nonoverlapping_row_buttons_cover_checks_and_captions(self):
        u, items = controls()
        end = 0
        self.assertEqual(len([item for item in items.values() if item.kind is u.Button]), 3)
        for i in (1, 2, 3):
            row = items[f"Choose{i}"]
            left, top, right, bottom = bounds(row)
            self.assertGreaterEqual(top, end)
            end = bottom
            self.assertIs(row.kind, u.Button)
            row.widget.set_visibility.assert_called_with(u.SlateVisibility.VISIBLE)
            for name in ("Frame", "Inset", "Name", "Monsters", "Loot", "Selected"):
                field = items[f"{name}{i}"]
                self.assertIs(field.parent, row.parent)
                l, t, r, b = bounds(field)
                self.assertTrue(left <= l < r <= right and top <= t < b <= bottom, name)
            state = u.SlateVisibility.HIT_TEST_INVISIBLE if i == 1 else u.SlateVisibility.COLLAPSED
            items[f"Selected{i}"].widget.set_visibility.assert_called_with(state)
        self.assertGreater(bounds(items["TierFallback"])[1], end)
        self.assertLessEqual(bounds(items["TierBoss"])[3], 540)

    def test_labels_match_server_semantics(self):
        _, items = controls()
        for i, (monster, loot) in enumerate((("普通", "普通"), ("豪客", "豪客"), ("噩梦", "豪客")), 1):
            items[f"Name{i}"].widget.set_text.assert_called_once_with(f"T{i}  {monster}")
            items[f"Monsters{i}"].widget.set_text.assert_called_once_with(monster + "怪物")
            items[f"Loot{i}"].widget.set_text.assert_called_once_with(loot + "掉落")
        self.assertIn("原版最高档", items["TierFallback"].widget.set_text.call_args.args[0])
        self.assertIn("豪客版", items["TierBoss"].widget.set_text.call_args.args[0])

    def test_original_arena_tree_keeps_bound_controls_and_accepts_one_child(self):
        # Exercise the original package layout before an editor cook is available.
        # Reuse its own embedded arrow as a structural fixture. No output is mounted.
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework/ue"))
        from arena import arena_panel as panel, tier_mount as mount
        raw = base64.b64decode(panel.read_ui()[0], validate=True)
        self.assertEqual(panel.ui.sha(raw), panel.SOURCES[panel.DETAIL][1])
        stock, donor, bp = (panel.ui.host.Package(raw) for _ in range(3))
        self.assertEqual(donor.name(243), "WB_SelectedArrow")
        name = struct.unpack_from("<I", donor.rows[243], 16)[0]
        donor.names[name] = "TierInstance", bytes(8)
        donor.packages[3] = mount.PACKAGE, bytes(8)
        for index, offset, prefix in ((0, 32, ""), (1, 48, "Default__")):
            name = struct.unpack_from("<I", bp.rows[index], 16)[0]
            bp.names[name] = prefix + tier_widget.NAME + "_C", bytes(8)
            key = donor.hashes[struct.unpack_from("<I", donor.rows[243], offset)[0]]
            struct.pack_into("<Q", bp.rows[index], 56, key)
        result = mount.mount(panel.collapse_schedule(stock), donor, bp)
        self.assertEqual(result.packages[:-1], stock.packages)
        self.assertEqual(result.packages[-1][0], mount.PACKAGE)
        self.assertEqual(result.name(187), "TierInstance")
        self.assertEqual(result.payload(195), stock.payload(195))
        self.assertEqual(result.payload(244), stock.payload(244))
        self.assertEqual(result.payload(188), stock.payload(188))
        self.assertEqual(result.outer(239), 215)
        self.assertEqual(result.outer(228), 216)
        self.assertEqual(struct.unpack_from("<6I", result.payload(216), 6), (228, 236, 237, 238, 239, 229))


if __name__ == "__main__":
    unittest.main()
