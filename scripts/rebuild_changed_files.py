"""Rebuild files that an update changes only partly.

When an update's changed files are extracted from a sparse virtual image
(see build_sparse.py), every 64 KiB chunk the update didn't ship comes out as
zeros. Those chunks are unchanged from the base, so this script takes the
base's copy of each file, trims it to the update's size (which drops the
packaging tool's trailing name marker, e.g. b"\\x00\\x00\\x17\\x00\\x08eboot:..."),
and lays the update's real (non-zero) chunks over it.

usage: rebuild_changed_files.py <holey_dir> <base_dir> <out_dir> <relative/file> [...]
"""
import os
import sys

CHUNK = 0x10000


def main() -> None:
    holey_dir, base_dir, out_dir, *files = sys.argv[1:]
    if not files:
        raise SystemExit(__doc__)
    for rel in files:
        holey = open(os.path.join(holey_dir, rel), "rb").read()
        base = open(os.path.join(base_dir, rel), "rb").read()
        out = bytearray(base[:len(holey)])
        real = 0
        for i in range(0, len(holey), CHUNK):
            c = holey[i:i + CHUNK]
            if c.strip(b"\0"):
                out[i:i + len(c)] = c
                real += 1
        dest = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with open(dest, "wb") as fh:
            fh.write(out)
        print(f"{rel}: {real} chunk(s) from the update over the base, {len(out):,} bytes, "
              f"trimmed {len(base) - len(holey)} trailing base byte(s): {base[len(holey):]!r}")


main()
