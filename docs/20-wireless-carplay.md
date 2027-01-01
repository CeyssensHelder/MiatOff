# 20 — Wireless CarPlay and the original USB hub (experimental)

**Status: experimental, tried in one car.** On 11-12-2026 both items ran on an EU MX-5 ND1 (74.00.324A, original hub
0424:2640, scheme 1): the five services loaded the library and got scheme 4, the unit's Wi-Fi access point came up and a
wireless CarPlay session started and showed on the screen. Long-term stability, many restarts and the cases listed at the
end are not tried yet.

Two plan items of the install stick, chosen in the PC builder under *CarPlay (experimental)*:

| Plan item | What it does | Needs |
|---|---|---|
| `wireless` | Turns on the unit's own wireless CarPlay: the iPhone is paired over Bluetooth, CarPlay then runs over the unit's Wi-Fi. | The retrofit USB hub, or `old_hub` |
| `old_hub` | Makes the unit treat the original USB hub (Desay MY14 or MY15, scheme 1 or 2) like the retrofit hub, so wireless CarPlay is offered. | `wireless` |

Neither changes a Mazda program or library. `wireless` edits two configuration files; `old_hub` adds one small library of
our own, loaded into five services.

## Why the original hub needs help

The unit asks the USB manager which hub is fitted (`USBMGR_USBGetHubScheme`, and the `USBMGR_USBHubScheme_enable`
signal). The answer is a number, which the USB manager works out from a fixed table of hub USB IDs (vendor, product,
device class and USB bus; not `bcdDevice`):

| Scheme | Name in the firmware | Hubs in the table |
|---|---|---|
| 1 | Desay MY14 | `0424:2640` on bus 2 (any other `0424` hub on bus 2 too) |
| 2 | Desay MY15 | `0424:4501` on bus 1 |
| 4 | Clarion MY15 | `0508:b000` or `0508:b001` on bus 2; `0424:4504`, `0508:b000` or `0508:b002` on bus 1 |

There is no scheme 3. The CarPlay, Bluetooth and HMI code offers wireless CarPlay only with scheme 4 (as read in the
firmware). The CarPlay retrofit hub is expected to be one of the scheme 4
hubs, but its USB IDs were not checked here. The MFi authentication chip is on the CMU board
(`/dev/i2css`), not in the hub, so the hub itself is not needed for wireless CarPlay: only its number.

`hub-shim/miatoff-hub.so` answers 4 where the USB manager says 1 or 2, and passes every other value through. It wraps
only those two functions of `libjciusbmgr_client.so`. All other calls, and everything the USB manager does with the
ports, are unchanged.

The PC check reads the hub from the check stick's USB list (`runtime/usb-devices.tsv`) with the same table, without the
"any other `0424` hub" row (the list has no device class). A hub that already reports 4 shows *Original USB hub* as
*Not needed*; a scheme 1 or 2 hub is named in the check report.

## What changes on the unit

`wireless` (one step, the unit restarts once):

- `/etc/devmgr_config_master.xml`: the two `@board@` values (`bWifiSupport`, `bOOBSupport`) become `TRUE`. The unit
  renders this file into `/tmp` at every boot; stock, `@board@` comes from the board type, which is "old hardware" on
  these units.
- `/jci/sm/sm.conf`: the service arguments the factory `sm_WCP.conf` uses for wireless CarPlay, on seven lines (`wcp` for
  jciMMUI, jciUSBMGR, jciCARPLAY, bds, jciBCA and blm_nms_svc; the WCP firewall for start_network), and jciUSBMGR waits
  for jciBLMSettings. The navigation, GPS, eMMC and Android Auto lines of `sm_WCP.conf` are left as they are: they belong
  to the newer hardware, not to wireless CarPlay.

On a unit that already runs `sm_WCP.conf` (factory wireless CarPlay) there is nothing to turn on, and the step is refused.
The PC check shows it as *Not needed*. The unit picks `sm_WCP.conf` at boot from two board pins
(`/jci/scripts/get_board_type.sh`), and the same test sets both `@board@` flags of the Device Manager to `TRUE`, so the
software side is on. That does not prove wireless CarPlay works in that car: the hub must still report scheme 4.

`old_hub` (one step, the unit restarts once):

- `/data_persist/miatoff/hub/miatoff-hub.so`: the library, copied from the stick and checked against `HUB_SHA256`. It
  is written as `.off` first and renamed into place last.
- the Service Manager config: an `LD_PRELOAD` line for jciMMUI, devicemanager, jciCARPLAY, bds and jciBCA.

Removal goes the other way round: `old_hub` first (the library is renamed off before anything else), then `wireless`.
Both give byte-exact stock files. The plan does that order by itself, and refuses `old_hub` without `wireless`.

## Safety

- Every file is pinned: the 192 variants of `sm.conf` (AA touch × boot trim × wireless none/`w`/`h`) in `SM_TABLE`, the
  128 of `sm_WCP.conf` in `SM_WCP_TABLE`, both states of the Device Manager master, the library, and
  `libjciusbmgr_client.so` (the library is only installed on the analysed build). An unknown file means "change
  nothing".
- The five services restart the unit when they crash (`reset_board="yes"`), so the library is written to never fail:
  no memory allocation, a fixed table of 16 callbacks per kind, and when that table is full the call is passed through
  unchanged (the unit then sees the real hub). It only follows pointers it handed out itself. It finds the real
  functions by name, because the services load the USB manager library privately (`RTLD_LOCAL`), where the usual
  `RTLD_NEXT` lookup does not reach it.
- A preload of a missing file is ignored by the loader, so every state between the steps still boots.
- **MIATOFF-RESTORE** renames the library off in one step, like the AA touch shim. The unit then boots with the real
  hub number.
- The library writes what it did to `/tmp/miatoff-hub.log` (at most 24 lines per process). `/tmp` is cleared at every
  boot; the check stick (1.6.0 and later) copies it to `runtime/miatoff-hub.log`.

## What the tests cover

- `hub-shim/tests/run.sh` (Docker, qemu-arm): the library on Debian's glibc and on the unit's own glibc 2.11.1 from the
  firmware, loaded the three ways the unit loads it (linked like bds, `dlopen` `RTLD_NOW` like a service, `RTLD_LAZY`
  like libjcibcacomm), against the unit's real `libjciusbmgr_client.so` and a fake with the same calling conventions:
  scheme mapping, pass-through, full tables, foreign and repeated answers, no USB manager library at all.
  `hub-shim/build.sh --check` rebuilds it byte for byte.
- The simulator (`aa-touch-stick/tests/test_aa_touch_stick.py`): both steps on and off, together with AA touch, the
  boot trim, the startup warning and the other tweaks; power loss at every write; refusals; the plan order;
  MIATOFF-RESTORE. The Python edits that build the pinned tables are written independently of the installer's awk.

Not covered, and only a car can tell:

- that the iPhone accepts wireless CarPlay set-up over Bluetooth with this unit (the earlier fork reached the CarPlay
  menu, then iAP authentication failed);
- that nothing else in the unit needs the retrofit hub when it sees scheme 4 (for example a wired iPhone on the original
  hub while wireless CarPlay is on);
- boot time and stability over many restarts.

The in-car acceptance list is in [aa-touch-stick/README.md](../aa-touch-stick/README.md#acceptance-docs12). The item
stays experimental until it is ticked.
