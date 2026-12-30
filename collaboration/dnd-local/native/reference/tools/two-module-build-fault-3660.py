"""Build a one-shot pre-spawn fault probe. Never deploys or starts the game."""
import hashlib
import json
import struct
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parent = root / "runtime/tutorial-inventory-candidate-3657-portal-copy/DungeonCrawler.exe"
output = root / "runtime/tutorial-inventory-candidate-3660-fault-corrected"
parent_hash = "e5d102383a3b4cdf139a179eec2043c2e74b959f1d897da5e5b23370dc1b63bf"
scratch = 0x14562200
image = bytearray(parent.read_bytes())
assert hashlib.sha256(image).hexdigest() == parent_hash
pe = struct.unpack_from("<I", image, 60)[0]
opt = pe + 24
table = opt + struct.unpack_from("<H", image, pe + 20)[0]
sections = {}
for i in range(struct.unpack_from("<H", image, pe + 6)[0]):
    h = table + i * 40
    name, size, rva, rawsize, raw = struct.unpack_from("<8sIIII", image, h)
    sections[name.rstrip(bytes(1))] = (h, size, rva, rawsize, raw)

def mapped(rva, size):
    _, _, v, n, raw = next(row for row in sections.values()
                            if row[2] <= rva and rva + size <= row[2] + row[3])
    return raw + rva - v

def original(rva, size):
    offset = mapped(rva, size)
    return bytes(image[offset:offset + size])

def rel(target, next_ip):
    return struct.pack("<i", target - next_ip)

def align(n, unit):
    return (n + unit - 1) & -unit

class Code:
    def __init__(self, start):
        self.start = start
        self.data = bytearray()
        self.fixups = []

    def emit(self, instruction):
        self.data.extend(bytes.fromhex(instruction))

    def jump_to(self, opcode, target):
        self.emit(opcode)
        self.fixups.append((len(self.data), target))
        self.data.extend(bytes(4))

    @property
    def ip(self):
        return self.start + len(self.data)

    def finish(self, labels):
        for pos, target in self.fixups:
            if isinstance(target, str):
                target = labels[target]
            self.data[pos:pos + 4] = rel(target, self.start + pos + 4)
        return self.data

code_header, _, code_rva, code_size, code_raw = sections[b".dnic"]
meta_header, meta_size, meta_rva, meta_raw_size, meta_raw = sections[b".dnim"]
_, data_size, data_rva, data_raw_size, _ = sections[b".dnin"]
assert data_rva + data_raw_size <= scratch < scratch + 0x30 <= data_rva + data_size
assert code_raw + code_size == meta_raw and meta_raw + meta_raw_size == len(image)
assert struct.unpack_from("<I", image, pe + 12)[0] == 0
cert, cert_size = struct.unpack_from("<II", image, opt + 144)
assert cert + cert_size <= meta_raw
assert original(0xC16F190, 16) == "Lobby_P\0".encode("utf-16-le")
start = code_rva + code_size

# Native LoadMap frame. No pushes/calls. Chained unwind retains original frame.
gate = Code(start)
gate.jump_to("4c8d1d", scratch)             # r11 = ticket
gate.emit("41833b00")                       # state == untouched
gate.jump_to("0f85", "resume")
gate.jump_to("488d05", 0x396D68A)           # caller after local Browse LoadMap call
gate.emit("48398508020000")                 # [rbp+208] = native caller's return
gate.jump_to("0f85", "resume")
gate.emit("4d8b97c00200004d85d2")           # r10 = context.CurrentWorld
gate.jump_to("0f84", "resume")
gate.emit("498b82a80100004885c0")           # rax = world.AuthorityGameMode
gate.jump_to("0f84", "resume")
gate.jump_to("488d0d", 0xBFCE240)
gate.emit("483908")                         # canonical Tutorial GM vtable
gate.jump_to("0f85", "resume")
gate.emit("498b8ab00100004885c9")           # rcx = World.GameState
gate.jump_to("0f84", "resume")
gate.emit("483981b0020000")                 # gs->GameMode == gm
gate.jump_to("0f85", "resume")
gate.emit("4d897b084d89531049894b1841c70301000000")
gate.emit("488b4d98")                       # original failure cleanup resource
gate.jump_to("e9", 0x39805DA)
resume = gate.ip
gate.emit("498d8fc0000000")                  # displaced lea rcx,[r15+c0]
gate.jump_to("e9", 0x3980EC4)
gate_body = gate.finish({"resume": resume})

