"""Compare two file listings from `ffpfsc-pkg-tool list-inner` (base vs update).

Prints the files that are new in the update and the files that may have
changed, and writes them to <out_prefix>-new.txt, <out_prefix>-changed.txt and
<out_prefix>-all.txt (one path per line: the format --members expects).

"May have changed" means: the size differs, or the file is game code
(eboot.bin, *.prx, *.sprx, *.self, *.elf) of the same size. A mod can change a
few bytes of code without changing its size, so the listing alone can't tell.
Those are small, so they are always extracted, and rebuild_changed_files.py
then drops any that the update didn't actually touch.

Files under sce_sys/ and macOS junk (.DS_Store, ._*) are skipped.

Limitation: a non-code file (an archive, a video, ...) that changed but kept
exactly the same size is not detected.

usage: changed_files.py <base_tree.json> <update_tree.json> [out_prefix]
"""
import json
import sys

base_path, upd_path = sys.argv[1:3]
prefix = sys.argv[3] if len(sys.argv) > 3 else "members"


def files(path):
    """Game files only: sce_sys/ (metadata) is left out because Onix Hub writes that
    itself, and macOS junk files are ignored."""
    tree = json.load(open(path))
    return {e["path"]: e.get("size") for e in tree["entries"]
            if e.get("type") == "file" and e.get("source") == "pfs"
            and not e["path"].startswith("sce_sys/")
            and not e["path"].rsplit("/", 1)[-1].startswith((".DS_Store", "._"))}


CODE = (".prx", ".sprx", ".self", ".elf")


def is_code(path):
    name = path.rsplit("/", 1)[-1].lower()
    return name == "eboot.bin" or name.endswith(CODE)


base, upd = files(base_path), files(upd_path)
new = sorted(p for p in upd if p not in base)
resized = sorted(p for p in upd if p in base and upd[p] != base[p])
samesize_code = sorted(p for p in upd if p in base and upd[p] == base[p] and is_code(p))
changed = sorted(resized + samesize_code)
gone = sorted(p for p in base if p not in upd)

for title, items in (("NEW in the update", new), ("SIZE CHANGED", resized),
                     ("SAME SIZE, game code (checked in step 4)", samesize_code),
                     ("REMOVED by the update", gone)):
    print(f"{title}: {len(items)}")
    for p in items:
        print(f"   {p}  ({base.get(p, '-')} -> {upd.get(p, '-')})")

for name, items in (("new", new), ("changed", changed), ("all", new + changed)):
    with open(f"{prefix}-{name}.txt", "w") as fh:
        fh.write("".join(p + "\n" for p in items))
print(f"wrote {prefix}-new.txt, {prefix}-changed.txt, {prefix}-all.txt")
if not changed:
    print(f"\nNothing to check for changes, so {prefix}-changed.txt is empty. In step 4 of\n"
          "NOOBS.md, run only the first extract-inner line and skip the other two.")
