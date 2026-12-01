"""Check a package file against a console's per-block checksum table.

An installed game's /user/app/<TITLE>/app.crc (and the playgo-chunk.crc in a
package's install-metadata ZIP) is one little-endian CRC-32C per 64 KiB block
of app.pkg, with no header. This samples blocks of a local .pkg and compares.

usage: crc_check.py <app.crc> <package.pkg> [samples]
"""
import os
import random
import struct
import sys

crc_path, pkg_path = sys.argv[1:3]
samples = int(sys.argv[3]) if len(sys.argv) > 3 else 300

TABLE = []
for i in range(256):
    c = i
    for _ in range(8):
        c = (c >> 1) ^ 0x82F63B78 if c & 1 else c >> 1
    TABLE.append(c)


def crc32c(b: bytes) -> int:
    c = 0xFFFFFFFF
    for x in b:
        c = TABLE[(c ^ x) & 0xFF] ^ (c >> 8)
    return c ^ 0xFFFFFFFF


crc = open(crc_path, "rb").read()
n = len(crc) // 4
print(f"table covers {n:,} blocks = {n * 0x10000:,} bytes; package is {os.path.getsize(pkg_path):,} bytes")
random.seed(1)
idx = sorted(set(random.sample(range(n), min(samples, n))) | set(range(max(0, n - 40), n)) | {0, 1, 2})
bad = []
with open(pkg_path, "rb") as f:
    for i in idx:
        f.seek(i * 0x10000)
        if crc32c(f.read(0x10000)) != struct.unpack_from("<I", crc, i * 4)[0]:
            bad.append(i)
print(f"checked {len(idx)} blocks: {'all match' if not bad else f'{len(bad)} mismatch(es), first {bad[:10]}'}")
