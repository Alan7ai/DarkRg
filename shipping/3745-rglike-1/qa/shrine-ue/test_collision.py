"""Standalone tests for the staged single-mesh replacement. No UE process."""
from pathlib import Path
import struct
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework/ue"))
import shrine_collision as sc


class CollisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = sc.original()

    def test_unchanged_donor(self):
        self.assertEqual(sc.transplant(self.stock.data).data, self.stock.data)

    def test_foreign_names_and_different_render(self):
        # The editor lacks the game's response channel names. Make all of
        # those entries unavailable and perturb both donor physics payloads.
        data = bytearray(self.stock.data)
        for i in (0, 2, 3, 4, 5, 6, 7):
            name = self.stock.names[i][0].encode()
            at = data.index(name)
            data[at] = ord("Z")
        for row in self.stock.rows:
            data[self.stock.h[1] + struct.unpack_from("<Q", row)[0] + 124] ^= 1
        updated = sc.transplant(bytes(data))
        self.assertEqual(len(updated.names), len(self.stock.names) + 7)
        self.assertEqual(updated.payload(2), sc.host.Package(bytes(data)).payload(2))
        self.assertNotEqual(updated.payload(2), self.stock.payload(2))
        sc.verify_stock(updated, self.stock)

    def test_corrupt_physics_or_nav(self):
        for row in self.stock.rows[:2]:
            data = bytearray(self.stock.data)
            data[self.stock.h[1] + struct.unpack_from("<Q", row)[0] + 124] ^= 1
            with self.assertRaises(AssertionError):
                sc.verify_stock(sc.host.Package(bytes(data)), self.stock)

    def test_reject_unrelated_mesh(self):
        with self.assertRaises(AssertionError):
            sc.transplant(self.stock.data.replace(sc.MESH.encode(), b"X" * len(sc.MESH)))

    def test_reject_missing_bulk(self):
        data = bytearray(self.stock.data)
        data[self.stock.h[6] - len(sc.bulk_map(self.stock)) + 16] ^= 1
        with self.assertRaises(AssertionError):
            sc.transplant(bytes(data))


if __name__ == "__main__":
    unittest.main()
