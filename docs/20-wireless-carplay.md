# 20 — Wireless CarPlay (experimental)

**Status: experimental, tried in one car.** On 11-12-2026 it ran on an EU MX-5 ND1 (74.00.324A): the unit's Wi-Fi
access point came up and a wireless CarPlay session started and showed on the screen. That car still has the original
USB hub, so it also needed a separate helper that is not part of this item (see *Which hub* below). Long-term stability,
many restarts and the cases listed at the end are not tried yet.

One plan item of the install stick, chosen in the PC builder under *CarPlay (experimental)*:

| Plan item | What it does | Needs |
|---|---|---|
| `wireless` | Turns on the unit's own wireless CarPlay: the iPhone is paired over Bluetooth, CarPlay then runs over the unit's Wi-Fi. | The retrofit USB hub |

It does not change any Mazda program or library: it edits two configuration files.

## Which hub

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
(`/dev/i2css`), not in the hub, so the hub itself is not needed for wireless CarPlay: only its number. With the original
hub this item alone is not enough; the unit keeps wireless CarPlay off.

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

Removal goes the other way round (sm.conf first, then the Device Manager master) and gives byte-exact stock files.

## Safety

- Every file is pinned: the 128 variants of `sm.conf` (AA touch × boot trim × wireless on/off) in `SM_TABLE`, the 64 of
  `sm_WCP.conf` in `SM_WCP_TABLE` (unchanged), and both states of the Device Manager master. An unknown file means
  "change nothing".
- Either file alone is a unit that boots as before: each edit is a factory value of the wireless CarPlay board.
- AA touch and the boot trim keep wireless CarPlay as it is, and the other way round.

## What the tests cover

- The simulator (`aa-touch-stick/tests/test_aa_touch_stick.py`): the step on and off, together with AA touch, the
  boot trim, the startup warning and the other tweaks; power loss at every write; refusals; a unit that runs
  `sm_WCP.conf`; the plan. The Python edits that build the pinned tables are written independently of the installer's awk.

Not covered, and only a car can tell:

- a car with the retrofit hub (the car that tried it has the original hub);
- boot time and stability over many restarts.

The in-car acceptance list is in [aa-touch-stick/README.md](../aa-touch-stick/README.md#acceptance-docs12). The item
stays experimental until it is ticked.
