/*
 * miatoff-hub.so: the wireless CarPlay services see the retrofit USB hub.
 *
 * MiatOff "Original USB hub" tweak (docs/20-wireless-carplay.md). On a CMU with
 * the original Desay hub (0424:2640) the USB manager reports hub scheme 1 or 2.
 * Five services keep wireless CarPlay off unless the scheme is 4 (the retrofit
 * hub), although wireless CarPlay never goes over USB:
 *   jciBCA        svcjcibca.so          a WCP connection needs gs_hubScheme == 4
 *   jciCARPLAY    blmjcicarplay.so      CarPlay availability
 *   bds           /jci/bds/bds          WCP_SUPPORT_USBHUB
 *   devicemanager libjcibcacomm.so      Bluetooth iAP declared "for WCP" (0x80) only
 *                                       with scheme 4, WCP connection state ignored
 *   jciMMUI       libjciuiasystem.so    UIA_SYSTEM_IsWCPBoard needs scheme 4
 * They all read the scheme through the two calls of libjciusbmgr_client.so
 * below. Preloaded (LD_PRELOAD in sm.conf) into those five services only, this
 * library passes both calls on and shows scheme 1 or 2 as 4 in the answer.
 * Every other value, and every other process, is left as it is: the USB manager
 * itself, the USB fault monitor and Android Auto keep the real scheme.
 *
 * Signatures, from the disassembly of libjciusbmgr_client.so (74.00.324):
 *   int USBMGR_USBGetHubScheme(Dbus_conn_s *, cb, void *user)
 *       cb(Dbus_conn_s *, UsbMgrHubScheme_e scheme, UsbMgrResult_e result, void *user),
 *       called once, later; a non-zero return means it is never called.
 *   int USBMGR_USBHubScheme_enable(Dbus_conn_s *, true_false_t on, cb, void *user)
 *       cb(Dbus_conn_s *, UsbMgrHubScheme_e scheme, void *user), for every signal.
 *       One subscription per connection; on != 1 removes it (cb and user unused).
 *
 * Finding the real calls: four of the five are jci_service services, which the
 * service launcher loads with dlopen (RTLD_LOCAL), so libjciusbmgr_client.so is
 * not in the global scope that dlsym(RTLD_NEXT) searches. The library is asked
 * for by name (RTLD_NOLOAD: never loaded by us); RTLD_NEXT is the fallback, and
 * is enough for bds, which links it at startup.
 *
 * The five services have reset_board="yes", so a crash here would restart the
 * unit. The library therefore never follows a pointer it did not hand out: the
 * user pointer of each forwarded call is one of its own fixed slots, and an
 * answer that comes back with anything else is dropped (and noted), never read.
 * No memory is allocated; with every slot in use a call is passed on unchanged.
 * If the real function cannot be found the call fails as an unavailable USB
 * manager does (-1).
 *
 * Built for glibc 2.11 (ARM EABI, GLIBC_2.4 symbols only): no libc headers, no
 * constructor, no relocation of its own data (see build.sh), nothing runs before
 * the first call. Each process notes its first calls in /tmp/miatoff-hub.log (RAM).
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

#define EXPORT __attribute__((visibility("default")))
#define RTLD_LAZY 0x0001
#define RTLD_NOLOAD 0x0004
#define RTLD_NEXT ((void *)-1L)
#define USBMGR_LIB "libjciusbmgr_client.so"   /* its DT_NEEDED name; the library has no soname */
#define O_WRONLY 01
#define O_CREAT 0100
#define O_APPEND 02000

typedef struct Dbus_conn_s Dbus_conn;
typedef void (*get_cb_t)(Dbus_conn *, int scheme, int result, void *user);
typedef void (*sig_cb_t)(Dbus_conn *, int scheme, void *user);
typedef int (*get_fn_t)(Dbus_conn *, get_cb_t, void *);
typedef int (*enable_fn_t)(Dbus_conn *, int, sig_cb_t, void *);

void *dlopen(const char *name, int flags);
void *dlsym(void *handle, const char *name);
int open(const char *path, int flags, ...);
int read(int fd, void *buf, unsigned int n);
int write(int fd, const void *buf, unsigned int n);
int close(int fd);
int getpid(void);

