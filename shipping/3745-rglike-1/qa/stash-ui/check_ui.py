"""Static regression of the isolated client build. No game process or database."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack
import sys


HERE = Path(__file__).resolve().parent
CANDIDATE = HERE.parents[1]
PROJECT = CANDIDATE.parents[1]
sys.path[:0] = [str(PROJECT/'collaboration/dnd-local/native'), str(CANDIDATE/'framework/native')]
from pe import offset
import stash_ui


def check():
    if not __debug__:
        raise ValueError('Assertions required')
    builds = CANDIDATE/'runtime/lower-floor-3744/native'
    image = (builds/'DungeonCrawler.exe').read_bytes()
    receipt = json.loads((builds/'native-build.json').read_bytes())
    assert sha256(image).hexdigest() == receipt['client']['sha256']
    preview = '--preview' in sys.argv
    if preview:
        image = (PROJECT/'runtime/lower-floor-3724/npc/DungeonCrawler.exe').read_bytes()
        image, ui = stash_ui.integrate(image)
    else:
        ui = receipt['stashUI']
        assert receipt['buildSources']['stash_ui.py'] == sha256(Path(stash_ui.__file__).read_bytes()).hexdigest()
    try:
        stash_ui.integrate(image)
    except ValueError as error:
        assert 'Unrecognized inventory implementation' in str(error)
    else:
        raise AssertionError('Double application allowed')

    def read(rva, size):
        pos = offset(image, rva, size)
        return image[pos:pos+size]

    def op(rva, text):
        expected = bytes.fromhex(text)
        assert read(rva, len(expected)) == expected, hex(rva)

    def to(rva, prefix, width=4):
        op(rva, prefix)
        pos = rva + len(bytes.fromhex(prefix))
        return pos + width + int.from_bytes(read(pos, width), 'little', signed=True)

    def wide(rva):
        return read(rva, 96).decode('utf-16le', errors='replace').split('\0')[0]

    assert len(ui['changes']) == 21
    for row in ui['changes']:
        assert sha256(read(row['rva'], row['size'])).hexdigest() == row['sha256']
    asset = json.loads((HERE.parent/'stash-price/original.json').read_bytes())
    native = asset['nativePrice']
    assert native['value'] == 10000 and native['package'].endswith('/'+ui['priceKey'])
    assert [r['inventoryId'] for r in asset['pages']] == list(range(4,14))
    assert [r['serverPrice'] for r in asset['pages']] == [0] + ui['prices']
    op(0x1213BA5, 'bb09000000')
    ids = read(to(0x1213BAA, '488d05'), 9)
    assert list(ids) == list(range(5,14)) == ui['purchased']
    op(0x1213BB1, '4889442440')
    assert to(0x1213BB6, '488d05') == 0xE449F44
    op(0x1213BBD, '4889442430')
    op(0x1213BF2, '488b5424404c63c3')
    assert to(0x1213BFA, 'e8') == 0xA7DC565
    # Sort visibility and click must use the active tab and the same predicate.
    assert to(0x6B115E3,'488d05') == 0x6B1A7B0
    assert to(0x6B1A7D2,'e8') == to(0x6B272A8,'e8') == 0x6B05A00
    assert to(0x6B1A7F8,'e8') == to(0x6B272B0,'e8') == 0x67286E0
    op(0x672873D,'80fb04')
    assert to(0x6728740,'0f84') == to(0x6728762,'0f84') == 0x67287F2
    assert to(0x6728746,'488b05') == 0xE449F38
    assert to(0x672874D,'48630d') == 0xE449F40
    # Undo just the two operands in memory. All other checks, including
    # shared/reward groups, must still match the stock predicate byte for byte.
    entry = 0x67286E0
    size, expected = stash_ui._SOURCE[entry]
    predicate = bytearray(read(entry,size))
    predicate[0x6728746-entry:0x6728754-entry] = bytes.fromhex('488b0543ded10748630d44ded107')
    assert sha256(predicate).hexdigest() == expected
    assert to(0x6B1AB89,'e8') == 0x6DA66D0
    op(0x6DA66E6,'c740e00d020000')
    assert to(0x6B1AAD6,'488d05') == 0x6B1ADC0
    # The two storage arrays stay separate during 44 decode, move, copy and load.
    for primary, purchased, prefix in [(0x6948308,0x694863F,'4d8db424'),
                                       (0x6DFEBEE,0x6DFEC34,'4c8db7'),
                                       (0x69342AA,0x6934302,'488db7')]:
        op(primary,prefix+'00010000')
        op(purchased,prefix+'10010000')
    op(0x694A8E4,'4d8bbd00010000')
    op(0x694ABF4,'4d8bad10010000')
    # Reply 526 replaces one entry in CharacterStorageInfos (field 11).
    # No match skips the broadcast, but still returns the button result.
    assert to(0x6E53492,'e8') == 0x6E126F0
    assert to(0x6D83AA8,'e8') == to(0x6D848AD,'e8') == 0x6D7DAF0
    op(0x6D7DB48,'837a1801')
    assert to(0x6D7DB69,'e8') == 0x69555A0
    assert to(0x6D7DB70,'0f84') == 0x6D7DC92
    op(0x69555A6,'488b9910010000 48638118010000')
    assert to(0x69555BF,'74',1) == 0x69555CE
    op(0x69555CE,'32c04883c4205bc3')
    assert to(0x69555DD,'e8') == 0x60470B0
    op(0x6B1AE55,'83fe06')
    op(0x6B1AFA7,'83fe01')
    op(0x6B1AFB7,'83fe04')
    assert unpack('<f',read(to(0x6B1AABE,'f30f1005'),4))[0] == 3.0
    assert unpack('<f',read(to(0x6B1AEB5,'f30f1005'),4))[0] == 0.5
    # Refresh and OnBuyClicked must scan the same purchase order.
    for refresh, buy, destination in [(0x6AFCD80, 0x6B14CE0, 0xE449F38),
                                      (0x6AFCD87, 0x6B14CEA, 0xE449F40)]:
        for site in [refresh, buy]:
            assert site+7+unpack('<i',read(site+3,4))[0] == destination
    for site in (0x6AFCE1B, 0x6B14D65):
        assert to(site, 'e8') == 0x6723750
    assert to(0x6B14DE6, 'e8') == 0x6721D60
    assert to(0x6B14DF5, 'e8') == to(0x6AFC95B, 'e8') == 0x671FC40
    op(0x6723765, '83ea05 83fa08')
    assert to(0x672376B, '76', 1) == 0x67237AC
    assert to(0x6723775, 'eb', 1) == 0x67237CA
    op(0x6721D73, '4183e805 4183f808')
    assert to(0x6721D7B, '77', 1) == 0x6721D91
    op(0x6721D7D, '41ffc0 4183f804')
    assert to(0x6721D84, '76', 1) == 0x6721D89
    op(0x6721D86, '41b004 4489442448')
    assert to(0x6721D8E, 'eb', 1) == 0x6721DC1
    threshold = read(0x6721D83, 1)[0]
    capped_tier = read(0x6721D88, 1)[0]
    assert (native['value'] >> 1) * capped_tier == ui['priceCap'] == 20000
    for site in [0x6721DC1, 0x67237AC]:
        assert wide(to(site, '488d15')) == ui['priceKey']
    assert to(0x6721DFC, 'e8') == 0x696EB60
    op(0x696EBE9, '8b436c')
    assert to(0x6721E01, 'eb', 1) == 0x6721D9D
    op(0x6721D9D, 'd1e8 0faf442448 448bc0')
    assert to(0x6721DA7, 'eb', 1) == 0x6721E04
    assert to(0x6721E09, 'e8') == 0x69621D0
    op(0x69621D0, '8811 488bc1 44894104 c3')
    op(0x671FC6B, '8b848128fe7106 4803c1 ffe0')
    op(0x671FC8A, '0fb6c2 3c09')
    assert to(0x671FC8F, '77', 1) == 0x671FCB3
    op(0x671FC91, '83e805 69c090000000')
    op(0x671FCA8, '4c03c8 4c03c0')
    op(0x671FCB3, '83e80a 6bc00c')
    op(0x671FCC0, '4c03c8 4d8bc1')
    assert to(0x671FCAE, 'e9') == to(0x671FCC6, 'e9') == 0x671FE0F
    assert read(0x671EF16,10) == bytes([1])*10
    assert unpack('<I',read(0x671EEF4,4))[0] == 0x671ED51
    op(0x671ED51, 'c7030c000000 488bc3 c7430414000000')
    assert to(0x6B233FA,'e8') == 0x64BAFB0 and to(0x64BAFF6,'e8') == 0x6728A80
    assert to(0x6B23418,'e8') == 0x6AFCA70 and to(0x6AFCC6E,'e8') == 0x6AFC850
    assert to(0x64BCB8B,'e8') == 0x6728BE0
    for count,source,load in [(0x6727F15,0x6727F3C,0x6727F77),
                              (0x6728B41,0x6728B74,0x6728BAC),
                              (0x6728C8E,0x6728CB5,0x6728CED)]:
        assert unpack('<I',read(count,4))[0] == 23
        op(source,'8bca')
        types = list(read(to(source+2,'488d05'),23))
        assert types == ui['stashTypes'] == [4,*ids,200,201,202,203,204,220,221,222,223,224,20,21,30]
        op(source+9,'488945d0' if load==0x6727F77 else '4889442440')
        op(load,'488b55d0' if load==0x6727F77 else '488b542440')
    original_cases = {4:0, 20:6, 21:7, 30:8, 100:9, 101:10, 102:11,
                      **{i+200:i+12 for i in range(5)}, **{i+220:i+17 for i in range(5)}}
    quotes = []
    for item_id in range(256):
        index = (item_id-5) & 0xFFFFFFFF
        assert (index <= 8) == (item_id in ids)
        if 4 <= item_id <= 224:
            case = read(0x671FE84+item_id-4,1)[0]
            if item_id not in ids:
                assert case == original_cases.get(item_id,22)
                continue
            assert case == 1 and unpack('<I', read(0x671FE28+4*case,4))[0] == 0x671FC8A
            if item_id <= 9:
                assert wide(to(0x671FC9A,'4c8d0d')+index*144) == f'Text_StashPurchased_{index}'
                assert wide(to(0x671FCA1,'4c8d05')+index*144) == f'Text_Code_InventoryType_StashPurchased_{index}'
            else:
                assert wide(to(0x671FCB9,'4c8d0d')+(item_id-10)*12) == f'仓库 {item_id-3}'
            tier = index+1 if index+1 <= threshold else capped_tier
            quote = (native['value'] >> 1) * tier
            assert quote == asset['pages'][index+1]['serverPrice'] == min((index+1)*5000, 20000)
            quotes.append(quote)
    assert quotes == [5000, 10000, 15000] + [20000]*6 and sum(quotes) == 150000
    print(json.dumps(dict(inMemoryPreview=preview, gameStarted=False, idsChecked=256, quotes=quotes,
                          personalSortIds=[4,*ids],
                          sha256=sha256(image).hexdigest())))


if __name__=='__main__':
    check()
