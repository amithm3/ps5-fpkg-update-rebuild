# Rebuilding a PS5 fake-package update for a different base

Notes from making a PS5 debug/fake update package (`.pkg`) install on top of a
base game that was **not** the one the update was built for, without unpacking
the base. The worked example is an update from 01.002.001 to 01.002.002 for a
game whose base package came from a different source than the update.

No game files are in this repository. The scripts only read packages you
already have.

> **New to this? Follow [NOOBS.md](NOOBS.md) for plain step-by-step instructions.** The
> rest of this README explains how and why it works.

## Summary

| Step | Result |
|---|---|
| Install the downloaded update | Refused. The update was built against another copy of the base. |
| Pull the changed files out of the update | Worked, with a sparse virtual image and the base's own copies to fill gaps. |
| Rebuild a full package to diff against the base | Dead end. The builder can't reproduce the base's layout byte for byte. |
| Build a new update against *this* base with Onix Hub on the console | Worked. 771 MB update, built in about 2 minutes. |
| Install it | BFpilot refused the update format. The PS5's own Debug Settings package installer installed it. |

## 1. How a PS5 update package is laid out

An update file starts with a `\x7FLIH` header. Everything in it is little-endian
and counted in 64 KiB blocks.

| `LIH` offset | Meaning |
|---|---|
| `0x00` | magic `\x7FLIH`, version 1 |
| `0x10` | block size (`0x10000`) |
| `0x14` | number of data blocks the update carries |
| `0x18` | total file size |
| `0x30` / `0x38` | offset and size of the inner `\x7FCNT` metadata container |
| `0x40` / `0x48` | offset and size of the install-metadata ZIP |

The data blocks start at `0x10000`. Block 1 is an `\x7FFIH` header that describes the
**whole** target image, which is the full game size. Only the changed blocks
follow it.

The metadata container (`CNT`, big-endian, PS4-style entry table) holds `param.json`,
icons, trophies, keys and a **general-digests** entry (`0x80`). That entry records
fingerprints of the base the update is for:

| Slot | Meaning |
|---|---|
| `Origin` | the base's Content digest |
| `OriginGame` | the base's Game digest (the image fingerprint) |

`scripts/gdigests.py` prints these for any package.

The install-metadata ZIP holds the update's map files:

| File | What it is |
|---|---|
| `common/update-relocinfo.dat` (`\x7FRLC`, kind 2) | One u32 per target block. Bit `0x10000000` set means "block N of this update". Any other value means "block N of the installed base". |
| `common/gathered-relocinfo.dat` (kind 1) | The reverse index: which update block holds each target block. |
| `common/origin-relocinfo.dat`, `target-relocinfo.dat` (kind 0) | Identical to each other. They also mark one replaced region before the metadata area. |
| `common/etc/relocinfoset.dat` (`\x7FRIS`) | Wraps a copy of the origin map, plus a `\x7Fbmp` bitmap with one bit per block. Stamped with the target version. |
| `common/etc/naps_meta_*.dat` | Layout metadata. `naps_meta_18` (about 370 MB) lists the block extents of every file. |
| `config/<content-id>/playgo-chunk.crc` | One little-endian CRC-32C per 64 KiB block of the **target** package. |

A base package carries the same kind of ZIP after its `CNT`. The installer unpacks it
into the game folder rather than keeping it in `app.pkg`. **That matters for step 5.**

The content flags in the `CNT` header at offset `0x78` mark the package kind.
`0x4A420000` has the *subsequent patch* bit `0x40000000` set.

## 2. Why the downloaded update would not install

Each of these alone is enough for the PS5 to refuse it:

1. **Wrong fingerprint.** The update's `OriginGame` was `fb0be14d…`. The installed
   base's Game digest was `f37baf26…`.
2. **Wrong layout.** `update-relocinfo.dat` expected a base of at least 3,361,682
   blocks (about 220 GB). The installed base's image had 3,233,145 (`FIH` field `0x18`
   divided by `0x10000`). 128,537 of the blocks the update keeps "in place" pointed past
   the end of this base. `scripts/relocinfo.py <update.pkg> 3233145` shows this.
