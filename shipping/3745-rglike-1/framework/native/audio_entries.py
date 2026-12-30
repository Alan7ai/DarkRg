"""Local 3745 build only. A missing audio entry makes its group not ready."""
from hashlib import sha256


# The two entry crashes on 19 and 26 December had the same failing load.
# This leaf takes an array and a count. Its three callers all advance to the
# next group on false, and need a non-null first object on true.
RVA = 0xA4F1DC0
ORIGINAL = bytes.fromhex(
    '448b8180000000 33d2 4585c0 7419 6690 488b01 '
    '80b8200b000000 740e ffc2 4883c108 413bd0 72e9 b001c3 32c0c3 cccccc'
)
CALLERS = {
    0xA504F43: bytes.fromhex('e878cefeff 84c0 0f84ae000000'),
    0xA505230: bytes.fromhex('e88bcbfeff 84c0 0f84a0000000'),
    0xA506346: bytes.fromhex('e875bafeff 84c0 0f844d010000'),
}


def guarded():
    # Reuse the existing index/count comparison before the first iteration.
    # This recovers space for a null check without moving either return, the
    # field read or the function boundary. The pointer is loaded only once.
    result = bytearray(ORIGINAL)
    loop, compare, reject = 11, 34, 42
    result[9:11] = bytes((0xeb, compare - 11))
    result[loop:17] = bytes.fromhex('488b01 4885c0')
    result[17:19] = bytes((0x74, reject - 19))
    result[38] = (loop - 39) & 255
    return bytes(result)


def integrate(image):
    from pe import offset
    from stash_ui import _sections
    if not {b'.dnin', b'.dnic', b'.dnim', b'.fixdn'} <= _sections(image):
        raise ValueError('Audio entry check requires the local 3745 build')
    for rva, expected in {RVA: ORIGINAL, **CALLERS}.items():
        at = offset(image, rva, len(expected))
        if image[at:at + len(expected)] != expected:
            raise ValueError(f'Unexpected audio group check or caller at {rva:#x}')
    at = offset(image, RVA, len(ORIGINAL))
    replacement = guarded()
    if len(replacement) != len(ORIGINAL):
        raise ValueError('Audio entry check changed the leaf size')
    out = bytearray(image)
    out[at:at + len(ORIGINAL)] = replacement
    return bytes(out), dict(rva=RVA, bytes=len(ORIGINAL), callers=list(CALLERS),
                            sourceSHA256=sha256(ORIGINAL).hexdigest(),
                            resultSHA256=sha256(replacement).hexdigest(),
                            nullResult=False, emptyResult=True)
