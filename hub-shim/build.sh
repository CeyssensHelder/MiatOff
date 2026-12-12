#!/bin/sh
# Builds hub-shim/miatoff-hub.so and checks it can load on the CMU (glibc 2.11).
#
#   sh hub-shim/build.sh            build in Docker (image from hub-shim/Dockerfile), write hub-shim/miatoff-hub.so
#   sh hub-shim/build.sh --check    build to a temporary file and compare it with the committed one
#
# The library links against stand-ins of libc.so.6 and libdl.so.2 that carry the GLIBC_2.4
# versions of the CMU's glibc, so it asks for nothing newer. It has no constructor, no data
# relocation (DT_RELCOUNT 0) and no BIND_NOW. Update HUB_SHA256 in aa-touch-stick/stick/aa-touch.sh
# when the file changes.
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
HERE=$(CDPATH='' cd "$(dirname "$0")" && pwd)
IMAGE=${MO_HUB_IMAGE:-miatoff-hub-build:1}
if [ "${1:-}" != --inside ]; then
    command -v docker >/dev/null || { echo "docker is needed" >&2; exit 1; }
    docker image inspect "$IMAGE" >/dev/null 2>&1 || docker build -q -t "$IMAGE" "$HERE" >/dev/null
    out=miatoff-hub.so
    [ "${1:-}" = --check ] && out=.check.so
    docker run --rm -v "$HERE:/src" -w /src "$IMAGE" sh /src/build.sh --inside "$out"
    if [ "${1:-}" = --check ]; then
        if cmp -s "$HERE/.check.so" "$HERE/miatoff-hub.so"; then echo "miatoff-hub.so: reproduced byte for byte"; rm -f "$HERE/.check.so"; exit 0; fi
        echo "miatoff-hub.so differs from a fresh build" >&2; rm -f "$HERE/.check.so"; exit 1
    fi
    exit 0
fi
OUT=$2
T=$(mktemp -d)
CC=arm-linux-gnueabi-gcc
ARCH="-marm -march=armv7-a -mfloat-abi=softfp"
"$CC" $ARCH -shared -nostdlib -fPIC -Wl,--version-script=stub/libc.map -Wl,-soname,libc.so.6 -o "$T/libc.so.6" stub/libc.c
"$CC" $ARCH -shared -nostdlib -fPIC -Wl,--version-script=stub/libdl.map -Wl,-soname,libdl.so.2 -o "$T/libdl.so.2" stub/libdl.c
"$CC" $ARCH -std=gnu99 -Os -fPIC -fvisibility=hidden -ffreestanding -fno-builtin -fno-stack-protector \
    -funwind-tables -fno-ident -ffile-prefix-map=/src/= -Wall -Wextra -Werror -c miatoff-hub.c -o "$T/miatoff-hub.o"
"$CC" $ARCH -shared -nostdlib -o "$T/miatoff-hub.so" "$T/miatoff-hub.o" "$T/libdl.so.2" "$T/libc.so.6" \
    -Wl,-soname,miatoff-hub.so -Wl,--build-id=none -Wl,--hash-style=both -Wl,-z,noexecstack -Wl,-z,lazy -s
R="arm-linux-gnueabi-readelf -W"
fail() { echo "check failed: $*" >&2; $R -drV --dyn-syms "$T/miatoff-hub.so" >&2; exit 1; }
$R -d "$T/miatoff-hub.so" | grep -q 'TEXTREL\|BIND_NOW\|FLAGS_1.*NOW\|INIT_ARRAY\|(INIT)' && fail "TEXTREL, BIND_NOW or an initialiser"
$R -r "$T/miatoff-hub.so" | grep -q R_ARM_RELATIVE && fail "relocations of its own data"
[ "$($R -d "$T/miatoff-hub.so" | awk '/NEEDED/ { print $NF }' | tr '\n' ' ')" = "[libdl.so.2] [libc.so.6] " ] || fail "NEEDED"
[ "$($R -V "$T/miatoff-hub.so" | awk '/Name: GLIBC/ { print $3 }' | sort -u | tr '\n' ' ')" = "GLIBC_2.4 " ] || fail "symbol versions"
[ "$($R --dyn-syms "$T/miatoff-hub.so" | awk '$7 != "UND" && $5 == "GLOBAL" { print $8 }' | sort | tr '\n' ' ')" = \
    "USBMGR_USBGetHubScheme USBMGR_USBHubScheme_enable " ] || fail "exports"
# Imports: glibc only. __aeabi_unwind_cpp_pr0 is the unwind-table marker of -funwind-tables (no relocation uses it).
[ "$($R --dyn-syms "$T/miatoff-hub.so" | awk '$7 == "UND" && $8 != "" { sub(/@.*/, "", $8); print $8 }' | sort | tr '\n' ' ')" = \
    "__aeabi_unwind_cpp_pr0 close dlopen dlsym getpid open read write " ] || fail "imports"
$R -r "$T/miatoff-hub.so" | awk '/R_ARM_/ && $3 != "R_ARM_JUMP_SLOT" { bad = 1 } END { exit bad }' || fail "relocations other than PLT slots"
cp "$T/miatoff-hub.so" "/src/$OUT"
rm -rf "$T"
sha256sum "/src/$OUT"
