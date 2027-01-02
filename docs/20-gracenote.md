# 20 · Gracenote

Research behind the **Gracenote off** item ([#61](https://github.com/CeyssensHelder/MiatOff/issues/61)), from the dumps
of the reference 2017 EU MX-5 ND1 on 74.00.324. What the installer changes is in
[aa-touch-stick/README.md](../aa-touch-stick/README.md#gracenote-off-builder-item-experimental).

## Where it lives

| What | Path | Notes |
|---|---|---|
| Server | `/jci/gracenote/gracenote_server` (link in `/jci/bin`) | runs as `cmu`, started by the Service Manager |
| Client library | `/jci/lib/libjcigracenote_client.so` | used by the audio services (which ones was not checked: the binaries are not in the dump) |
| Config | `/jci/gracenote/gracenote_config.xml` | database paths, worker limits, a lookup confidence threshold, licence keys (never copy it) |
| Database | `/resources/gracenotedb/` | on the read-only resources partition (`mmcblk0p1`) |
| Working copy | `/tmp/gracenotedb/` | RAM |
| Saved data | `/data/gracenotedb_save/`, `/data/gracenoteCoverArt_save/` | updates and cover art; the cover-art folder was empty |

## How it starts

In `sm.conf` (and `sm_WCP.conf`) `gracenote_server` is a `process` with `autorun="yes"`, `reset_board="yes"`,
`retry_count="0"`, waiting for `emmc_mount` and `stage_usb`. The only service that waits for it is `jciBTMUSIC`
(Bluetooth audio, `reset_board="yes"`, `retry_count="6"`). USB audio (`jciUSBM`, `jciUSBMS`) does not wait for it.

## What was ruled out

- **A setting.** Some Mazda manuals offer an album-art priority (the files' art or Gracenote's). Neither the screens
  (`/jci/gui/apps`) nor the English strings of 74.00.324 have it.
- **Removing or hiding the database.** It sits on a partition MiatOff has never written. What the server does without
  it is unknown; if it quits, `reset_board="yes"` restarts the unit, possibly at every boot.
- **Interrupting a Gracenote update** (a forum method): reported not to work on recent firmware, and it needs an
  update newer than the installed one.

## Testing it in the car

`gracenote_server` also has a client in the process the unit starts for a plugged-in USB drive (`fsdev`). If a stick was
not read any more without the server, the stick that undoes *Gracenote off* would not be read either. So the first test was
a separate, one-off stick (not in the builder) that turned it off for **one start**, after which
the unit itself put `sm.conf` back. A unit reset early in the start would come back at every start, without a stick to stop
it, so the test file also set `reset_board="no"` for the USB services and for every service that had the client library
loaded. The builder item makes the same edits: its file for the reference car (variant `3v`) has the sha256 the car logged in the test, `24b6a2c3…4438`.

### Result

2026-12-31, the reference 2017 EU MX-5 ND1, one start.

| | Gracenote on | Gracenote off |
|---|---|---|
| `gracenote_server` | runs from 22 to 24 s | not running, checked at 244 s and 511 s |
| USB stick starts the installer and plays music | yes | yes |
| Cover art in the USB files | shown | shown |
| Bluetooth audio, track names, controls | work | work |
| Cover art over Bluetooth | shown, "provided by Gracenote" | none |
| Android Auto | works | works |
| `jciBTMUSIC` from STARTING to STARTED | 0.4 to 0.7 s | 5.7 s |

- `jciBTMUSIC`, `jciUSBM`, `jciUSBMS` and `jciUSBMGR` kept the process they started with until the end of the test
  (over 8 minutes), so none of them crashed or was restarted.
- The undo ran 47 s (rehearsal, stick in) and 38 s (test, USB out) after the start, later than the 31 to 33 s expected.
  `sm.conf` had its old sha256 again.
- **Cover art over Bluetooth is what an owner loses.** Without the server the unit showed no art from the phone (one Android phone tried).
- Services that had the client library loaded: `devicemanager`, `jciCDRP`, `jciUSBMS`, `jciCARPLAY`, `jciBTMUSIC`, `jciVUI`.
- A USB album tag "A Night at the Opera" was shown as "A Night At The Opera" with Gracenote on and off. The stick had been
  read with Gracenote on just before, so this does not tell whether the unit kept the earlier result or changes the case itself.

**The builder item itself (January 2027, same car).** `gracenote_off` gave variant `3v`. In the two starts after it, with the
stick plugged in, the unit came up, read the stick and started the installer at 37 s and 41 s. The Meters update in between
worked too. The owner reports that it works; what each source showed was not written down.

Not covered: turning it on again in a car (the test put the file back by itself), longer use, wireless CarPlay, CD, voice
control, large music libraries, and whether wrong names from Gracenote are gone.

## Open

- Whether the other clients (`devicemanager`, `jciCDRP`, `jciCARPLAY`, `jciVUI`) handle an absent server cleanly in use.
- Speed: no gain was seen at boot (USB audio ready at 41 s, 39 to 46 s with Gracenote; Bluetooth audio about 5 s later). Memory
  and reading a large library were not measured.
- Whether track names and art then always come from the files, and whether cached Gracenote data in `/data` is still
  shown for tracks that were looked up before.
- A gentler alternative, if stopping the server causes trouble: raising the lookup confidence threshold in
  `gracenote_config.xml` so that no match is accepted. Not built.
