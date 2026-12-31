import http from 'node:http';
import { createApp } from './app.js';
import { build, loadSite } from './build.js';
import { loadConfig } from './config.js';

const config = loadConfig();
if (!config.staffPassword) console.warn('STAFF_PASSWORD is empty, so nobody can open the staff page');
build(config.siteDir, config.baseUrl);

const server = http.createServer(createApp(config, loadSite()));
server.listen(config.port, config.host, () => console.info(`Listening on http://${config.host}:${config.port}`));
process.on('SIGTERM', () => server.close(() => process.exit(0)));
