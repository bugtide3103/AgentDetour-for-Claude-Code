import { mkdtemp, rm } from 'node:fs/promises';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { createApp } from '../src/app.js';
import { loadConfig } from '../src/config.js';
import { silent } from '../src/log.js';

export const PNG = Buffer.concat([Buffer.from('\x89PNG\r\n\x1a\n', 'latin1'), Buffer.from('not really a dog')]);
export const CUSTOMER = { name: 'Noor Visser', email: 'noor@mail.example', address: '12 Mill Lane\n4021 Easton', pet: 'Biscuit', size: 'small' };

/** A config that keeps everything in a temporary folder, removed after the test. */
export async function temporaryConfig(t, env = {}) {
  const folder = await mkdtemp(path.join(os.tmpdir(), 'pawprint-'));
  t.after(() => rm(folder, { recursive: true, force: true }));
  const folders = { UPLOADS_DIR: path.join(folder, 'uploads'), DATA_DIR: path.join(folder, 'data'), EXPORT_DIR: path.join(folder, 'nas') };
  return loadConfig({ ...folders, STUDIO_PASSWORD: 'easel', ...env }, 'no such file');
}

/** Start the site on a free port. Returns the config and a fetch that knows the address. */
export async function startSite(t, env) {
  const config = await temporaryConfig(t, env);
  const server = http.createServer(createApp(config, silent));
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => {
    server.close();
    server.closeAllConnections();
  });
  const site = (url, options) => fetch(`http://127.0.0.1:${server.address().port}${url}`, options);
  return { config, site };
}

export function orderForm(fields = {}, photo = PNG) {
  const form = new FormData();
  for (const [name, value] of Object.entries({ ...CUSTOMER, ...fields })) form.set(name, value);
  if (photo) form.set('photo', new Blob([photo]), 'IMG_2041.png');
  return form;
}

export const asStudio = { Authorization: `Basic ${Buffer.from('marta:easel').toString('base64')}` };