3. **Different base build.** The update's `origin-param.json` expected system
   software `0x12000000`. This base had been repacked with `0x01000000`.
4. **The installer.** BFpilot's installer only handles `FIH` packages, and this was an
   `LIH` package.

Repacked fake bases (`fih.official: False`) differ in layout from build to build.
A block-level update only fits the exact base file it was built against.

## 3. Getting the changed files out (no full unpack)

1. `scripts/extract_pkg.py <update.pkg> <out>` writes the readable `sce_sys` entries and
   unpacks the install-metadata ZIP.
2. `scripts/build_sparse.py <update.pkg> <update-relocinfo.dat> <sparse.pkg>` places
   each update block at its target position in a sparse file (about 205 GB logical,
   about 300 MB on disk with APFS). The script appends the update's `CNT` section at the
   image end (`FIH` field `0x58`) so package readers can find it.
3. UltraPack's bundled `ffpfsc-pkg-tool` can then list and extract the updated tree
   with the default passcode:
   `ffpfsc-pkg-tool list-inner <sparse.pkg>` and
   `ffpfsc-pkg-tool extract-inner <sparse.pkg> <out> --members <list>`.
4. New files come out whole. Changed files come out mostly as zeros, because their
   unchanged blocks live in the base. Extract the same files from the base, then run
   `scripts/rebuild_changed_files.py`. It trims the base copy to the new size, which drops
   the packaging tool's `\0\0<len>\0\x08<name>:…` trailer, and lays the update's real
   chunks over it.

In the example, the update replaced `eboot.bin`, `sce_module/libc.prx` and
`sce_module/libSceNpCppWebApi.prx`, 407 bytes in total. It also added `fakelib2/*`,
`k9.psp` and `dlc_emu.ini`.

## 4. Dead ends

- **MkPFS on the inner image:** it uses an all-zero EKPFS key. Fake packages derive
  the key from the passcode instead, so the inodes come out as garbage.
- **Packwright `extract`:** reports "no files that can be extracted" for an `LIH` package.
- **UltraPack `inspect` on the `LIH`:** "unknown magic". It only reads `FIH`.
- **Rebuilding the base with UltraPack and diffing:** the builder plans a fresh layout.
  It also drops junk files, sets a retail bit in executables and adds a license. After the
  first small change, all data sat **1,071 bytes** later than in the base. That isn't a
  multiple of 64 KiB, so nearly every block differed.
- **LibProsperoPkg:** it can *classify* patch kinds (First, Subsequent, Delta, Cumulative)
  and has the origin-digest slots. Its builder only produces applications and add-ons,
  never updates.

## 5. What worked: Onix Hub on the console

