import http from 'node:http';
import { createApp } from './app.js';
import { loadConfig } from './config.js';
import { log } from './log.js';

const config = loadConfig();
if (!config.studioPassword) log.error('STUDIO_PASSWORD is empty, nobody can open the studio page');

const server = http.createServer(createApp(config));
server.listen(config.port, () => log.info('listening', { port: config.port, node: process.version }));

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    log.info('stopping', { signal });
    server.close(() => process.exit(0));
  });
}
