"""Ten personal stash tabs in the isolated 3745 build. Pure bytes in, bytes out."""
from hashlib import sha256
from struct import pack, unpack_from


# The constructor, amount lookup, availability lookup, name switch, tab refresh,
# purchase action, registered inventory IDs and five localized label pairs.
_SOURCE = {
    0x1213B90: (142, 'e45399529f95efee2bd043a255a6cb405c56c6571a47629a0dc13a1bb07b3669'),
    0x67286E0: (720, '639a638d1de9b3f3dd6f390b73fcd492e4b2cba0e7210e68171bc8f4f05bf65b'),
    0x6721D60: (212, '4b2352d0a1a84e7c174b97de3f3ed89f8435c97eb6349d9bfdbe7d7eb46a1ba8'),
    0x6723750: (276, '25cdbae415215bd61f0dbc5aff796eddcd562df686677b15b0e0956f69d5fdb8'),
    0x671FC40: (801, '8928e6ae4b83b5ba72509df59d13063766ad7fe58243567cf4350297ac7be445'),
    0x6AFCD80: (190, 'dfe6a5875da17c5c918922d153802b2b9e39d193b4d3e5e25e545499beed53f0'),
    0x6B14CC0: (416, '05efabc0b78bf5eb33a83da3f8ad180c3163278b2e30481867f5ea7942eac6a3'),
    0xC0D5C60: (624, '9296bfc80fd9bebf3a684c9ae274fee4ef3d8ff7847edaf3a3fc61dfaadaed7b'),
    0xC186AB8: (720, 'a21dbad6f0a107e85b1c48706e00a3ca6be9c0af9de788e3828e2055b26e8b46'),
    0x6727F02: (163, 'd77a294864c2aa6bd3c61b3c4def2f47d51f1021529f866d00108f79f07a2365'),
    0x6728B32: (169, '0d1dbfc1d000a3c8aeb4a83da84a0e41f1b6e56465de00ac5acbc10564e233dd'),
    0x6728C7C: (160, '3c0ce6165aa33fdef5c767574049248a21025573b3a6f8b5b4f59fc24e376d96'),
    0x671ECE0: (789, '04fc4f6b6a79c20a2d80ee32a70415b3cb250a5cbbd876561fd98edca45c786f'),
}
PAGES = bytes(range(5, 14))
PAGE_TABLE = 0x6721DB0
STASH_TYPES = bytes([4]) + PAGES + bytes([200,201,202,203,204,220,221,222,223,224,20,21,30])
TYPE_TABLE = 0x671FCD0
EXTRA_LABELS = 0x6723778
LABEL_STRIDE = 12
BASE_KEY = 'Id_Constant_Stash_Price_1'
FIRST_COST = 5000
MAX_TIER = 4


def _sections(image):
    pe = unpack_from('<I', image, 60)[0]
    table = pe + 24 + unpack_from('<H', image, pe + 20)[0]
    return {image[a:a+8].rstrip(b'\0') for a in
            (table + 40*i for i in range(unpack_from('<H', image, pe + 6)[0]))}


