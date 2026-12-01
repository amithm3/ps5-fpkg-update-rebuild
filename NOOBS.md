# Beginner guide: make an update fit your game, then install it

Use this when a PS5 fake-package **update** won't install over the **base game** you
already have, because the two came from different sources.

The idea: take the changed files out of the update, then let Onix Hub build a **new
update made for your copy** of the game.

Steps 1–5 run on your computer, and step 6 onwards on the PS5. Expect about 30 minutes,
most of it copying files.

---

## What you need

| Item | Notes |
|---|---|
| Jailbroken PS5 with an **ELF loader** on port **9021** | Whatever your jailbreak uses to send payloads. |
| **USB drive**, exFAT | Holds the base game `.pkg`. It needs about 1 GB free. |
| The **base game `.pkg`** | The **exact file you installed** the game from. |
| The **update `.pkg`** | The one that won't install. |
| A computer with **Python 3** | macOS, Linux or Windows. |
| This repo | `git clone https://github.com/amithm3/ps5-fpkg-update-rebuild` |
| [PS5 UltraPack](https://github.com/knutwurst/ps5-ultrapack/releases) | Only its package tool is used, `ffpfsc-pkg-tool`. |
| [Onix Hub](https://github.com/abasow/onix-hub/releases) | Get `onix-hub.elf`. |
| stuck understanding this? | ask claude / chatgpt to help you |

**Where `ffpfsc-pkg-tool` is** after unzipping UltraPack on macOS:
`PS5 UltraPack.app/Contents/Frameworks/backend/native/ffpfsc-pkg-tool`. On macOS, run it
with its own libraries, by setting this once per terminal:

```sh
TOOL="/path/to/PS5 UltraPack.app/Contents/Frameworks/backend/native/ffpfsc-pkg-tool"
export DYLD_FALLBACK_LIBRARY_PATH="$(dirname "$TOOL")"
```

On Windows or Linux, look in the `backend/native` folder inside the UltraPack download.
On Windows the file is `ffpfsc-pkg-tool.exe`.

**On Windows, run the commands in Git Bash** (it comes with
[Git for Windows](https://git-scm.com/download/win)) or in WSL, not in `cmd` or PowerShell.
The commands use shell syntax (`VAR=…`, `"$VAR"`, `$(cat …)`) that `cmd` and PowerShell
don't understand, and PowerShell's `>` writes files in an encoding the scripts can't read.

The commands below use these names. Swap in your own paths:

```sh
BASE=/path/to/Game-Base.pkg
UPDATE=/path/to/Game-Update.pkg
REPO=/path/to/ps5-fpkg-update-rebuild
```

---

## 1. Unpack the update's small parts

```sh
python3 -I "$REPO/scripts/extract_pkg.py" "$UPDATE" work
```

This creates `work/sce_sys/` (icons, `param.json`) and `work/game/common/update-relocinfo.dat`,
the update's block map.

## 2. Turn the update into a readable "virtual game"

```sh
python3 -I "$REPO/scripts/build_sparse.py" "$UPDATE" work/game/common/update-relocinfo.dat work/virtual.pkg
```

`virtual.pkg` *looks* about 200 GB but uses only a few hundred MB of real disk space.
Use a drive formatted APFS (Mac) or NTFS (Windows), which support sparse files.

## 3. Find which files the update changes

```sh
"$TOOL" list-inner "$BASE"            > work/base_tree.json
"$TOOL" list-inner work/virtual.pkg   > work/update_tree.json
python3 -I "$REPO/scripts/changed_files.py" work/base_tree.json work/update_tree.json work/members
```

This prints the **new** files and the files that **may have changed**, and writes the
lists to `work/members-new.txt`, `work/members-changed.txt` and `work/members-all.txt`.

"May have changed" covers every file whose size differs, plus all game code
(`eboot.bin`, `.prx`, `.sprx`) of the same size: a mod can change a few bytes of code
without changing its size. Step 4 checks those and drops the ones that didn't change.

## 4. Pull those files out

```sh
"$TOOL" extract-inner work/virtual.pkg work/patch     --members work/members-all.txt
"$TOOL" extract-inner "$BASE"          work/basefiles --members work/members-changed.txt
python3 -I "$REPO/scripts/rebuild_changed_files.py" work/patch work/basefiles work/patch $(cat work/members-changed.txt)
```

The last line completes the changed files. The update only carries the parts that
changed, so the rest is filled in from your base. A file the update didn't touch at all
is printed as `not changed by the update, left out of the patch` and removed from
`work/patch`.

**Only if step 3 said `members-changed.txt is empty`**, skip the last two lines:
`extract-inner` stops with `--members file lists no paths` on an empty list. Don't skip
them just because `SIZE CHANGED` is 0: same-size game code still needs them.

## 5. Zip them

```sh
cd work/patch && zip -r ../patch.zip . -x '.DS_Store' && cd -
```

Git Bash on Windows has no `zip`. Instead, open `work/patch` in File Explorer, select
everything inside it, right-click and choose **Compress to ZIP file**, then name it
`patch.zip`.

Check that the ZIP holds the game's paths at its top level, for example `eboot.bin` and
`sce_module/...`, not a wrapping folder. Leave out `sce_sys/param.json`: Onix Hub
writes the version itself.

## 6. Start Onix Hub on the PS5

1. Copy **`patch.zip`** and your **base `.pkg`** onto the USB drive, then plug it into the PS5.
2. Send **`onix-hub.elf`** to the PS5's ELF loader on port **9021** with your payload
   sender. On macOS or Linux, for example:
   `python3 -c "import socket;s=socket.create_connection(('PS5-IP',9021));s.sendall(open('onix-hub.elf','rb').read())"`
3. On your computer, open **`http://PS5-IP:1111`** in a browser.
4. A **6-digit code** pops up on the PS5 as a notification. Type it into the browser.
   If you missed it, press "show code again".

You can also use the **Onix Hub** app on the PS5 with the controller. It has the same screens.

## 7. Build the new update

In Onix Hub, open **Patch / Update**:

1. **Base:** choose the base `.pkg` **on the USB drive**, for example
   `/mnt/usb1/.../Game-Base.pkg`.
   ⚠️ **Don't** choose `/user/app/<ID>/app.pkg`, the installed copy. It's missing a file Onix
   Hub needs, and you'll get *"the base SI has no stored playgo-chunk.crc"*.
2. **Patch:** choose `patch.zip`.
3. **Version:** choose **Manual** and type the update's version, for example `01.002.002`.
4. Leave **"write the patch into the base (no update)"** **unticked**.
5. Press **Check first**. It should list your files as *replaced* and *added*, with
   **0 missing**.
6. Press **Write**. A new update `.pkg` appears, usually in a minute or two.

## 8. Install it

Copy the new update `.pkg` to the USB drive, then on the PS5 go to
**Settings → System → Debug Settings → Game → Package Installer** and pick it.

BFpilot can't install update packages. Use the Debug Settings installer.

## 9. Check it worked

- On the home screen: highlight the game, press **Options**, then **Information**. The
  version shows the update's number.
- For proof, start the game and compare its `eboot.bin` with the one in `work/patch`. Using
  a PS5 file manager, copy `/mnt/sandbox/<GAME-ID>_000/app0/eboot.bin` and run:
  `shasum -a 256 eboot.bin work/patch/eboot.bin`. The two hashes must be identical.

---

## If something goes wrong

| Problem | Fix |
|---|---|
| `not an update package (no \x7FLIH header)` | The update file is a full game package, not an update. You don't need this guide: install it normally. |
| `Embedded CNT header lies outside the package` | Use the latest `build_sparse.py` from this repo. |
| Onix Hub: *"the base SI has no stored playgo-chunk.crc"* | You picked the installed `app.pkg`. Pick the original base `.pkg` on USB. |
| Onix Hub **Check first** shows files as *missing* | The ZIP has an extra folder level. Re-zip from *inside* `work/patch`. |
| The update installs but the game won't start | The base `.pkg` isn't the one you installed. Check it with `scripts/crc_check.py` (see [README](README.md)). |
| Port 9021 closed | Start your jailbreak's ELF loader first. |

All of this is at your own risk. See the [Disclaimer](README.md#disclaimer).
