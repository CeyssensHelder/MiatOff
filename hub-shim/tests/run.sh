#!/bin/sh
# Inside the build image: builds the test stand-ins and runs the checks on each glibc.
#   sh tests/run.sh [/cmu]      /cmu = an extracted CMU rootfs (glibc 2.11), optional
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")/.."
T=$(mktemp -d)
mkdir "$T/link" "$T/missing"            # link: stand-ins for linking only, never on the library path
CC=arm-linux-gnueabi-gcc
ARCH="-marm -march=armv7-a -mfloat-abi=softfp"
SO="$ARCH -O1 -shared -nostdlib -fPIC -fno-builtin -fno-stack-protector"
"$CC" $ARCH -shared -nostdlib -fPIC -Wl,--version-script=stub/libc.map -Wl,-soname,libc.so.6 -o "$T/link/libc.so.6" stub/libc.c
"$CC" $ARCH -shared -nostdlib -fPIC -Wl,--version-script=stub/libdl.map -Wl,-soname,libdl.so.2 -o "$T/link/libdl.so.2" stub/libdl.c
"$CC" $SO -o "$T/libjciusbmgr_client.so" tests/fake-usbmgr.c                  # no soname, like the real one
"$CC" $SO -Wl,-soname,libsvc.so -o "$T/libsvc.so" tests/service.c "$T/libjciusbmgr_client.so" "$T/link/libc.so.6"
"$CC" $SO -DLINKED -o "$T/h-linked.so" tests/harness.c "$T/libsvc.so" "$T/link/libc.so.6"
"$CC" $SO -DOPEN_FLAGS=2 -o "$T/h-now.so" tests/harness.c "$T/link/libdl.so.2" "$T/link/libc.so.6"
"$CC" $SO -DOPEN_FLAGS=1 -o "$T/h-lazy.so" tests/harness.c "$T/link/libdl.so.2" "$T/link/libc.so.6"
"$CC" $SO -DMISSING -o "$T/missing/h-missing.so" tests/harness.c "$T/link/libdl.so.2" "$T/link/libc.so.6"
"$CC" $ARCH -O1 -o "$T/host" tests/host.c
cp miatoff-hub.so "$T/"
rm -f /tmp/miatoff-hub.log
status=0
# run <label> <sysroot> <program> <harness>: the harness ends the process; the host program must never run.
run() {
    printf '%-44s ' "$1"
    qemu-arm -L "$2" -E LD_LIBRARY_PATH="$T" -E LD_PRELOAD="$T/miatoff-hub.so $4" "$3" || { echo "(exit $?)"; status=1; }
}
for case in "linked like bds:$T/h-linked.so" "dlopen RTLD_NOW like a jci_service:$T/h-now.so" \
            "dlopen RTLD_LAZY like libjcibcacomm.so:$T/h-lazy.so"; do
    run "Debian glibc, ${case%%:*}" /usr/arm-linux-gnueabi "$T/host" "${case#*:}"
    [ -z "${1:-}" ] || run "CMU glibc, ${case%%:*}" "$1" "$1/bin/true" "${case#*:}"
done
printf '%-44s ' "Debian glibc, no USB manager library"
qemu-arm -L /usr/arm-linux-gnueabi -E LD_LIBRARY_PATH="$T/missing" -E LD_PRELOAD="$T/miatoff-hub.so $T/missing/h-missing.so" "$T/host" || status=1
if [ -n "${1:-}" ]; then
    printf '%-44s ' "CMU glibc, no USB manager library"
    qemu-arm -L "$1" -E LD_LIBRARY_PATH="$T/missing" -E LD_PRELOAD="$T/miatoff-hub.so $T/missing/h-missing.so" "$1/bin/true" || status=1
    printf '%-44s ' "CMU glibc, the car's USB manager library"
    mkdir "$T/real"
    "$CC" $SO -Wl,--allow-shlib-undefined -o "$T/real/libsvcreal.so" tests/svcreal.c -L"$1/jci/lib" -ljciusbmgr_client
    "$CC" $SO -o "$T/real/h-real.so" tests/realcheck.c "$T/link/libdl.so.2" "$T/link/libc.so.6"
    qemu-arm -L "$1" -E LD_LIBRARY_PATH="$T/real:/jci/lib:/usr/lib" -E LD_PRELOAD="$T/miatoff-hub.so $T/real/h-real.so" "$1/bin/true" || status=1
    printf '%-44s ' "CMU glibc, the library alone in busybox"
    out=$(qemu-arm -L "$1" -E LD_PRELOAD="$T/miatoff-hub.so" "$1/bin/busybox" echo loaded 2>&1) || status=1
    if [ "$out" = loaded ]; then echo "PASS 1/1"; else echo "FAIL: $out"; status=1; fi
fi
echo "== /tmp/miatoff-hub.log (first lines)"
head -3 /tmp/miatoff-hub.log
[ "$(wc -l < /tmp/miatoff-hub.log)" -ge 24 ] || { echo "log too short"; status=1; }
rm -rf "$T"
[ $status = 0 ] && echo "ALL PASS" || echo "FAILURES"
exit $status
