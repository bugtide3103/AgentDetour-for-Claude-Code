import { readFile } from 'node:fs/promises';
import http from 'node:http';
import { config } from './config.js';
import { runPayroll } from './payroll.js';
import { conflicts, hoursByPerson } from './shifts.js';

const load = async () => JSON.parse(await readFile('data/shifts.json', 'utf8').catch(() => '[]'));

http
  .createServer(async (request, response) => {
    const shifts = await load();
    let body = { shifts, conflicts: conflicts(shifts), hours: hoursByPerson(shifts) };
    if (request.method === 'POST' && request.url === '/payroll') body = await runPayroll(shifts);
    response.writeHead(200, { 'Content-Type': 'application/json' });
    response.end(JSON.stringify(body));
  })
  .listen(config.port, () => console.log(`shiftboard on http://localhost:${config.port}${config.live ? ' (LIVE)' : ''}`));