def integrate(image: bytes):
    """Called only on the local courier build, before the final client digest."""
    from pe import offset
    if not {b'.dnin', b'.dnic', b'.dnim', b'.fixdn'} <= _sections(image):
        raise ValueError('Stash UI requires the offline project output')

    def read(rva, size):
        at = offset(image, rva, size)
        return image[at:at+size]

    for rva, (size, expected) in _SOURCE.items():
        if sha256(read(rva, size)).hexdigest() != expected:
            raise ValueError(f'Unrecognized inventory implementation at {rva:#x}')
    key = (BASE_KEY + '\0').encode('utf-16le')
    if read(0xC1876B0, len(key)) != key:
        raise ValueError('Stash price key changed')

    result = bytearray(image)
    receipt = dict(initial=4, purchased=list(PAGES), priceKey=BASE_KEY,
                   priceDivisor=2, priceCap=FIRST_COST*MAX_TIER,
                   prices=[FIRST_COST*min(i-4, MAX_TIER) for i in PAGES],
                   labels=[f'仓库 {i}' for i in range(7, 11)], changes=[])
    raw = bytes.fromhex

    def put(name, start, end, value):
        if len(value) > end-start or not any(lo <= start < end <= lo+n
                                             for lo, (n, _) in _SOURCE.items()):
            raise ValueError(f'Invalid stash range for {name}')
        value = value.ljust(end-start, b'\x90')
        at = offset(image, start, len(value))
        if result[at:at+len(value)] != read(start, len(value)):
            raise ValueError(f'Overlapping stash changes at {start:#x}')
        result[at:at+len(value)] = value
        receipt['changes'].append(dict(name=name, rva=start, size=len(value),
                                       sha256=sha256(value).hexdigest()))

    def relative(prefix, instruction, target):
        op = raw(prefix)
        return op + pack('<i', target - instruction - len(op) - 4)

    # Native TArray allocation, memcpy and destruction are unchanged. The
    # stack local now holds a pointer to the nine bytes instead of five inline.
    init = raw('bb09000000')
    init += relative('488d05', 0x1213BA5+len(init), PAGE_TABLE)
    init += raw('4889442440')
    init += relative('488d05', 0x1213BA5+len(init), 0xE449F44)
    init += raw('4889442430')
    put('page-count-and-source', 0x1213BA5, 0x1213BC3, init)
    put('page-array-copy-source', 0x1213BF2, 0x1213BF7, raw('488b542440'))

    # The sort button's visibility and click checks use the same predicate.
    # Point its personal-page scan at the extended purchase-order array.
    # Leave the standalone list and all other inventory groups unchanged.
    put('sort-personal-pages', 0x6728746, 0x6728754,
        relative('488b05', 0x6728746, 0xE449F38) +
        relative('48630d', 0x672874D, 0xE449F40))

    # Both native queries keep the first price asset and their original
    # missing-asset paths. Unsigned (id - 5) <= 8 excludes every other group.
    # Available: sub edx,5 / cmp edx,8 / jbe firstKey / original null pair.
    availability = raw('83ea05 83fa08 763f 48895da0 48895da8 eb53')
    labels = b''.join((label + '\0').encode('utf-16le').ljust(LABEL_STRIDE, b'\0')
                      for label in receipt['labels'])
    put('availability-and-extra-labels', 0x6723765, 0x67237AC,
        availability.ljust(EXTRA_LABELS-0x6723765, b'\x90') + labels)

    # Price: retain the multiplier in the second argument's unused home slot.
    # The original native reader supplies 10000. Scale its result before the
    # existing currency builder, confirmation dialog and 521 request.
    # After the ID check r8d is 1..9, so clamping its low byte is sufficient.
    # Only the multiplier is capped. The original purchase ID is unchanged.
    tier = raw('4183e805 4183f808 7714 41ffc0')
    tier += raw('4183f8') + bytes([MAX_TIER]) + raw('7603 41b0') + bytes([MAX_TIER])
    tier += raw('4489442448 eb31')
    put('price-id-and-tier', 0x6721D73, 0x6721D91, tier)
    scale = raw('d1e8 0faf442448 448bc0 eb5b')
    put('price-scale-and-purchase-order', 0x6721D9D, 0x6721DC1,
        scale.ljust(PAGE_TABLE-0x6721D9D, b'\x90') + PAGES)
    put('apply-tier-after-native-read', 0x6721E01, 0x6721E04, raw('eb9a'))

    # Keep DL available to distinguish purchased tabs. The other jump table
    # targets and the localized FText construction at 0x671FE0F stay intact.
    put('preserve-tab-id', 0x671FC6B, 0x671FC77, raw('8b848128fe7106 4803c1 ffe0'))
    put('personal-label-cases', 0x671FE85, 0x671FE8E, bytes([1])*len(PAGES))
    start = 0x671FC8A
    body = raw('0fb6c2 3c09 7700 83e805 69c090000000')
    body += relative('4c8d0d', start+len(body), 0xC186AB8)
    body += relative('4c8d05', start+len(body), 0xC186AF0)
    body += raw('4c03c8 4c03c0')
    body += relative('e9', start+len(body), 0x671FE0F)
    body = body[:6] + bytes([len(body)-7]) + body[7:]
    # There are no localization keys for tabs 7..10. Use their distinct
    # Chinese display strings as both key and source in the existing namespace.
    body += raw('83e80a 6bc00c')
    body += relative('4c8d0d', start+len(body), EXTRA_LABELS)
    body += raw('4c03c8 4d8bc1')
    body += relative('e9', start+len(body), 0x671FE0F)
    put('personal-tab-names', start, TYPE_TABLE, body)

    # The loadout queries 0x64BAFB0 -> 0x6728A80 before building any tabs.
    # Inventory object, ID and item checks share one lazily created TArray
    # (0xE446800). Any of the three initializers can run first. Preserve all
    # 19 original entries, adding four personal IDs before the reward groups.
    # Store the list immediately after the unconditional jump to FText.
    put('stash-type-list', TYPE_TABLE, 0x671FCE9, STASH_TYPES)
    receipt['stashTypes'] = list(STASH_TYPES)
    # Item inventory allocation at 0x66D5400 queries the native size selector.
    # Reuse the original personal storage branch (case 1, width 12, height 20).
    put('extra-tab-grid', 0x671EF1C, 0x671EF20, bytes([1])*4)
    for kind, count, begin, end, source in [
        ('item', 0x6727F15, 0x6727F3C, 0x6727F5D, 0x6727F77),
        ('inventory', 0x6728B41, 0x6728B74, 0x6728B9A, 0x6728BAC),
        ('id', 0x6728C8E, 0x6728CB5, 0x6728CDB, 0x6728CED),
    ]:
        # The first four-byte write becomes dead. Reuse the local buffer
        # to save the list pointer across the native TArray allocation.
        save, load = ('488945d0','488b55d0') if kind == 'item' else ('4889442440','488b542440')
        put(kind+'-stash-count', count, count+4, pack('<I', len(STASH_TYPES)))
        put(kind+'-stash-list', begin, end,
            raw('8bca') + relative('488d05', begin+2, TYPE_TABLE) + raw(save))
        put(kind+'-stash-copy-source', source, source+len(raw(load)), raw(load))
    return bytes(result), receipt
