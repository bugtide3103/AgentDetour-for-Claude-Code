import { mkdtemp, rm } from 'node:fs/promises';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { createApp } from '../src/app.js';
import { build, loadSite } from '../src/build.js';

export const silent = { info() {}, error() {} };

export async function temporaryFolder(t) {
  const folder = await mkdtemp(path.join(os.tmpdir(), 'fernway-'));
  t.after(() => rm(folder, { recursive: true, force: true }));
  return folder;
}

/** The whole site on a free port. Returns a fetch that knows the address, and the folder with its data. */
export async function startSite(t) {
  const folder = await temporaryFolder(t);
  const config = { siteDir: path.join(folder, 'dist'), varDir: path.join(folder, 'var'), staffPassword: 'trowel', baseUrl: 'https://fernway.example', mail: { command: '' } };
  build(config.siteDir);
  const server = http.createServer(createApp(config, loadSite(), silent));
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => {
    server.close();
    server.closeAllConnections();
  });
  return { config, site: (url, options) => fetch(`http://127.0.0.1:${server.address().port}${url}`, options) };
}
