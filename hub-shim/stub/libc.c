/* Link-time stand-in for the CMU's glibc 2.11 libc.so.6: names and GLIBC_2.4 versions only, never run.
 * SPDX-License-Identifier: GPL-3.0-or-later */
int open(const char *p, int f, ...) { (void)p; (void)f; return -1; }
int read(int fd, void *b, unsigned int n) { (void)fd; (void)b; (void)n; return -1; }
int write(int fd, const void *b, unsigned int n) { (void)fd; (void)b; (void)n; return -1; }
int close(int fd) { (void)fd; return -1; }
int getpid(void) { return 0; }
void _exit(int s) { (void)s; for (;;) ; }
