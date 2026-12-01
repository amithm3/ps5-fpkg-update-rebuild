"""Extract a PS5 LIH fake pkg: inner CNT sce_sys entries + the embedded ZIP of game files."""
import os
import struct
import sys
import zipfile

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)

with open(src, "rb") as f:
    hdr = f.read(0x50)
    cnt_off = struct.unpack_from("<Q", hdr, 0x30)[0]
    data_off = struct.unpack_from("<Q", hdr, 0x40)[0]

    # Inner CNT package: named sce_sys entries.
    f.seek(cnt_off)
    ch = f.read(0x100)
    n = struct.unpack_from(">I", ch, 0x10)[0]
    table = struct.unpack_from(">I", ch, 0x18)[0]
    f.seek(cnt_off + table)
    t = f.read(n * 32)
    ents = [struct.unpack_from(">IIIIII", t, i * 32) for i in range(n)]
    names = b""
    for e in ents:
        if e[0] == 0x200:
            f.seek(cnt_off + e[4])
            names = f.read(e[5])
    sce = os.path.join(out, "sce_sys")
    skipped = []
    for eid, noff, flags, _, off, size in ents:
        if not noff:
            continue
        name = names[noff:names.index(b"\0", noff)].decode()
        if flags & 0x80000000:  # encrypted entry
            skipped.append(name)
            continue
        dest = os.path.realpath(os.path.join(sce, name))
        if not dest.startswith(os.path.realpath(sce) + os.sep):
            raise SystemExit(f"unsafe name {name!r}")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        f.seek(cnt_off + off)
        with open(dest, "wb") as o:
            o.write(f.read(size))
    print("sce_sys extracted; encrypted (skipped):", skipped)

    # Game files: a ZIP starting at data_off. zipfile copes with the leading bytes.
    f.seek(data_off)
    if f.read(4) != b"PK\x03\x04":
        raise SystemExit("data block is not a ZIP")

with zipfile.ZipFile(src) as z:
    bad = z.testzip()
    print("zip entries:", len(z.infolist()), "crc ok" if bad is None else f"first bad: {bad}")
    z.extractall(os.path.join(out, "game"))  # extractall sanitises ../ and absolute paths
print("done")
