/* Test stand-in for libjciusbmgr_client.so: the two hub-scheme calls, with the calling
 * conventions of the 74.00.324 library, and hooks to answer them.
 * SPDX-License-Identifier: GPL-3.0-or-later */
typedef void (*get_cb_t)(void *, int, int, void *);
typedef void (*sig_cb_t)(void *, int, void *);

int fake_get_return;                    /* what the next USBMGR_USBGetHubScheme returns */
get_cb_t fake_get_cb;
void *fake_get_user;
void *fake_get_conn;
int fake_get_calls;
sig_cb_t fake_sig_cb;                    /* one subscription, as the real library keeps per connection */
void *fake_sig_user;
void *fake_sig_conn;
int fake_enable_on;
sig_cb_t fake_enable_cb;                 /* the arguments of the last enable call, as received */
void *fake_enable_user;

int USBMGR_USBGetHubScheme(void *conn, get_cb_t cb, void *user)
{
    fake_get_calls++;
    if (fake_get_return != 0)
        return fake_get_return;
    fake_get_conn = conn;
    fake_get_cb = cb;
    fake_get_user = user;
    return 0;
}

void fake_reply(int scheme, int result)  /* the async reply: the callback runs once */
{
    get_cb_t cb = fake_get_cb;
    fake_get_cb = 0;
    if (cb)
        cb(fake_get_conn, scheme, result, fake_get_user);
}

int USBMGR_USBHubScheme_enable(void *conn, int on, sig_cb_t cb, void *user)
{
    fake_enable_on = on;
    fake_enable_cb = cb;
    fake_enable_user = user;
    if (on == 1) {
        if (cb) {
            fake_sig_cb = cb;
            fake_sig_user = user;
            fake_sig_conn = conn;
        }
    } else {
        fake_sig_cb = 0;
        fake_sig_user = 0;
    }
    return 0;
}

void fake_reply_to(void *user, int scheme, int result)   /* an answer with another user pointer */
{
    if (fake_get_cb)
        fake_get_cb(fake_get_conn, scheme, result, user);
}

void fake_reply_again(int scheme, int result)   /* the same answer a second time */
{
    if (fake_get_cb)
        fake_get_cb(fake_get_conn, scheme, result, fake_get_user);
}

void fake_signal_to(void *user, int scheme)
{
    if (fake_sig_cb)
        fake_sig_cb(fake_sig_conn, scheme, user);
}

void fake_signal(int scheme)
{
    if (fake_sig_cb)
        fake_sig_cb(fake_sig_conn, scheme, fake_sig_user);
}
