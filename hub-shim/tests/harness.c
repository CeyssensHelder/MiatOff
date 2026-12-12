/* Preloaded after miatoff-hub.so; runs at load, before the host program's main, and exits.
 *   -DLINKED          libsvc.so is linked in, like bds links libjciusbmgr_client.so
 *   -DOPEN_FLAGS=2    libsvc.so is opened with dlopen(RTLD_NOW), like the service launcher
 *                     loads a jci_service; 1 (RTLD_LAZY) is how devicemanager loads libjcibcacomm.so
 *   -DMISSING         no USB manager library at all: both calls must fail (-1), not loop
 * SPDX-License-Identifier: GPL-3.0-or-later */
void *dlopen(const char *, int);
void *dlsym(void *, const char *);
int write(int, const void *, unsigned int);
void _exit(int);
static void say(const char *s) { unsigned int n = 0; while (s[n]) n++; write(1, s, n); }

#if defined(LINKED)
int run_tests(void);
#endif

__attribute__((constructor)) static void run(void)
{
#if defined(LINKED)
    _exit(run_tests() ? 1 : 0);
#elif defined(OPEN_FLAGS)
    void *svc = dlopen("libsvc.so", OPEN_FLAGS);
    int (*fn)(void) = svc ? (int (*)(void))dlsym(svc, "run_tests") : 0;
    if (!fn) { say("FAIL libsvc.so not loaded\n"); _exit(1); }
    _exit(fn() ? 1 : 0);
#elif defined(MISSING)
    int (*get)(void *, void *, void *) = (int (*)(void *, void *, void *))dlsym(0, "USBMGR_USBGetHubScheme");
    int (*en)(void *, int, void *, void *) = (int (*)(void *, int, void *, void *))dlsym(0, "USBMGR_USBHubScheme_enable");
    int ok = get && en && get(0, (void *)1, 0) == -1 && en(0, 1, (void *)1, 0) == -1 && en(0, 0, 0, 0) == -1;
    say(ok ? "PASS 1/1\n" : "FAIL calls without a USB manager library\n");
    _exit(ok ? 0 : 1);
#endif
}
