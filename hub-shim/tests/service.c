/* A stand-in for a service that reads the hub scheme (svcjcibca.so, bds...): it links
 * libjciusbmgr_client.so (the fake one) and checks what miatoff-hub.so makes of each answer.
 * run_tests() prints "PASS <n>/<n>" or the failures and returns the number of failures.
 * SPDX-License-Identifier: GPL-3.0-or-later */
typedef void (*get_cb_t)(void *, int, int, void *);
typedef void (*sig_cb_t)(void *, int, void *);
int USBMGR_USBGetHubScheme(void *, get_cb_t, void *);
int USBMGR_USBHubScheme_enable(void *, int, sig_cb_t, void *);
void fake_reply(int, int);
void fake_reply_to(void *, int, int);
void fake_reply_again(int, int);
void fake_signal(int);
void fake_signal_to(void *, int);
extern int fake_get_return, fake_get_calls, fake_enable_on;
extern get_cb_t fake_get_cb;
extern void *fake_get_user;
extern sig_cb_t fake_enable_cb;
extern void *fake_enable_user;
int write(int, const void *, unsigned int);

static int checks, failures;
static int got_scheme, got_result, got_calls;
static void *got_conn, *got_user;

static void say(const char *s) { unsigned int n = 0; while (s[n]) n++; write(1, s, n); }
static void say_int(int v)
{
    char b[12]; int i = 11; unsigned int u = v < 0 ? (unsigned int)-v : (unsigned int)v;
    b[i] = 0;
    do { unsigned int q = (unsigned int)(((unsigned long long)u * 0xCCCCCCCDull) >> 35); b[--i] = (char)('0' + u - q * 10u); u = q; } while (u);
    if (v < 0) b[--i] = '-';
    say(b + i);
}
static void check(int ok, const char *what, int line)
{
    checks++;
    if (!ok) { failures++; say("FAIL "); say(what); say(" line "); say_int(line); say("\n"); }
}
#define CHECK(x) check((x), #x, __LINE__)

static void on_get(void *conn, int scheme, int result, void *user)
{ got_conn = conn; got_scheme = scheme; got_result = result; got_user = user; got_calls++; }
static void on_signal(void *conn, int scheme, void *user)
{ got_conn = conn; got_scheme = scheme; got_user = user; got_calls++; }
static void on_signal2(void *conn, int scheme, void *user)
{ (void)conn; got_scheme = scheme + 1000; got_user = user; got_calls++; }

static char conn1, user1, user2, users[40];

int run_tests(void)
{
    static const int in[] = { 0, 1, 2, 3, 4, 5, -1 }, out[] = { 0, 4, 4, 3, 4, 5, -1 };
    unsigned int i;
    void *first;
    for (i = 0; i < sizeof in / sizeof in[0]; i++) {
        got_calls = 0;
        CHECK(USBMGR_USBGetHubScheme(&conn1, on_get, &user1) == 0);
        CHECK(fake_get_cb != on_get);                       /* the shim's own callback went down */
        CHECK(fake_get_user != &user1);
        fake_reply(in[i], 7);
        CHECK(got_calls == 1 && got_scheme == out[i] && got_result == 7 && got_conn == &conn1 && got_user == &user1);
    }
    CHECK(USBMGR_USBGetHubScheme(&conn1, 0, &user1) == 0 && fake_get_cb == 0 && fake_get_user == &user1);
    fake_get_return = -1;
    CHECK(USBMGR_USBGetHubScheme(&conn1, on_get, &user1) == -1);
    fake_get_return = 0;

    got_calls = 0;
    CHECK(USBMGR_USBHubScheme_enable(&conn1, 1, on_signal, &user1) == 0);
    CHECK(fake_enable_on == 1 && fake_enable_cb != on_signal && fake_enable_user != &user1);
    first = fake_enable_user;
    for (i = 0; i < sizeof in / sizeof in[0]; i++) {
        fake_signal(in[i]);
        CHECK(got_scheme == out[i] && got_conn == &conn1 && got_user == &user1);
    }
    CHECK(got_calls == (int)(sizeof in / sizeof in[0]));
    CHECK(USBMGR_USBHubScheme_enable(&conn1, 1, on_signal, &user1) == 0 && fake_enable_user == first);
    CHECK(USBMGR_USBHubScheme_enable(&conn1, 1, on_signal, &user2) == 0 && fake_enable_user != first);
    fake_signal(2);
    CHECK(got_scheme == 4 && got_user == &user2);
    CHECK(USBMGR_USBHubScheme_enable(&conn1, 0, on_signal, &user2) == 0);
    CHECK(fake_enable_on == 0 && fake_enable_cb == on_signal && fake_enable_user == &user2);
    CHECK(USBMGR_USBHubScheme_enable(&conn1, 1, 0, &user1) == 0 && fake_enable_cb == 0 && fake_enable_user == &user1);
    /* Answers that do not carry one of the library's own slots are dropped, never read. */
    got_calls = 0;
    CHECK(USBMGR_USBGetHubScheme(&conn1, on_get, &user1) == 0);
    fake_reply_to(&user1, 1, 7);                          /* a foreign pointer */
    fake_reply_to((char *)fake_get_user + 4, 1, 7);       /* inside a slot, not its start */
    fake_reply_to((void *)0x10, 1, 7);                    /* not mapped at all */
    CHECK(got_calls == 0);
    fake_reply_again(2, 7);                               /* the real answer */
    CHECK(got_calls == 1 && got_scheme == 4 && got_user == &user1);
    fake_reply_again(2, 7);                               /* the same slot answered twice */
    CHECK(got_calls == 1);
    CHECK(USBMGR_USBHubScheme_enable(&conn1, 1, on_signal, &user1) == 0);
    got_calls = 0;
    fake_signal_to(&user1, 1);
    fake_signal_to((void *)0x10, 1);
    CHECK(got_calls == 0);
    fake_signal(1);
    CHECK(got_calls == 1 && got_scheme == 4 && got_user == &user1);

    /* More subscriptions than slots: the rest go to the USB manager unchanged. */
    for (i = 0; i < sizeof users; i++) {
        CHECK(USBMGR_USBHubScheme_enable(&conn1, 1, on_signal2, &users[i]) == 0);
        fake_signal(1);
        if (fake_enable_cb == on_signal2)
            CHECK(fake_enable_user == &users[i] && got_scheme == 1001 && got_user == &users[i]);
        else
            CHECK(got_scheme == 1004 && got_user == &users[i]);
    }
    CHECK(fake_enable_cb == on_signal2);                  /* the slots did run out */

    /* More unanswered calls than slots: the rest go unchanged; a refused call frees its slot. */
    for (i = 0; i < 16; i++)
        CHECK(USBMGR_USBGetHubScheme(&conn1, on_get, &users[i]) == 0 && fake_get_cb != on_get);
    CHECK(USBMGR_USBGetHubScheme(&conn1, on_get, &user2) == 0 && fake_get_cb == on_get && fake_get_user == &user2);
    got_calls = 0;
    fake_reply(1, 3);
    CHECK(got_calls == 1 && got_scheme == 1 && got_user == &user2);   /* unchanged */
    say(failures ? "FAILED " : "PASS ");
    say_int(checks - failures); say("/"); say_int(checks); say("\n");
    return failures;
}
