/* Link-time stand-in for the CMU's glibc 2.11 libdl.so.2 (GLIBC_2.4), never run.
 * SPDX-License-Identifier: GPL-3.0-or-later */
void *dlopen(const char *n, int f) { (void)n; (void)f; return 0; }
void *dlsym(void *h, const char *n) { (void)h; (void)n; return 0; }
