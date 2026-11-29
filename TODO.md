# TODO

Features and fixes still to build. What is built is in the [README](README.md); what was tested for each release is
in [CHANGELOG.md](CHANGELOG.md). Every change to the unit stays surgical and hash-guarded (see
[AGENTS.md](AGENTS.md)).

## Features

- [ ] **Media controls in Meters.** Control the audio from the Meters pages without leaving them: what is playing, and
  play/pause and previous/next.
- [ ] **Day mode in the car app.** The designer already has one; the car draws the night styling only.
- [ ] **Car setup presets:** the JP-only 1.5 automatic and the 2024 update
  ([docs/18](docs/18-vehicle-presets.md); both are still open there: the 1.5 automatic's ratios are unsourced and the
  2024 update is not analysed).
- [ ] **Other Mazda cars in a real car.** The car setup offers them and the installer has no model check, but nobody has
  run **Check your car** on one yet. Collect a `SUMMARY.txt` from another model: if its stock files hash differently
  from our ND1, pin those hashes too (and their `SM_TABLE` variants) so the tweaks can run there.
- [ ] **One designer layout.** Give the Home designer the Meters designer's editing detail levels, project dialog and
  phone sheets (Tools / Properties) instead of panels below the canvas on narrow windows.
- [ ] **One look for the app's design pages.** *Design your Meters* and *Design your menu* get the same cards, the same
  list with Preview and the same wording for choosing what goes on the stick.
- [ ] **Stick doctor in the app.** Read `miatoff-aa-touch.log` and the state file from a returned stick and explain
  the result in plain words, as the check results already do.
- [ ] **Automatic laps.** The lap timer is tap-only; GPS in the collector is the missing piece.
- [ ] **Session log.** Save the maxima and lap times to the stick, or a CSV of the live data, to look at on the PC
  afterwards.
- [ ] **Peak hold and warning thresholds on custom pages**, for example coolant above 105 °C, as the Track page
  already does.
- [ ] **TPMS data.** Investigate whether the tyre pressures can be read and shown in Meters. Does the unit see them on
  the CAN bus or the MOST side, or does the car keep them to itself?
- [ ] **Fun car noises.** Investigate offering other sounds besides the shift tones: a Ferrari-style engine note, a UFO,
  and so on. First find out what the unit can play and how it mixes with music (same open question as the shift
  sound in the car, below).
- [ ] **More audio formats (FLAC and others).** Investigate replacing or extending the unit's GStreamer libraries,
  which are very old, so it can play more music formats such as FLAC. A community effort for a much older firmware
  exists but was abandoned years ago. Updating GStreamer outright is likely a big job; first see what the firmware
  ships and whether single plugins can be added safely. Related ideas from a user: SBC XQ Bluetooth audio, and
  distributing MiatOff as a firmware update package.
  Hash-guarded and rollback-safe like everything else ([AGENTS.md](AGENTS.md)).

## Documentation

- [ ] **Preview pictures of the premade Meters pages and Home menus.** The repo has app-window screenshots
  (`docs/images`) and design mockups for two themes (`meters/design`), but no preview of each ready-made meter set and
  menu. Render them from the Designer (or the dev preview) and show them in the README, so people can choose before
  building a stick.
- [ ] **Video of the shift sounds.** A short clip of the shift sounds playing in the car (or the sound test), for the
  README and the release page. The sound works in the car, but is not heard while the radio plays (see Parked), so
  record it with another source or none.

## Tests and CI

- [x] **Windows job.** `windows-tests` in `tests.yml` runs the stick writer, drive, stick flow and dump checker tests on
  `windows-latest` (not yet seen green on GitHub).
- [x] **All Playwright specs in CI.** `car-gear` and `shift-sound` join the car specs, and `designer-ci.config.mjs` runs
  `builder`, `editor`, `custom-pages`, `first-run` and `studio-ui`. Only `visual.spec.mjs` and the four shell PNGs of
  `studio-ui` stay local (Windows font renderings), as do the two viewport-overflow checks in `editor` and `studio-ui`
  (the platform's fonts decide; they pass on Windows, not on the Linux runner).

## Fixes

- [ ] **Consumption scale:** calibrate `Drv1AvlFuelE` against the car's own average consumption figure.
- [ ] **Android Auto taskbar at the bottom instead of the left.** A user reports that the Android Auto taskbar (clock,
  app shortcuts) moved from the left side to the bottom, also with *Quick controls* off
  ([article](https://tech.yahoo.com/phones/articles/move-android-auto-taskbar-side-210015325.html)); it may depend
  on a DPI setting ([Reddit thread](https://www.reddit.com/r/AndroidAuto/comments/1ojfhmg/icons_on_side/)). Find out
  whether it comes from a phone or Android Auto update or from the unit. Our AA touch edit only adds the
  `<touch_screen>` block to `aap_system_attributes*.xml`, so compare with a stock unit. If the display size or density
  in those XMLs decides it, that could become a hash-guarded tweak with a stock backup.

## Parked

Not worked on for now. Each says why, and what would bring it back.

- [ ] **Shift sound on the radio.** The shift sound works in the car, but not while the radio plays: making it audible
  over FM needs severe work. A poll in the project's Discussions asks whether anybody wants this; build it only if
  there is interest ([meters/README.md](meters/README.md), [docs/13](docs/13-gauges.md#sound-on-the-unit)).
- [ ] **Start on Bluetooth instead of FM.** A tweak (Install/Remove, stock backup) so the unit plays Bluetooth audio at
  power-on instead of falling back to FM (user request, ND2). Parked because the issue could not be replicated on our
  car. If it comes back: run the [audio research stick](audio-research-stick/README.txt) in the car and find where v74
  picks the start source; background in [docs/14](docs/14-bluetooth-startup.md).
