// SPDX-License-Identifier: GPL-3.0-or-later
import { validate } from './model.mjs';
import { setupDocument } from './exports.mjs';

export const layoutFilename = 'meters-layout.miatmeters';
// The complete existing v3 format, without non-page assets or browser state.
export const layoutDocument = (project) => setupDocument(project);

async function request(path, options) {
  const response = await fetch(path, { ...options, cache: 'no-store', signal: AbortSignal.timeout(15000) });
  const data = await response.json();
  if (!response.ok) throw Error(data.error ?? 'Layout sharing is unavailable.');
  return data;
}

export async function createLayoutLink(document) {
  const result = await request('/api/shares', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(document),
  });
  return new URL('/s/' + encodeURIComponent(result.id), location.origin).href;
}

export async function fetchSharedLayout(id) {
  return validate(await request('/api/shares/' + encodeURIComponent(id)));
}