outer_start = align(start + len(gate_body), 16)
outer = Code(outer_start)
outer.emit("4883ec28")                      # Win64 nested call shadow/alignment
outer.jump_to("e8", 0x38B00F0)              # native failure broadcast, unchanged args
outer.jump_to("4c8d1d", scratch)
outer.emit("41833b01")
outer.jump_to("0f85", "done")
outer.emit("49397b08")                      # outer TickWorldTravel RDI == ticket.Context
outer.jump_to("0f85", "done")
outer.emit("498b53104889f1")                 # (Engine=RSI, observed world)
outer.jump_to("e8", 0x39781B0)              # revalidate against live Engine context list
outer.jump_to("4c8d1d", scratch)
outer.emit("4839f8")                        # still this exact WorldContext?
outer.jump_to("0f85", "lost")
outer.emit("83b8b000000000")                 # TravelURL.Num == 0
outer.jump_to("0f85", "already")
outer.emit("80b88800000000")                 # no active seamless-travel handler
outer.jump_to("0f85", "already")
outer.emit("4883b89001000000")               # no pending net travel
outer.jump_to("0f85", "already")
outer.emit("488b90c002000083bae008000001")   # no World.NextURL
outer.jump_to("0f8f", "already")
outer.emit("41c70302000000498b53104889f1")  # consume ticket before native queue
outer.jump_to("4c8d05", 0xC16F190)           # native short Lobby_P constant
outer.emit("4531c9")                        # TRAVEL_Absolute
outer.jump_to("e8", 0x39869F0)
outer.jump_to("e9", "done")
lost = outer.ip
outer.emit("41c70303000000")
outer.jump_to("e9", "done")
already = outer.ip
outer.emit("41c70304000000")
done = outer.ip
outer.emit("4883c428c3")
outer_body = outer.finish({"done": done, "lost": lost, "already": already})

payload = bytearray(gate_body)
payload.extend(bytes(outer_start - start - len(payload)))
payload.extend(outer_body)
while len(payload) % 4:
    payload.append(0)
unwind_rva = start + len(payload)
exception, exception_size = struct.unpack_from("<II", image, opt + 136)
assert exception + exception_size == meta_rva + meta_size
rows = list(struct.iter_unpack("<III", original(exception, exception_size)))
frame = next(row for row in rows if row[0] == 0x397F900 and row[1] == 0x398134B)
payload.extend(bytes.fromhex("21000000") + struct.pack("<III", *frame))
outer_unwind = start + len(payload)
payload.extend(bytes.fromhex("0104010004420000"))  # sub rsp,28h UWOP_ALLOC_SMALL
new_rows = [(start, start + len(gate_body), unwind_rva),
            (outer_start, outer_start + len(outer_body), outer_unwind)]
assert rows[-1][1] <= start
encoded_rows = b"".join(struct.pack("<III", *row) for row in new_rows)
assert meta_size + len(encoded_rows) <= meta_raw_size
assert not any(image[meta_raw + meta_size:])
image[meta_raw + meta_size:meta_raw + meta_size + len(encoded_rows)] = encoded_rows
struct.pack_into("<I", image, opt + 140, exception_size + len(encoded_rows))
struct.pack_into("<I", image, meta_header + 8, meta_size + len(encoded_rows))
changes = []
for site, old, new in (
    (0x3980EBD, bytes.fromhex("498d8fc0000000"), b"\xe9" + rel(start, 0x3980EC2) + b"\x90\x90"),
    (0x3989C7E, b"\xe8" + rel(0x38B00F0, 0x3989C83), b"\xe8" + rel(outer_start, 0x3989C83)),
):
    assert original(site, len(old)) == old
    offset = mapped(site, len(old))
    image[offset:offset + len(old)] = new
    changes.append(dict(rva=hex(site), before=old.hex(), after=new.hex()))
unit = struct.unpack_from("<I", image, opt + 36)[0]
added = align(len(payload), unit)
assert start + added <= meta_rva
debug, debug_size = struct.unpack_from("<II", image, opt + 160)
if debug_size:
    assert debug_size % 28 == 0
    offset = mapped(debug, debug_size)
    for entry in range(offset, offset + debug_size, 28):
        assert struct.unpack_from("<I", image, entry + 24)[0] < meta_raw
image[meta_raw:meta_raw] = payload + bytes(added - len(payload))
struct.pack_into("<I", image, code_header + 8, code_size + len(payload))
struct.pack_into("<I", image, code_header + 16, code_size + added)
struct.pack_into("<I", image, meta_header + 20, meta_raw + added)
struct.pack_into("<I", image, opt + 4, struct.unpack_from("<I", image, opt + 4)[0] + added)
output.mkdir()
(output / "DungeonCrawler.exe").write_bytes(image)
(output / "manifest.json").write_text(json.dumps({
    "parentSHA256": parent_hash, "candidateSHA256": hashlib.sha256(image).hexdigest(),
    "scratchRva": hex(scratch), "changes": changes, "runtimeFunctions": new_rows,
    "stubs": [{"rva": hex(start), "bytes": gate_body.hex()},
              {"rva": hex(outer_start), "bytes": outer_body.hex()}],
    "scratchStates": {"0": "untouched", "1": "aborted", "2": "queue requested",
                      "3": "original world no longer current", "4": "native travel already pending or queued"},
    "intentionalFaultOnce": True, "keepsParentPortal": True, "gameLaunched": False,
    "rollback": "Restore unchanged 3657 parent; original static layers are retained.",
}, indent=2), encoding="utf-8")

