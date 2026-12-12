/* A service that needs the car's libjciusbmgr_client.so (linked by name, as svcjcibca.so does).
 * SPDX-License-Identifier: GPL-3.0-or-later */
int USBMGR_USBGetHubScheme(void *, void *, void *);
void *svc_uses(void) { return (void *)USBMGR_USBGetHubScheme; }
