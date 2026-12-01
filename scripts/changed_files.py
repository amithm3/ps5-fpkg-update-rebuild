"""Compare two file listings from `ffpfsc-pkg-tool list-inner` (base vs update).

Prints the files that are new in the update and the files whose size changed,
and writes them to <out_prefix>-new.txt, <out_prefix>-changed.txt and
<out_prefix>-all.txt (one path per line: the format --members expects).

Files under sce_sys/ and macOS junk (.DS_Store, ._*) are skipped.

Limitation: a file that changed but kept exactly the same size is not
detected by sizes alone. Check those by extracting them (see NOOBS.md).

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


base, upd = files(base_path), files(upd_path)
new = sorted(p for p in upd if p not in base)
changed = sorted(p for p in upd if p in base and upd[p] != base[p])
gone = sorted(p for p in base if p not in upd)

for title, items in (("NEW in the update", new), ("SIZE CHANGED", changed), ("REMOVED by the update", gone)):
    print(f"{title}: {len(items)}")
    for p in items:
        print(f"   {p}  ({base.get(p, '-')} -> {upd.get(p, '-')})")

for name, items in (("new", new), ("changed", changed), ("all", new + changed)):
    with open(f"{prefix}-{name}.txt", "w") as fh:
        fh.write("".join(p + "\n" for p in items))
print(f"wrote {prefix}-new.txt, {prefix}-changed.txt, {prefix}-all.txt")
if not changed:
    print(f"\nNo file changed size, so {prefix}-changed.txt is empty. In step 4 of NOOBS.md,\n"
          "run only the first extract-inner line and skip the other two.")
