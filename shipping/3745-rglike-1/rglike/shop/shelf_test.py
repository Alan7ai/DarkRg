"""Check the catalogue paths compiled into the rest-stop shelf."""

import ast
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import shelf


def graph_settings(source):
    assignments = {}
    for statement in ast.parse(source).body:
        if isinstance(statement, ast.Assign):
            assignments[statement.targets[0].id] = ast.literal_eval(statement.value)
    return assignments


class ShelfCatalogueTest(unittest.TestCase):
    def test_all_catalogue_supplies_enter_the_shelf_in_order(self):
        catalogue = Path(__file__).with_name('catalog.cjs')
        command = 'console.log(JSON.stringify(require(process.argv[1]).createShopCatalog().buyOffers()))'
        items = json.loads(subprocess.check_output(['node', '-e', command, str(catalogue)], encoding='utf-8'))
        expected = ['DA_RglSupply_' + entry['itemId'].removeprefix('DesignDataItem:Id_Item_') for entry in items]
        self.assertEqual(len(expected), 33)
        self.assertEqual(expected[-5:], ['DA_RglSupply_Affix' + kind + 'Stone'
                                         for kind in ('Divine', 'Chaos', 'Exalt', 'Annul', 'Fracture')])
        settings = graph_settings(shelf.graph_source())
        self.assertEqual(settings['_RGL_SHELF_SUPPLIES'].split('|'), expected)
        self.assertEqual(settings['_RGL_SHELF_SUPPLY_COUNT'], len(expected))
        self.assertEqual(len(settings['_RGL_SHELF_ORIGINAL']), 15)
        self.assertEqual(settings['_RGL_SHELF_PROFILE'].partition('.')[0].rsplit('/', 1)[1],
                         'Id_InGameMerchant_GoblinSmuggler_Crypts_N')

    def test_empty_duplicate_or_foreign_catalogue_entries_fail_at_build_time(self):
        valid = '/Game/DNDLocal/Roguelike/Stock/DA_RglSupply_Test.DA_RglSupply_Test'
        for invalid in ([], [valid, valid], ['/Game/Foreign/DA_RglSupply_Test.DA_RglSupply_Test']):
            with self.subTest(invalid=invalid), patch('shelf.subprocess.check_output', return_value=json.dumps(invalid)):
                with self.assertRaises(ValueError):
                    shelf.graph_source()


if __name__ == '__main__':
    unittest.main()
