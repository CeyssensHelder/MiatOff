# 05 — UI tweaks: disclaimer & page delay

These are **not** boot services but timing values in the HMI (the Opera/JS UI). They come from the **MZD-AIO** lineage.
They work on 74.00.324 according to forum reports; note that AIO itself sometimes breaks wireless CarPlay (see [docs/07](07-risks.md)).

## No More Disclaimer
- Removes the warning screen at startup, **or** shortens its display from **3.5 s → 0.5 s** (that 0.5 s variant was
  later removed from AIO; "remove completely" remained).
- The disclaimer timer is in the **HMI JS**; the community names **`systemApp.js`** (forum report, still to be verified on the
  EU build).
- AIO keeps originals as **`.org` backups on the resources partition**.
- ⚠️ A Mazda service bulletin describes a bug where the system can **reboot during the disclaimer screen** →
  disclaimer edits can affect boot stability; test with a full power-down.

### On this unit (74.00.324, dumps 001 and 003, 28-10-2026)
- File: **`/jci/gui/apps/system/js/systemApp.js`** (142,069 bytes, sha256 `23106b04…a022ca8e1`, LF, unchanged
  between dumps 001 and 003). `Common.js` (TouchTune) is not involved.
- How it works: the `"Disclaimer"` context block (l. 318) shows the text `DisclaimerText` with one button (`Global.Yes`).
  `_displayedDisclaimer` (l. 2476) starts a timer of **3500 ms**; when it ends `_disclaimerTimedout` itself sends
  `Timeout` to the MMUI, which closes the screen. That 3500 appears exactly **2 times** in the file
  (`this._disclaimerTime.remaining = 3500;`, l. 2483 and 2525).
