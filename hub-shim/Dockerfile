# Build image for miatoff-hub.so: Debian 12 with GCC 12 for ARM EABI (armel).
# SPDX-License-Identifier: GPL-3.0-or-later
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends gcc-arm-linux-gnueabi binutils-arm-linux-gnueabi libc6-dev-armel-cross qemu-user \
    && rm -rf /var/lib/apt/lists/*
