"""Print the GENERAL_DIGESTS (CNT entry 0x80) of a package; arg2 = offset of its CNT."""
import struct
import sys

NAMES = ["Content", "Game", "Header", "System", "MajorParam", "Param", "Playgo", "Trophy",
         "Manual", "Keymap", "Origin", "Target", "OriginGame", "TargetGame"]


def read(path, cnt):
    f = open(path, "rb")
    f.seek(cnt)
    h = f.read(0x1000)
    n = struct.unpack_from(">I", h, 0x10)[0]
    to = struct.unpack_from(">I", h, 0x18)[0]
    f.seek(cnt + to)
    t = f.read(n * 32)
    for i in range(n):
        eid, _, flags, _, off, size = struct.unpack_from(">IIIIII", t, i * 32)
        if eid == 0x80:
            f.seek(cnt + off)
            d = f.read(size)
            unk1, typ = struct.unpack_from(">HH", d, 0)
            mask = struct.unpack_from(">I", d, 0x1C)[0]
            out = {}
            for k, name in enumerate(NAMES):
                o = 0x20 + k * 0x20
                if o + 32 <= len(d):
                    out[name] = d[o:o + 32]
            return typ, mask, size, flags, out
    raise SystemExit("no 0x80 entry")


label, path, cnt = sys.argv[1], sys.argv[2], int(sys.argv[3], 0)
typ, mask, size, flags, out = read(path, cnt)
print(f"== {label}: type=0x{typ:x} size={size} entryflags=0x{flags:08x} set_mask=0x{mask:04x}")
for k, (name, v) in enumerate(out.items()):
    setbit = "set" if mask & (1 << (k + 1)) else "   "
    print(f"  {setbit} {name:11} {v.hex()}")
