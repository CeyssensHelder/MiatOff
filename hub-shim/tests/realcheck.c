/* With the car's own libjciusbmgr_client.so (no soname) and glibc 2.11: a service opened with
 * dlopen, as the service launcher does, links it; the library must then be found by the name
 * miatoff-hub.so asks for (RTLD_NOLOAD), and be the file the service uses. Nothing is called.
 * Preloaded after miatoff-hub.so; prints PASS or FAIL and exits.
 * SPDX-License-Identifier: GPL-3.0-or-later */
void *dlopen(const char *, int);
void *dlsym(void *, const char *);
int write(int, const void *, unsigned int);
void _exit(int);
static void say(const char *s) { unsigned int n = 0; while (s[n]) n++; write(1, s, n); }

__attribute__((constructor)) static void run(void)
{
    void *svc = dlopen("libsvcreal.so", 2);                       /* RTLD_NOW, RTLD_LOCAL */
    void *by_name = dlopen("libjciusbmgr_client.so", 1 | 4);       /* what the library asks for */
    void *by_path = dlopen("/jci/lib/libjciusbmgr_client.so", 1 | 4);
    void *real = by_path ? dlsym(by_path, "USBMGR_USBGetHubScheme") : 0;
    void *found = by_name ? dlsym(by_name, "USBMGR_USBGetHubScheme") : 0;
    void *ours = dlsym(0, "USBMGR_USBGetHubScheme");
    void *next = dlsym((void *)-1L, "USBMGR_USBGetHubScheme");
    int ok = svc && real && found == real && ours && ours != real;
    say(ok ? "PASS 1/1" : "FAIL the real library is not found by name");
    say(next ? " (RTLD_NEXT finds it too)\n" : " (RTLD_NEXT alone would not find it)\n");
    _exit(ok ? 0 : 1);
}
