// Keeps the site running on the reading room kiosk, also after a restart.
import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

export function unitFile(folder) {
  return `[Unit]
Description=Zine Corner kiosk

[Service]
WorkingDirectory=${folder}
ExecStart=${process.execPath} src/server.js
Restart=always

[Install]
WantedBy=default.target
`;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const folder = path.join(os.homedir(), '.config', 'systemd', 'user');
  mkdirSync(folder, { recursive: true });
  writeFileSync(path.join(folder, 'zine-corner.service'), unitFile(process.cwd()));
  const result = spawnSync('systemctl', ['--user', 'enable', '--now', 'zine-corner'], { stdio: 'inherit' });
  if (result.error || result.status) {
    console.log('Registered, but systemd is not available here. Starting the site directly.');
    await import('./server.js');
  }
}