[Onix Hub](https://github.com/abasow/onix-hub) (v17) runs on the PS5 as a payload. Its
**Patch / Update** screen takes a base `.pkg` and a folder or ZIP of patch files. It writes
an update package holding only the changed blocks, built against that exact base.

1. **Make the patch ZIP.** Put the changed and new files at their paths relative to the
   game root (`eboot.bin`, `sce_module/…`, `fakelib2/…`). Leave out `sce_sys/param.json`:
   Onix Hub writes the version itself.
2. **Use the full base file.** Choose the original base `.pkg` (here on a USB drive,
   `/mnt/usb1/...`), **not** the console's `/user/app/<TITLE>/app.pkg`. The installed
   copy has no install-metadata ZIP, so Onix Hub fails with
   `the base SI has no stored playgo-chunk.crc`.
   Before relying on the USB file, check it is the installed one. The console's
   `app.json` names the source file, and `scripts/crc_check.py app.crc <base.pkg>`
   compares blocks against the console's `app.crc`.
3. **Check first** (dry run) lists the replaced and added files and writes nothing.
4. **Write**, with update mode on (`lih=1`) and a manual target version.

The web API the page uses (`Authorization: Bearer <token>` after pairing with the code
shown on the PS5):

```text
POST /api/pair/show                       # show the pairing code as a PS5 notification
POST /api/pair            code=<6 digits> # returns a bearer token
GET  /api/fs/pkginfo?path=<base.pkg>
GET  /api/patchmap?image=<base.pkg>&patch=<zip>&arcroot=
POST /api/patch  image=<base.pkg> patch=<zip> out=<new.pkg> prefix= dry=1|0 force=1
                 addroot=1 exact=1 flat=0 byname=1 lih=1 lihtgt=<NN.NNN.NNN> ...
GET  /api/patchstatus                     # state, log, replaced/added counts, out_path
```

### Check the output before installing

- `scripts/gdigests.py <new-update.pkg> <cnt offset>`: `Origin` and `OriginGame` must
  equal the base's `Content` and `Game` digests.
- `scripts/relocinfo.py <new-update.pkg> <base image blocks>`: no references past the end
  of the base. Use the base's image size in blocks, from its `FIH` header field `0x18`
  divided by `0x10000`: 3,233,145 here. Here, 3,230,597 blocks were kept in place, which
  equals the base's `inner_blocks`, and 2,599 came from the update.
- `param.json`: `contentVersion` is the new version, `originContentVersion` the base's.

### Install

BFpilot doesn't install `LIH` update packages. The console's own installer does:
copy the update to a USB drive, then go to
**Settings → System → Debug Settings → Game → Package Installer**.
The update is merged into the installed `app.pkg` in place. There is no separate
`/user/patch/<TITLE>` folder. `app.pkg`, `app.crc`, `app.pbm` and `app.json` are rewritten,
and `/user/appmeta/<TITLE>/param.json` shows the new `contentVersion`.

## 6. Checking the game really runs the update

With the game running, its files are at `/mnt/sandbox/<TITLE>_000/app0`:

- the added files (`fakelib2/`, `k9.psp`, `dlc_emu.ini`) are present
- the SHA-256 of `eboot.bin` equals the rebuilt one, not the base's

## Scripts

| Script | What it does |
|---|---|
| `scripts/extract_pkg.py` | Writes an update's readable `sce_sys` entries and unpacks its install-metadata ZIP. |
| `scripts/build_sparse.py` | Builds a sparse virtual target image from an update and its relocinfo, with the update's `CNT` appended. |
| `scripts/changed_files.py` | Compares base and update file listings and writes `--members` lists of new and changed files. |
| `scripts/rebuild_changed_files.py` | Fills zero chunks of extracted changed files from the base's copies. |
| `scripts/gdigests.py` | Prints a package's general digests (`CNT` entry `0x80`). |
| `scripts/relocinfo.py` | Summarises a block map and checks it against a base size. |
| `scripts/crc_check.py` | Samples a package's blocks against a console `app.crc` (CRC-32C). |

They use only the Python standard library. Run them with `python3 -I`.

## Tools used

- [Onix Hub](https://github.com/abasow/onix-hub): builds the update on the console
- [PS5 UltraPack](https://github.com/knutwurst/ps5-ultrapack): its `ffpfsc-pkg-tool` (list, extract, inspect, validate)
- [Packwright](https://github.com/itsmemac/Packwright): package info
- [LibProsperoPKG](https://github.com/SvenGDK/LibProsperoPKG): format reference (digest slots, patch kinds)
- [MkPFS](https://github.com/PSBrew/MkPFS)
- BFpilot: file manager and download API used for read-only checks

## Disclaimer

This repository is documentation and research notes, provided as is, without
warranty of any kind (see [LICENSE](LICENSE)). It contains no game files, keys or
copyrighted content, and it isn't affiliated with or endorsed by Sony Interactive
Entertainment or any game publisher.

Modifying a console or its software can void warranties, break terms of service, damage
installed data or make a game unplayable. You use this information and these scripts at
your own risk. You alone are responsible for complying with the laws and agreements that
apply to you, and for using only games and packages you are entitled to use.

## License

[MIT](LICENSE)
