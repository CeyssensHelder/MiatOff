# hub-shim: the original-USB-hub library

`miatoff-hub.so` makes the head unit treat the original USB hub (scheme 1 or 2) like the retrofit hub (scheme 4), so
its own wireless CarPlay is offered. It is the `old_hub` item of the install stick; see
[docs/20-wireless-carplay.md](../docs/20-wireless-carplay.md). Experimental: tried in one car.

    sh hub-shim/build.sh            build miatoff-hub.so in Docker (Debian arm-linux-gnueabi, armel softfp)
    sh hub-shim/build.sh --check    rebuild and compare byte for byte with the committed miatoff-hub.so

After a change to `miatoff-hub.c`, rebuild and put the new sha256 into `HUB_SHA256` in
`aa-touch-stick/stick/aa-touch.sh`; the stick builder refuses a library that does not match.

The build links against stub `libc.so.6` and `libdl.so.2` (`stub/`) that only declare the GLIBC_2.4 symbols the unit's
glibc 2.11.1 has, so the library cannot pick up a newer symbol. `build.sh` checks the result: exactly two exports,
eight imports, all GLIBC_2.4, no initialiser, no text relocations.

## Tests

    docker run --rm -v "$PWD/hub-shim:/src" -v <unit rootfs>:/cmu:ro -w /src miatoff-hub-build:1 sh tests/run.sh /cmu

`<unit rootfs>` is an extracted 74.00.324 firmware root (not part of this repository). Without it, `tests/run.sh`
runs on Debian's glibc only. The tests run the library under qemu-arm, loaded as the unit loads it (linked, `dlopen`
with `RTLD_NOW` and `RTLD_LAZY`), with a fake USB manager library (`tests/fake-usbmgr.c`) and, with the rootfs, the
unit's real one.

SPDX-License-Identifier: GPL-3.0-or-later
