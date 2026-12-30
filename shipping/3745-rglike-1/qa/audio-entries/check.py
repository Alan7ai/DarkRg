"""Read the local build as data. Exercise only the small audio group predicate."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from struct import unpack_from
import sys


ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT.parents[1]
sys.path[:0] = [str(ROOT/'framework/native'), str(PROJECT/'collaboration/dnd-local/native')]
import audio_entries as guard
from pe import offset


def evaluate(code, slots):
    # Bounded instruction-level model of this one leaf. It has no calls, writes,
    # or stack operations. A missing pointer must never reach the field load.
    assert code[:9] == bytes.fromhex('448b8180000000 33d2')
    pc, index, cursor, visits, obj, zero = 9, 0, 0, 0, None, False
    below = False
    for _ in range(32 + 16 * len(slots)):
        def at(h):
            return code.startswith(bytes.fromhex(h), pc)
        if at('4585c0'):
            zero = len(slots) == 0
            pc += 3
        elif at('6690'):
            pc += 2
        elif at('488b01'):
            assert cursor == index < len(slots)
            obj = slots[cursor]
            visits += 1
            pc += 3
        elif at('4885c0'):
            zero = obj is None
            pc += 3
        elif at('80b8200b000000'):
            if obj is None:
                raise ValueError(('null field read', index))
            zero = obj == 0
            pc += 7
        elif at('ffc2'):
            index += 1
            pc += 2
        elif at('4883c108'):
            cursor += 1
            pc += 4
        elif at('413bd0'):
            below = index < len(slots)
            zero = index == len(slots)
            pc += 3
        elif code[pc] in (0x72, 0x74, 0xeb):
            take = {0x72: below, 0x74: zero, 0xeb: True}[code[pc]]
            pc += 2 + (unpack_from('b', code, pc + 1)[0] if take else 0)
        elif at('b001c3') or at('32c0c3'):
            return at('b001c3'), visits
        else:
            raise AssertionError(f'Unhandled instruction at {pc:#x}')
        assert 0 <= pc < 45
    raise AssertionError('Audio group loop did not terminate')


def check():
    assert __debug__
    stage = ROOT/'runtime/lower-floor-3744/native'
    data = (stage/'DungeonCrawler.exe').read_bytes()
    receipt = json.loads((stage/'native-build.json').read_bytes())
    assert sha256(data).hexdigest() == receipt['client']['sha256']
    preview = '--preview' in sys.argv
    if preview:
        data, record = guard.integrate(data)
    else:
        record = receipt['audioEntries']
        assert receipt['buildSources']['audio_entries.py'] == sha256(Path(guard.__file__).read_bytes()).hexdigest()
    pos = offset(data, guard.RVA, 48)
    code = data[pos:pos + 48]
    assert code == guard.guarded() and record['resultSHA256'] == sha256(code).hexdigest()
    assert record['sourceSHA256'] == sha256(guard.ORIGINAL).hexdigest()
    assert code[:9] == guard.ORIGINAL[:9] and code[19:38] == guard.ORIGINAL[19:38]
    assert code[39:] == guard.ORIGINAL[39:]
    for call, skip in ((0xA504F43, 0xA504FFE), (0xA505230, 0xA5052DD), (0xA506346, 0xA5064A0)):
        p = offset(data, call, 13)
        assert data[p] == 0xe8 and call + 5 + unpack_from('<i', data, p+1)[0] == guard.RVA
        assert data[p+5:p+9] == bytes.fromhex('84c00f84')
        assert call + 13 + unpack_from('<i', data, p+9)[0] == skip
        count = bytes.fromhex('418b8688000000' if call == 0xA504F43 else '8b8588000000')
        advance = count + bytes.fromhex('4881c390000000')
        q = offset(data, skip, len(advance))
        assert data[q:q+len(advance)] == advance
    # The two observations occurred at different positions in lists of five.
    for i in (3, 4):
        values = [1] * 5
        values[i] = None
        try:
            evaluate(guard.ORIGINAL, values)
        except ValueError as error:
            assert error.args[0] == ('null field read', i)
        else:
            raise AssertionError('Historical error was not reproduced by the model')
        assert evaluate(code, values) == (False, i+1)
        assert evaluate(code, [1, 255]) == (True, 2)
    # Exhaust all present/absent/disabled lists through length 7 and every
    # position through the full 16-slot group. Keep pre-existing early exits.
    cases = non_null = 0
    for n in range(17):
        groups = product((0, 1, None), repeat=n) if n <= 7 else (
            [255] * i + [marker] + [2] * (n-i-1)
            for marker in (0, 1, None) for i in range(n))
        for values in groups:
            first = next((i for i, x in enumerate(values) if not x), n)
            result = evaluate(code, values)
            assert result == (first == n, min(first+1, n))
            cases += 1
            if None not in values:
                assert result == evaluate(guard.ORIGINAL, values)
                non_null += 1
    try:
        guard.integrate(data)
    except ValueError as error:
        assert 'Unexpected audio' in str(error)
    else:
        raise AssertionError('Duplicate application was accepted')
    print(json.dumps(dict(preview=preview, modeledGroups=cases, comparedNonNull=non_null,
        callers=3, observedNullPositions=[4, 5], groupSize=5, gameLaunched=False,
        sha256=sha256(data).hexdigest())))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    check()