enum { HUB_DESAY_MY14 = 1, HUB_DESAY_MY15 = 2, HUB_RETROFIT = 4 };
enum { GET_SLOTS = 16, SIG_SLOTS = 16, NOTE_MAX = 24 };

struct get_slot { int busy; get_cb_t cb; void *user; };     /* one unanswered USBMGR_USBGetHubScheme */
struct sig_slot { sig_cb_t cb; void *user; };               /* one (cb, user) subscription, never freed */

static void *real_get;
static void *real_enable;
static struct get_slot get_slots[GET_SLOTS];
static struct sig_slot sig_slots[SIG_SLOTS];
static int sig_lock;
static int notes;

static int hub_seen(int scheme)
{
    return (scheme == HUB_DESAY_MY14 || scheme == HUB_DESAY_MY15) ? HUB_RETROFIT : scheme;
}

static int hub_get(Dbus_conn *, get_cb_t, void *);
static int hub_enable(Dbus_conn *, int, sig_cb_t, void *);

/* The real call, or 0. Never our own (a second copy of this library would loop). */
static void *real(void **slot, const char *name)
{
    void *p = __atomic_load_n(slot, __ATOMIC_ACQUIRE), *lib;
    if (!p) {
        lib = dlopen(USBMGR_LIB, RTLD_LAZY | RTLD_NOLOAD);
        if (lib)
            p = dlsym(lib, name);
        if (!p)
            p = dlsym(RTLD_NEXT, name);
        if (p == (void *)hub_get || p == (void *)hub_enable)
            p = 0;
        __atomic_store_n(slot, p, __ATOMIC_RELEASE);
    }
    return p;
}

static int put_str(char *buf, int n, int max, const char *s)
{
    while (*s && n < max)
        buf[n++] = *s++;
    return n;
}

static int put_int(char *buf, int n, int max, int v)
{
    char d[12];
    int i = 0;
    unsigned int u = v < 0 ? 0u - (unsigned int)v : (unsigned int)v;
    if (v < 0 && n < max)
        buf[n++] = '-';
    do {                                /* u / 10 without a libgcc division helper */
        unsigned int q = (unsigned int)(((unsigned long long)u * 0xCCCCCCCDull) >> 35);
        d[i++] = (char)('0' + (u - q * 10u));
        u = q;
    } while (u && i < 12);
    while (i && n < max)
        buf[n++] = d[--i];
    return n;
}

/* One line per event, at most NOTE_MAX per process:
 * "miatoff-hub pid 123 get 1->4 result 1 cmd /jci/sm/sm_svclauncher ...". */
static void note(const char *what, int from, int to, int result)
{
    char buf[240];
    int n = 0, fd, got, i;
    if (__atomic_fetch_add(&notes, 1, __ATOMIC_RELAXED) >= NOTE_MAX)
        return;
    n = put_str(buf, n, 120, "miatoff-hub pid ");
    n = put_int(buf, n, 120, getpid());
    n = put_str(buf, n, 120, " ");
    n = put_str(buf, n, 120, what);
    n = put_str(buf, n, 120, " ");
    n = put_int(buf, n, 120, from);
    n = put_str(buf, n, 120, "->");
    n = put_int(buf, n, 120, to);
    if (result != -999) {
        n = put_str(buf, n, 120, " result ");
        n = put_int(buf, n, 120, result);
    }
    n = put_str(buf, n, 120, " cmd ");
    fd = open("/proc/self/cmdline", 0);
    if (fd >= 0) {
        got = read(fd, buf + n, 110);
        close(fd);
        for (i = 0; i < got; i++)
            if (buf[n + i] == '\0' || buf[n + i] == '\n')
                buf[n + i] = ' ';
        if (got > 0)
            n += got;
    }
    buf[n++] = '\n';
    fd = open("/tmp/miatoff-hub.log", O_WRONLY | O_CREAT | O_APPEND, 0666);
    if (fd >= 0) {
        write(fd, buf, (unsigned int)n);
        close(fd);
    }
}

/* The slot p points at, or -1: only the address is compared, nothing is read through p. */
static int slot_index(const void *p, const void *base, unsigned int size, int count)
{
    unsigned long off = (unsigned long)p - (unsigned long)base;
    int i;
    for (i = 0; i < count; i++)
        if (off == (unsigned long)i * size)
            return i;
    return -1;
}