- MZD-AIO did it in two steps ([Trevelopment/MZD-AIO](https://github.com/Trevelopment/MZD-AIO),
  `app/files/tweaks/02_disclaimer-i.txt` + `config/audio_order_AND_no_More_Disclaimer/`):
  1. first the timer **3500 → 500 ms** (the same two lines);
  2. later replacing the whole context block with an empty logo screen (`NoCtrlTmplt`) that immediately sends `Global.Yes`
     and `NotifyDisclaimerEnd`. For this AIO replaced the **entire** `systemApp.js` per firmware (tested up to v70;
     for v74 it itself asks "INSTALL AT YOUR OWN RISK").
- **Built (28-10-2026):** the full removal (AIO step 2) as a fixed edit of our own v74 file in
  the [AA-touch stick](../aa-touch-stick/README.md) (menu EXTRA →
  WARNING), with the original 3.5 s timer as a safety net. Modified file: sha256 `65bb9d50…5ada53`, valid
  JavaScript (`node --check`). Not yet tested in the car.

## Reversing-camera safety text
- 29 images `/jci/nativegui/images/SafetyText_<country>_<language>.png` (including `SafetyText_NL_Dutch.png`, 6,967 bytes);
  all 29 exist on this unit. MZD-AIO (`03_warning-i.txt`) replaces them with empty PNGs of 3,031 bytes.
- Only useful with a reversing camera.
- **Built (04-11-2026):** dump 1.4.0 copies and hashes them. A second EU ND1 has **46** SafetyText images (45 are
  800×50, `SafetyText_UK_Ukrainian.png` is 801×50; the blank is 800×50 and fully transparent, so that one pixel does not show); MZD-AIO only covers 29. All 46 are pinned in
  `SAFETY_TABLE` and replaced with MZD-AIO's blank (see the AA-touch stick README). Not yet tested in the car.

## Shorter Delay Mod (page delay)
- Shortens the wait on **page changes with the Commander knob** from **1.5 s → 0.3 s**.
- Split off from the "Improved List Loop" tweak (list wrapping).
- Also a UI timing value in the HMI (exact file/line still to be verified).

### Shorter delay: what MZD-AIO actually changes
`07_shorterdelay-i.txt` edits `/jci/gui/common/controls/List2/js/List2Ctrl.js`, not a page transition: the four
`autoscrollTier*` properties (1500/5000/500/1000 ms → 150/300/200/300). They time the auto-scroll while the
Commander is held tilted in a list. On 74.00.324 the four lines are byte-identical to AIO's patterns (one each);
**built (04-11-2026)** as a fixed edit with pinned stock/patched hashes. Not yet tested in the car.

## Parking sensor graphics
MZD-AIO's `04_sensor-i.txt` copies its own `HorizontalSensors/`, `VerticalSensors/` and `MiniView/` images over the
stock ones. Compared with a 1.4.0 dump of 74.00.324: the unit has 36/37/37 images there, MZD-AIO 23/24/24.
MZD-AIO's 20 `HorizontalSensors` arc images are much smaller than the v74 ones (e.g. 147×173 vs 214×291), so they
were made for an older layout; 7 of its images are identical to stock. **Built (04-11-2026)** with the 44 that fit
(20 `VerticalSensors`, 24 `MiniView`; `SENSOR_TABLE`). Which view the MX-5 uses is not known yet; not tested in the car.

## Status bar date
Issue [#57](https://github.com/CeyssensHelder/MiatOff/issues/57) asked for the day and month next to the status-bar
clock, as MZD-AIO offered.

### On this unit (74.00.324, dumps 001 and 003, read with the owner's permission for this feature only)
- The status bar is `StatusBarCtrl` (`/jci/gui/common/controls/StatusBar/js/StatusBarCtrl.js`, sha256
  `bd9e4e3d…22873a7`, the same in both dumps), made once by `Common.addControls` and refreshed (`_refresh`) on a
  language change. The clock is one `div.StatusBarCtrlClock`: `right: 12px`, `top: 1px`, 114 × 62 px, 40 px
  Tipperary Semibold, right-aligned (`StatusBarCtrl.css`, sha256 `97466fd1…e6e8a91`). The status icons sit left of
  it in two 29 px rows ending at x = 685, the screen title runs from x = 117 to 537.
- MMUI sends the time through `Common.updateSbClock(ms)` → `statusBar.updateClock(ms)`, which writes `HH:MM`
  (or `h:MM` in 12-hour mode, without AM/PM) as the clock's text. Until the first message an internal one-minute
  timer (`_updateClock`, from `new Date()`) does the same. In the Android Auto and CarPlay contexts both write an
  empty clock.
- **Built (14-12-2026):** a userscript (`meters/js/miatoff-statusbar-date.js`, installed with Meters) wraps
  `updateClock` and `_updateClock` when the control registers. After Mazda's code wrote the time, it shows that time
  at 34 px with the date at 20 px below it, both inside the 114 × 62 clock box, so nothing else on the bar moves.
  The date is taken from the same time value. No Mazda file is changed; without the userscript the bar is stock.
  Tested in Chromium: `statusdate-car.spec.mjs` uses a stand-in status bar and never reads a dump; before the first
  commit the same checks also passed once against the real `StatusBarCtrl.js` and CSS. Tried once in our car (30-12-2026,
  format `Mo 30/11`): it showed correctly on Home and on FM Radio.

## Related small tweaks (from AIO and similar tools)
- Camera warning text removed
- List wrapping / menu loops ("Improved List Loop")
- Backgrounds / colour schemes / status bar

## Status
| Known | Still to determine |
|---|---|
| Disclaimer: 3.5→0.5 s or removed completely; `.org` backups on resources | Exact JS file + line/regex on the EU build |
| Page delay: 1.5→0.3 s | Exact JS/CSS location |
| In the HMI JS (presumably `systemApp.js` for the disclaimer) | Confirm on our firmware |

> AIO's resource files with the exact edits are DMCA-blocked via GitHub (HTTP 451). The exact regex therefore has to
> come from the actual firmware files, not from the (blocked) AIO repo.
