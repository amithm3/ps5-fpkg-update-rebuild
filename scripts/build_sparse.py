"""Turn a PS5 update (.pkg, \\x7FLIH) into a sparse virtual "updated game" image.

Each block the update ships is written at the position its block map says.
Blocks that come from the base are left as holes (zeros that take no disk
space on APFS / NTFS sparse files). The update's metadata section (CNT) is
appended after the image, the way a normal package keeps it, so package tools
can read the result.

usage: build_sparse.py <update.pkg> <update-relocinfo.dat> <out.pkg>
       (update-relocinfo.dat comes from: extract_pkg.py <update.pkg> <dir>
        -> <dir>/game/common/update-relocinfo.dat)
"""
import array
import struct
import sys

lih_path, reloc_path, out_path = sys.argv[1:4]
BS = 0x10000

with open(lih_path, "rb") as f:
    h = f.read(0x50)
if h[:4] != b"\x7fLIH":
    raise SystemExit("not an update package (no \\x7FLIH header)")
cnt_off, cnt_size = struct.unpack_from("<QQ", h, 0x30)

r = open(reloc_path, "rb").read()
if r[:4] != b"\x7fRLC":
    raise SystemExit("not a relocinfo file (no \\x7FRLC header)")
nblocks = struct.unpack_from("<I", r, 0x14)[0]
m = array.array("I")
m.frombytes(r[0x1000:0x1000 + nblocks * 4])

placed = 0
with open(lih_path, "rb") as src, open(out_path, "wb") as dst:
    dst.truncate(nblocks * BS)
    for tgt, v in enumerate(m):
        if v & 0x10000000:
            src.seek((v & 0x0FFFFFFF) * BS)
            dst.seek(tgt * BS)
            dst.write(src.read(BS))
            placed += 1

    # The image ends where the target FIH header (target block 0) says; the CNT goes there.
    dst.flush()
    with open(out_path, "rb") as rd:
        fih = rd.read(0x60)
    if fih[:4] != b"\x7fFIH":
        raise SystemExit("target block 0 is not an \\x7FFIH header; can't place the CNT")
    image_end = struct.unpack_from("<Q", fih, 0x58)[0]
    src.seek(cnt_off)
    dst.seek(image_end)
    left = cnt_size
    while left:
        chunk = src.read(min(left, 1 << 24))
        if not chunk:
            raise SystemExit("update file ended early while copying the CNT")
        dst.write(chunk)
        left -= len(chunk)

print(f"target blocks {nblocks:,}, placed from the update {placed:,}, "
      f"CNT ({cnt_size:,} bytes) appended at 0x{image_end:x} -> {out_path}")