static void get_done(Dbus_conn *conn, int scheme, int result, void *p)
{
    int i = slot_index(p, get_slots, sizeof get_slots[0], GET_SLOTS), seen;
    get_cb_t cb;
    void *user;
    if (i < 0 || !__atomic_load_n(&get_slots[i].busy, __ATOMIC_ACQUIRE)) {
        note("get answer dropped (not ours)", scheme, scheme, result);
        return;
    }
    cb = get_slots[i].cb;
    user = get_slots[i].user;
    __atomic_store_n(&get_slots[i].busy, 0, __ATOMIC_RELEASE);
    seen = hub_seen(scheme);
    note("get", scheme, seen, result);
    cb(conn, seen, result, user);
}

static int hub_get(Dbus_conn *conn, get_cb_t cb, void *user)
{
    get_fn_t fn = (get_fn_t)real(&real_get, "USBMGR_USBGetHubScheme");
    int i, r;
    if (!fn)
        return -1;
    if (!cb)
        return fn(conn, cb, user);
    for (i = 0; i < GET_SLOTS; i++)
        if (!__atomic_exchange_n(&get_slots[i].busy, 1, __ATOMIC_ACQUIRE))
            break;
    if (i == GET_SLOTS)
        return fn(conn, cb, user);       /* every slot waits for an answer: this one goes unchanged */
    get_slots[i].cb = cb;
    get_slots[i].user = user;
    r = fn(conn, get_done, &get_slots[i]);
    if (r != 0)
        __atomic_store_n(&get_slots[i].busy, 0, __ATOMIC_RELEASE);   /* refused: no answer comes */
    return r;
}

static void sig_seen(Dbus_conn *conn, int scheme, void *p)
{
    int i = slot_index(p, sig_slots, sizeof sig_slots[0], SIG_SLOTS), seen;
    sig_cb_t cb;
    if (i < 0 || !(cb = __atomic_load_n(&sig_slots[i].cb, __ATOMIC_ACQUIRE))) {
        note("signal dropped (not ours)", scheme, scheme, -999);
        return;
    }
    seen = hub_seen(scheme);
    note("signal", scheme, seen, -999);
    cb(conn, seen, sig_slots[i].user);
}

/* The slot of (cb, user): the same one every time, so enabling again uses no new
 * slot. A slot never changes once taken. 0 when all are taken. */
static struct sig_slot *sig_slot_for(sig_cb_t cb, void *user)
{
    struct sig_slot *found = 0;
    int i;
    while (__atomic_exchange_n(&sig_lock, 1, __ATOMIC_ACQUIRE))
        ;
    for (i = 0; i < SIG_SLOTS && sig_slots[i].cb; i++)
        if (sig_slots[i].cb == cb && sig_slots[i].user == user) {
            found = &sig_slots[i];
            break;
        }
    if (!found && i < SIG_SLOTS) {
        sig_slots[i].user = user;
        __atomic_store_n(&sig_slots[i].cb, cb, __ATOMIC_RELEASE);
        found = &sig_slots[i];
    }
    __atomic_store_n(&sig_lock, 0, __ATOMIC_RELEASE);
    return found;
}

static int hub_enable(Dbus_conn *conn, int on, sig_cb_t cb, void *user)
{
    enable_fn_t fn = (enable_fn_t)real(&real_enable, "USBMGR_USBHubScheme_enable");
    struct sig_slot *slot;
    if (!fn)
        return -1;
    if (on != 1 || !cb)
        return fn(conn, on, cb, user);
    slot = sig_slot_for(cb, user);
    if (!slot)
        return fn(conn, on, cb, user);   /* every slot taken: this subscription goes unchanged */
    return fn(conn, on, sig_seen, slot);
}

/* The exported names are aliases, so real() can compare without a relocation. */
EXPORT int USBMGR_USBGetHubScheme(Dbus_conn *, get_cb_t, void *) __attribute__((alias("hub_get")));
EXPORT int USBMGR_USBHubScheme_enable(Dbus_conn *, int, sig_cb_t, void *) __attribute__((alias("hub_enable")));
