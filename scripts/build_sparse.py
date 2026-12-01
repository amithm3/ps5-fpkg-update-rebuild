"""Lay the LIH patch's blocks at their target positions in a sparse file; unknown blocks stay holes."""
import array
import os
import struct
import sys

lih, reloc, out = sys.argv[1:4]
BS = 0x10000

with open(lih, "rb") as f:
    h = f.read(0x50)
assert h[:4] == b"\x7fLIH"

r = open(reloc, "rb").read()
nblocks = struct.unpack_from("<I", r, 0x14)[0]
m = array.array("I")
m.frombytes(r[0x1000:0x1000 + nblocks * 4])

placed = 0
with open(lih, "rb") as src, open(out, "wb") as dst:
    dst.truncate(nblocks * BS)
    for tgt, v in enumerate(m):
        if v & 0x10000000:
            idx = v & 0x0FFFFFFF
            src.seek(idx * BS)
            blk = src.read(BS)
            dst.seek(tgt * BS)
            dst.write(blk)
            placed += 1
print("target blocks", nblocks, "placed from patch", placed)
for tgt in (0,):
    print("target block 0 <- patch idx", hex(m[0] & 0x0FFFFFFF))
