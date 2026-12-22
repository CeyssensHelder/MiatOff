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

## Open

- Whether `jciUSBM`, `jciBTMUSIC` and the GUI handle an absent server cleanly (the binaries were not examined).
- Whether track names and art then always come from the files, and whether cached Gracenote data in `/data` is still
  shown for tracks that were looked up before.
- A gentler alternative, if stopping the server causes trouble: raising the lookup confidence threshold in
  `gracenote_config.xml` so that no match is accepted. Not built.
