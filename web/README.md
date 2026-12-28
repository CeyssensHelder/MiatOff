# Online Meters Designer: local development

**The local Compose setup has no accounts and binds to `127.0.0.1:8080`.**
A localhost link does not work on another computer. Open the [import guide](http://localhost:8080/help)
to see how to use a layout file in the desktop app.

1. Run `docker compose up --build -d` from the repository root.
2. Open <http://localhost:8080>.
3. Edit your pages. Wait for **Saved in this browser** before closing the tab.
4. Choose **Export → Download layout** to keep a portable copy.
5. Choose **Export → Share layout link → Create link** to publish a snapshot.

## Files and links

A `.miatmeters` file is UTF-8 JSON in the existing v3 `MetersSetup` format.
It contains layouts, widgets, settings, components, vehicle settings and referenced
background images. It does not contain firmware, executable widgets, recordings,
or a USB payload. The limit is 8 MiB. The online editor can reopen this file under
**Project → Import layout or JSON**. Keep a copy before clearing browser storage.
Drafts, checkpoints and recovery revisions use the editor's existing IndexedDB
storage. Different browser profiles and origins have independent drafts.

**Anyone with a link can read and download its snapshot.** Only **Create link**
sends the project to the server. Every share is a separate, immutable snapshot,
including any referenced images. Later edits do not change an existing link.
Links expire after 30 days, and the service offers no early revocation. Do not share
personal information. A recipient can download the file without changing their
draft, or explicitly open it in the editor. Opening it replaces the active draft
through an undoable edit.

The server stores only shared layouts in `/data/shares.sqlite3`. It accepts up to
1,000 active links or 256 MiB of active snapshot data. If full, the server refuses
new shares without removing live links. SQLite reuses expired storage pages.
The old development `workspace.sqlite3`, if present, is untouched and is no longer
served. `docker compose down` preserves the volume. **`docker compose down -v`
deletes server shares and any old development database in that volume.** It does
not delete browser drafts.

## Desktop installation workflow

1. Open **Design your Meters → Import layout…** in MiatOff.
2. Select the `.miatmeters` file or a v3 project JSON backup. To skip the download, choose
   **Import from URL…** and paste a Meters share link or a direct HTTPS layout URL.
3. Tick up to eight imported pages.
4. Use the existing car check and USB preparation workflow.

Import adds unselected pages without removing existing ones. It skips exact
matches and adds a changed version as a separate page. Use **Remove** beside a
page to take it out of the active list and USB selection. **Removed pages → Restore**
adds it back unselected. The page's vehicle settings
travel with it; the import does not change the desktop app's global car profile.
Only the desktop app builds the installation package. The website does not
prepare USB drives, ship an installer, or change head-unit behaviour.

## Public preview deployment

Set `MIATOFF_PUBLIC_ORIGIN` to the public HTTPS origin without a trailing slash.
Keep the service behind an HTTPS ingress that forwards the public `Host` and
browser `Origin` unchanged. The service does not trust forwarded host headers.
Keep `/data` persistent, use one replica, and do not expose the application port.
The public service restricts the share endpoint to 12 successful shares per
minute. Local downloads do not use that endpoint. Keep ingress rate limits and
the 8 MiB request limit in place.

## Development and tests

The dependency-free Node 24 service reuses the browser's document validator.
Designer files are mounted read-only for local iteration. Reload after editor
changes. Restart the service after server changes. Rebuild after Dockerfile or
font changes. The Docker context excludes private files and unrelated sources.

```sh
node --test web/server.test.mjs
(cd meters/tests/v3 && npm ci && npx playwright install chromium)
node --test web/browser.test.mjs
```

Set `CHROMIUM_EXECUTABLE` to use an installed Chromium or Chrome instead.
The tests use temporary storage. They check snapshot validation and expiry,
local draft isolation, and the browser download/share/open flow. They do not
verify against a physical car.
