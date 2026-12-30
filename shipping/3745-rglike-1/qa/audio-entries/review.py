"""Confirm the two local entry failures against the archived 3745 stack.
Only relative locations and diagnostics are written to the QA report.
"""
import json
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

PROJECT = Path(__file__).resolve().parents[4]
FIRST = PROJECT / 'research/evidence/3745-start-crash-20261219-214119'
SECOND = PROJECT / 'research/evidence/3745-before-classes-dea65f03/session'
STACK = json.loads((FIRST / 'stack-metadata.json').read_bytes())


def review(dump, expected_digest, run):
    data = dump.read_bytes()
    assert data[:4] == b'MDMP' and sha256(data).hexdigest() == expected_digest

    def dword(at):
        return unpack_from('<I', data, at)[0]

    def qword(at):
        return unpack_from('<Q', data, at)[0]

    directory = dword(12)
    streams = {dword(i): dword(i + 8) for i in range(directory, directory + 12 * dword(8), 12)}
    exception, threads, modules = (streams[i] for i in (6, 3, 4))
    context = dword(exception + 164)
    ip, sp = qword(context + 248), qword(context + 152)
    assert ip == qword(exception + 24)
    assert dword(exception + 8) == 0xc0000005 and dword(exception + 32) == 2
    assert (qword(exception + 40), qword(exception + 48)) == (0, 0xb20)
    assert qword(context + 120) == 0
    index, count = dword(context + 136), dword(context + 184)
    containing = [at for at in range(modules + 4, modules + 4 + dword(modules) * 108, 108)
                  if qword(at) <= ip < qword(at) + dword(at + 8)]
    module, = containing
    name = dword(module + 20)
    assert data[name + 4:name + 4 + dword(name)].decode('utf-16le').lower().endswith('dungeoncrawler.exe')
    base = qword(module)
    thread, = [at for at in range(threads + 4, threads + 4 + dword(threads) * 48, 48)
               if dword(at) == dword(exception)]
    stack_start, stack_size, file_offset = qword(thread + 24), dword(thread + 32), dword(thread + 36)
    locations = [ip - base]
    for frame in STACK['frames'][1:]:
        delta = sp - stack_start + int(frame['spDelta'], 16) - 8
        assert 0 <= delta <= stack_size - 8
        locations.append(qword(file_offset + delta) - base)
    assert locations == [int(row['rva'], 16) for row in STACK['frames']]
    return dict(run=run, sha256=expected_digest, faultRva=hex(locations[0]),
                code=hex(dword(exception + 8)), readAddress=hex(qword(exception + 48)),
                matchedStackLocations=len(locations), nullObject=True,
                position=index + 1, groupSize=count)


if __name__ == '__main__':
    assert __debug__
    previous = json.loads((FIRST / 'exception.json').read_bytes())
    rows = [
        review(PROJECT / previous['dump'], STACK['sha256'], '20261219-133933198'),
        review(SECOND / 'a0031c2f-0912-4930-8da2-777444d3151b.dmp',
               '6143d8f909bd429789e4d262678924c37d5e6916efc7d31158c1707538a60b49', '20261226-055200787')
    ]
    assert [(r['position'],r['groupSize']) for r in rows] == [(4,5),(5,5)]
    print(json.dumps({'matched': rows, 'gameLaunched': False}, indent=2))
