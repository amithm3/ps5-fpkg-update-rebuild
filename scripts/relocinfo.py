"""Summarise an update's block map (common/update-relocinfo.dat, magic \\x7FRLC).

Layout: 4 KiB header, then one little-endian u32 per 64 KiB block of the
target image. A value with bit 0x10000000 set means "take block
(value & 0x0FFFFFFF) from the update package"; any other value is a block
index in the installed base image.

usage: relocinfo.py <update-relocinfo.dat> [base_image_blocks]
       (or pass an update .pkg: its install-metadata ZIP is opened for you)
"""
import array
import struct
import sys
import zipfile

src = sys.argv[1]
if zipfile.is_zipfile(src):
    with zipfile.ZipFile(src) as z:
        data = z.read("common/update-relocinfo.dat")
else:
    data = open(src, "rb").read()

assert data[:4] == b"\x7fRLC", data[:4]
kind = struct.unpack_from("<H", data, 0x04)[0]  # 0 origin/target, 1 gathered, 2 update
n = struct.unpack_from("<I", data, 0x14)[0]
print(f"relocinfo kind {kind} ({ {0: 'origin/target', 1: 'gathered', 2: 'update'}.get(kind, '?') })")
m = array.array("I")
m.frombytes(data[0x1000:0x1000 + n * 4])

from_update = sum(1 for v in m if v & 0x10000000)
identity = sum(1 for i, v in enumerate(m) if not v & 0x10000000 and v == i)
moved = sum(1 for i, v in enumerate(m) if not v & 0x10000000 and v != i)
print(f"target blocks {n:,}: from update {from_update:,}, kept in place {identity:,}, moved {moved:,}")

if len(sys.argv) > 2:
    base_blocks = int(sys.argv[2])
    beyond = sum(1 for v in m if not v & 0x10000000 and v >= base_blocks)
    print(f"references past the end of a {base_blocks:,}-block base: {beyond:,} "
          f"({'fits' if beyond == 0 else 'DOES NOT FIT this base'})")
