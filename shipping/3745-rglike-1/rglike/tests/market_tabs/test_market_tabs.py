"""Exercise the production manager graphs with a memory-only booth and fake UMG."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests/director'), str(ROOT / 'shop')]
from graph_runtime import GraphRuntime, Graph, Node, as_bool
import market
import market_send
import sale

ACK = 'DNDRglBoothAck3745_match'
ITEM = 'Id_Item_CrusaderHelm_1001'
SMALL = 'Id_Item_Ale_1001'
UID = [str(18446744073709551500 + i) for i in range(61)]
ORIGIN = [f'v2_WB_BagItem_C_{i}' for i in range(len(UID))]


def deal(i):
    return f'deal|{UID[i]}|{ITEM}|1|23|374500004'


class MarketGraph(Graph):
    def add_set_member_variable_node(self, name, owner):
        return Node('write', {'field': name})

    def add_macro_node(self, path):
        assert path.endswith(':ForEachLoopWithBreak')
        return Node('basket_loop')


class BreakLoop(Exception):
    pass


class Runtime(GraphRuntime):
    def __init__(self):
        super().__init__(None)
        self.env.update(g=None, rgl_market_class=self.env['rgl_view_class'],
                        manager_class='manager', _RGL_SHELF_TRADE_ROOT='/Game/Test/')
        self.load(ROOT / 'ue_gear/members.py')
        gear = (ROOT / 'ue_gear/graphs.py').read_text(encoding='utf8')
        exec(gear.split('# Build the record')[0], self.env)
        self.level, self.page, self.panel, self.tree = object(), object(), object(), object()
        npc = object()
        state = dict(RglBoothSerial3745=12, RglBoothReceipt3745=None, RglPhase3745=10,
                     RglStage3745=3, RglShopPageStage3745=3, RglNonce3745='n',
                     RglSmuggler3745=npc, RglShopPageMerchant3745=npc,
                     RglShopPageWidget3745=self.page, RglShopPagePanel3745=self.panel,
                     RoundPawn3744=self.player, RglShopPagePawn3745=self.player,
                     RoundController3744=self.controller, RglShopPageController3745=self.controller,
                     RglSmugglerOwner3745=self.controller, EndingRound3744=False,
                     RglActive3745=True, PlanReady=True, RglOnHold3745=True,
                     RglBoothBound3745=True, RglShopBound3745=True, RglSmugglerReady3745=True,
                     RglHoldFloor3745=object(), RglSmugglerSpawner3745=object(), RglShopLoadedOffers3745=[])
        self.set('RglGearStage3745', 3)
        self.set('RglGearNonce3745', 'n')
        for (live, saved), value in zip(self.env['rgl_gear_identity'], ('match', '42', 'digest')):
            state[live] = value
            self.set(saved, value)
        for key, value in state.items():
            self.declare(None, key, {bool:'bool', int:'int', str:'string', list:'array'}.get(type(value), 'object'))
            self.set(key, value)
        modules = (market, market_send, sale)
        for module in modules:
            exec(module.declare_source(), self.env)
        for module in modules:
            exec(module.graph_source(), self.env)
            assert self.env['g'] is None
        self.attached = False
        self.rendered = True
        self.commands = []
        self.bag = set(UID)
        self.items = dict.fromkeys(UID, ITEM)
        self.gold = 0
        self.qty, self.price = 1, 23
        self.failure = {}
        self.io_error = None
        self.mutate = None
        self.after_save = self.receive
        self.run('RglSyncMarket3745')

    def add_graph(self, bp, name):
        super().add_graph(bp, name)
        self.graphs[name] = MarketGraph()
        return True

    def after(self, source, target, entry='execute'):
        if entry == 'Exec':
            assert target.name == 'basket_loop'
        return super().after(source, target)

    def wire(self, node, name, data):
        if name == 'Break':
            self.after(data, Node('break'))
        else:
            super().wire(node, name, data)

    def operation(self, node, frame):
        name = node.name
        if name == self.io_error:
            if name == 'SetObjectPropertyByName':
                assert node.inputs['PropertyName'] == 'RglBoothReceipt3745'
                return {}
            return dict(ReturnValue=None if name == 'LoadGameFromSlot' else False)
        if name == 'break':
            raise BreakLoop
        if name == 'basket_loop':
            try:
                for index, row in enumerate(self.read(node.inputs['Array'], frame)):
                    self.walk(node, 'LoopBody', {**frame, node: {'Array Element': row, 'Array Index': index}})
            except BreakLoop:
                pass
            self.walk(node, 'Completed', frame)
            return {}
        if name == 'write':
            field = node.inputs['field']
            assert self.read(node.inputs['self'], frame) is self.view
            value = self.read(node.inputs.get(field), frame)
            if field == 'RglMarketAction':
                value = int(value)
            elif field == 'RglMarketSelling':
                value = as_bool(value)
            elif field == 'RglMarketOrigin':
                value = value or ''
            setattr(self.view, field, value)
            return {}
        if name == 'FindTextInLocalizationTable':
            if self.read(node.inputs['Key'], frame) == 'Text_DesignData_Item_Item_Ale_1001':
                return dict(ReturnValue=True, OutText='麦酒')
            assert self.read(node.inputs['Key'], frame) == 'Text_DesingData_Item_Item_CrusaderHelm_1001'
            return dict(ReturnValue=True, OutText='十字军头盔')
        if name == 'BreakVector2D':
            return dict(zip('XY', self.read(node.inputs['InVec'], frame)))
        if name == 'LocalToViewport':
            point = self.read(node.inputs['LocalCoordinate'], frame)
            return dict(ViewportPosition=(0, 0) if point == '(X=0,Y=0)' else point)
        if name in ('GetCachedGeometry', 'GetLocalSize', 'IsRendered', 'IsInViewport',
                    'GetOwningPlayer', 'GetParent'):
            return dict(ReturnValue={'GetCachedGeometry': self.panel, 'GetLocalSize': (850, 500),
                                     'IsRendered': self.rendered, 'IsInViewport': self.attached,
                                     'GetOwningPlayer': self.controller, 'GetParent': self.tree}[name])
        if name in ('AddToViewport', 'RemoveFromParent'):
            self.attached = name == 'AddToViewport'
        if name == 'SetVisibility':
            self.visibility = self.read(node.inputs['InVisibility'], frame)
        return super().operation(node, frame)

    def array(self, name, args):
        target = args['TargetArray']
        if name == 'Array_Remove':
            index = int(args['IndexToRemove'])
            assert 0 <= index < len(target)
            target.pop(index)
            return {}
        if name == 'Array_Find':
            item = args['ItemToFind']
            return dict(ReturnValue=target.index(item) if item in target else -1)
        if name == 'Array_Contains':
            return dict(ReturnValue=args['ItemToFind'] in target)
        if name == 'Array_AddUnique':
            if args['NewItem'] not in target:
                target.append(args['NewItem'])
            return {}
        if name == 'Array_Get':
            assert 0 <= int(args['Index']) < len(target)
        return super().array(name, args)

    def return_value(self, name, args):
        if name == 'Divide_IntInt':
            return int(args['A']) // int(args['B'])
        if name == 'Percent_IntInt':
            return int(args['A']) % int(args['B'])
        if name == 'GetOuterObject':
            return {self.panel: self.tree, self.tree: self.page}[args['Object']]
        if name == 'GetLevel':
            return self.level
        if name == 'GetPathName':
            return '/actor'
        if name == 'IsActivated':
            return True
        if name == 'MakeVector2D':
            return args['X'], args['Y']
        if name == 'Contains':
            return args['Substring'] in args['SearchIn']
        if name == 'RightChop':
            return args['SourceString'][int(args['Count']):]
        if name in ('Conv_SoftObjPathToSoftObjRef', 'MakeSoftObjectPath', 'LoadAsset_Blocking', 'Conv_TextToString'):
            return next(iter(args.values()))
        if name == 'Conv_StringToInt':
            return int(args['InString'])
        return super().return_value(name, args)

    def receive(self, slot, rows):
        # Only the remote inventory/receipt are simulated. Never touch disk.
        assert slot == 'DNDRglBoothReq3745_match'
        cmd = rows[6]
        self.commands.append(cmd)
        assert rows == ['DND3745.RglBooth.Request.1', 'match', '42', 'digest', '3', 'n',
                        cmd, '/actor', str(12 + len(self.commands))]
        op, arg, *rest = cmd.split('|')
        if op == 'pick':
            uid = UID[ORIGIN.index(arg)]
            reply = f'item|{uid}|{self.items[uid]}' if uid in self.bag else 'missing'
        elif op == 'quote':
            assert rest == [self.items[arg]]
            reply = f'quote|{self.qty}|{self.price}|374500004' if arg in self.bag else 'missing'
        else:
            assert cmd == f'deal|{arg}|{self.items[arg]}|{self.qty}|{self.price}|374500004'
            reply = self.failure.get(arg, 'sold' if arg in self.bag else 'missing')
            if reply == 'sold':
                self.bag.remove(arg)
                self.gold += self.price
        ack = ['DND3745.RglBooth.Receipt.1', *rows[1:], reply]
        self.slots[ACK] = self.mutate(ack) if self.mutate else ack
        if self.slots[ACK] is None:
            del self.slots[ACK]

    def act(self, action, origin='', cell=-1):
        self.view.RglMarketDropCell = cell
        self.view.RglMarketAction = action
        self.view.RglMarketOrigin = origin
        self.view.RglMarketDrag = object() if action == 3 else None
        self.run('RglSyncMarket3745')
        assert self.view.RglMarketAction == self.state['RglMarketAction3745'] == 0
        assert not self.view.RglMarketOrigin and self.view.RglMarketDrag is None
        assert self.state['RglBoothReceipt3745'] is None
        return self.view.RglMarketHint


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.t = Runtime()
        self.assertFalse(self.t.view.RglMarketSelling)
        self.t.act(2)
        self.assertTrue(self.t.view.RglMarketSelling)

    def basket(self, *indices):
        t = self.t
        self.assertEqual(t.state['RglSaleUids3745'], [UID[i] for i in indices])
        self.assertEqual(t.state['RglSaleDeals3745'], [deal(i) for i in indices])
        self.assertEqual(t.state['RglSalePrices3745'], [23] * len(indices))
        lines = ['23 金币    十字军头盔 ×1'] * len(indices)
        self.assertEqual(t.view.RglMarketTotal, f'{23 * len(indices)} 金币')
        self.assertEqual(len(t.view.RglMarketTiles), len(lines))
        occupied = set()
        for tile, expected in zip(t.view.RglMarketTiles, lines):
            cell, w, h, rarity, icon, qty, line = tile.split('|')
            x, y = int(cell) % 10, int(cell) // 10
            self.assertTrue(icon.startswith('/Game/'))
            self.assertEqual((qty, line), ('1', expected))
            self.assertTrue(0 <= y < y + int(h) <= 6 and x < x + int(w) <= 10)
            for dx in range(int(w)):
                for dy in range(int(h)):
                    self.assertNotIn((x+dx, y+dy), occupied)
                    occupied.add((x+dx, y+dy))

    def test_same_item_large_ids(self):
        t = self.t
        self.assertIn('背包', t.act(3))
        self.assertFalse(t.commands)
        t.act(3, ORIGIN[0])
        self.assertIn('已在', t.act(3, ORIGIN[0]))
        for origin in ORIGIN[1:8]:
            t.act(3, origin)
        t.act(3, ORIGIN[8])
        self.basket(*range(9))
        t.act(19)
        self.basket(*range(8))
        t.act(12)
        self.basket(0, 2, 3, 4, 5, 6, 7)
        t.act(3, ORIGIN[1])
        self.assertFalse(any(cmd.startswith('deal|') for cmd in t.commands))
        self.assertIn('已售 8 组，获得 184 金币', t.act(4))
        self.assertEqual(t.commands[-8:], [deal(i) for i in [0, 2, 3, 4, 5, 6, 7, 1]])
        self.assertEqual(t.bag, set(UID[8:]))
        self.assertEqual(t.gold, 184)
        self.basket()

    def test_grid_placement_wrap_and_reuse(self):
        t = self.t
        t.act(3, ORIGIN[0], 12)
        t.act(3, ORIGIN[1], 12)
        t.act(3, ORIGIN[2], 59)
        self.basket(0, 1, 2)
        first, second, third = t.view.RglMarketTiles
        self.assertTrue(first.startswith('12|'))
        self.assertTrue(third.startswith('0|'))
        t.act(11)
        self.basket(1, 2)
        self.assertEqual(t.view.RglMarketTiles, [second, third])
        t.act(3, ORIGIN[0], 12)
        self.assertEqual(t.view.RglMarketTiles, [second, third, first])

    def test_grid_full_and_clear(self):
        t = self.t
        t.act(3, ORIGIN[0])
        _, w, h, *_ = t.view.RglMarketTiles[0].split('|')
        capacity = (10 // int(w)) * (6 // int(h))
        for i in range(1, capacity):
            t.act(3, ORIGIN[i])
        self.basket(*range(capacity))
        self.assertIn('空间', t.act(3, ORIGIN[capacity]))
        self.basket(*range(capacity))
        t.act(5)
        self.basket()
        self.assertFalse(any(cmd.startswith('deal|') for cmd in t.commands))

    def test_quote_overflow_and_pick_errors(self):
        t = self.t
        t.act(3, ORIGIN[0])
        t.mutate = lambda ack: ack[:-1] + ['quote|1|2147483647|4'] if ack[6].startswith('quote|') else ack
        self.assertIn('上限', t.act(3, ORIGIN[1]))
        for error in ('player', 'bag', 'name', 'map', 'bits', 'row', 'duplicate', 'miss'):
            t.mutate = lambda ack: ack[:-1] + ['pick-' + error]
            self.assertNotIn('未确认', t.act(3, ORIGIN[1]))
        self.basket(0)
        self.assertFalse(any(cmd.startswith('deal|') for cmd in t.commands))

    def test_unmapped_item_never_enters_deal(self):
        t = self.t
        t.items[UID[0]] = 'Id_Item_Unmapped_1001'
        self.assertIn('尺寸', t.act(3, ORIGIN[0]))
        self.no_retry()

    def test_mixed_shapes_and_last_cell(self):
        t = self.t
        t.items = dict.fromkeys(UID, SMALL)
        t.items[UID[0]] = ITEM
        t.act(3, ORIGIN[0], 48)
        t.act(3, ORIGIN[1], 59)
        self.assertTrue(t.view.RglMarketTiles[0].startswith('48|2|2|'))
        self.assertTrue(t.view.RglMarketTiles[1].startswith('0|1|1|'))
        t.act(11)
        for i in range(2, 61):
            t.act(3, ORIGIN[i], i-1)
        self.assertEqual(len(t.view.RglMarketTiles), 60)
        self.assertTrue(t.view.RglMarketTiles[59].startswith('59|1|1|'))
        self.assertIn('空间', t.act(3, ORIGIN[0]))
        t.act(70)
        self.assertEqual(t.view.RglMarketTotal, '1357 金币')
        self.assertIn('已售 59 组，获得 1357 金币', t.act(4))
        self.assertEqual(t.bag, {UID[0], UID[60]})
        self.basket()

    def test_unequipped_then_equipped_again(self):
        t = self.t
        t.bag.remove(UID[0])
        self.assertIn('不在背包', t.act(3, ORIGIN[0]))
        self.basket()
        t.bag.add(UID[0])
        for origin in ORIGIN[:3]:
            t.act(3, origin)
        self.basket(0, 1, 2)
        t.bag.remove(UID[1])
        hint = t.act(4)
        self.assertIn('已售 1 组，获得 23 金币', hint)
        self.assertIn('不在背包', hint)
        self.assertEqual(t.commands[-2:], [deal(0), deal(1)])
        self.assertEqual(t.gold, 23)
        self.assertIn(UID[2], t.bag)
        self.no_retry()

    def no_retry(self):
        t = self.t
        self.basket()
        sent = list(t.commands)
        t.run('RglSyncMarket3745')
        self.assertIn('请先', t.act(4))
        self.assertEqual(t.commands, sent)

    def test_stop_on_error(self):
        t = self.t
        for reason, text in [('space', '空间'), ('changed', '报价'), ('ineligible', '不可出售'),
                             ('unknown', '未确认'), ('', '未确认')]:
            with self.subTest(reason=reason):
                t.failure[UID[0]] = reason
                for origin in ORIGIN[:2]:
                    t.act(3, origin)
                count = len(t.commands)
                hint = t.act(4)
                self.assertIn(text, hint)
                self.assertIn('已售 0 组', hint)
                self.assertEqual(t.commands[count:], [deal(0)])
                self.assertEqual(t.gold, 0)
                self.no_retry()

    def test_lost_receipt_after_commit(self):
        t = self.t
        for origin in ORIGIN[:3]:
            t.act(3, origin)
        t.mutate = lambda ack: None if ack[6] == deal(1) else ack
        hint = t.act(4)
        self.assertIn('已售 1 组，获得 23 金币', hint)
        self.assertIn('未确认', hint)
        self.assertIn('可能部分成交，请核对背包和金币', hint)
        self.assertEqual(t.gold, 46)
        self.assertEqual(t.commands[-2:], [deal(0), deal(1)])
        self.no_retry()

    def test_stack_quote_is_already_total(self):
        t = self.t
        t.qty, t.price = 5, 38
        t.act(3, ORIGIN[0])
        self.assertTrue(t.view.RglMarketTiles[0].endswith('|5|38 金币    十字军头盔 ×5'))
        self.assertEqual(t.view.RglMarketTotal, '38 金币')
        self.assertIn('已售 1 组，获得 38 金币', t.act(4))
        self.assertEqual(t.gold, 38)
        self.basket()

    def test_wrong_command_after_commit(self):
        t = self.t
        for origin in ORIGIN[:2]:
            t.act(3, origin)
        t.mutate = lambda ack: ack[:6] + [deal(1)] + ack[7:]
        self.assertIn('未确认', t.act(4))
        self.assertEqual(t.commands[-1], deal(0))
        self.assertEqual(t.gold, 23)
        self.no_retry()

    def test_io_errors(self):
        for failure in ('SaveGameToSlot', 'LoadGameFromSlot', 'SetObjectPropertyByName'):
            with self.subTest(failure=failure):
                self.t = t = Runtime()
                t.act(2)
                for origin in ORIGIN[:2]:
                    t.act(3, origin)
                t.io_error = failure
                hint = t.act(4)
                self.assertIn('未确认', hint)
                self.assertIn('已售 0 组', hint)
                self.assertEqual(t.gold, 0 if failure == 'SaveGameToSlot' else 23)
                self.assertIn(UID[1], t.bag)
                self.no_retry()

    def test_receipt_identity(self):
        t = self.t
        for i in range(11):
            with self.subTest(field=i):
                def mutate(ack):
                    if i < 9:
                        ack[i] = 'wrong'
                    return ack[:-1] if i == 9 else ack + ['extra'] if i == 10 else ack
                t.mutate = mutate
                self.assertIn('未确认', t.act(3, ORIGIN[0]))
                self.assertEqual(t.state['RglMarketReply3745'], '')
                self.basket()

    def test_tabs_clear_detach_remount(self):
        t = self.t
        t.act(3, ORIGIN[0])
        t.act(5)
        self.basket()
        t.act(3, ORIGIN[1])
        t.act(1)
        self.assertFalse(t.view.RglMarketSelling)
        self.basket()
        sent = list(t.commands)
        t.act(3, ORIGIN[2])
        t.act(4)
        self.assertEqual(t.commands, sent)
        t.act(2)
        t.act(3, ORIGIN[2])
        t.rendered = False
        t.run('RglSyncMarket3745')
        self.assertEqual(t.visibility, 'Collapsed')
        self.basket(2)
        t.rendered = True
        t.run('RglSyncMarket3745')
        self.assertEqual(t.visibility, 'SelfHitTestInvisible')
        self.basket(2)
        t.view.RglMarketAction = 4
        t.run('RglDetachMarket3745')
        self.assertFalse(t.attached)
        self.assertIsNone(t.state['RglMarketWidget3745'])
        self.basket()
        t.run('RglSyncMarket3745')
        self.assertTrue(t.attached)
        self.assertFalse(t.view.RglMarketSelling)
        self.basket()
        self.assertFalse(any(cmd.startswith('deal|') for cmd in t.commands))

    def test_send_guards(self):
        t = self.t
        def rejected(cmd):
            serial = t.state['RglBoothSerial3745']
            t.state.update(RglMarketCommand3745=cmd, RglMarketReply3745='sold')
            t.run('RglMarketSend3745')
            self.assertFalse(t.commands)
            self.assertEqual(t.state['RglBoothSerial3745'], serial)
            self.assertEqual(t.state['RglMarketReply3745'], '')
        for cmd in ('open', 'close', 'pick|', 'quote|', 'deal|', 'dEal|x', ''):
            rejected(cmd)
        for key, bad in dict(RglBoothBound3745=False, RglShopBound3745=False, RglOnHold3745=False,
                             RglSmugglerReady3745=False, RglPhase3745=0, RglGearNonce3745='stale',
                             RglGearStage3745=6, RglShopPageStage3745=6, PlanMatch='old',
                             PlanGeneration='41', PlanDigest='stale', EndingRound3744=True,
                             RoundPawn3744=object(), RglShopPageMerchant3745=object(),
                             RglShopPagePawn3745=object(), RglShopPagePanel3745=None,
                             RglSmugglerOwner3745=object(), RglBoothSerial3745=2147483647).items():
            with self.subTest(field=key):
                original = t.state[key]
                t.state[key] = bad
                rejected(deal(0))
                t.state[key] = original


if __name__ == '__main__':
    unittest.main(verbosity=2)

