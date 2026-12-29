import { appendFile, mkdir, readFile } from 'node:fs/promises';
import http from 'node:http';
import { toHtml } from './markdown.js';

const log = async (text) => {
  await mkdir('logs', { recursive: true });
  await appendFile('logs/server.log', `${new Date().toISOString()} ${text}\n`);
};

const server = http.createServer(async (request, response) => {
  const name = request.url === '/' ? 'index' : request.url.slice(1);
  let status = 200;
  let body;
  try {
    if (!/^[\w-]+$/.test(name)) throw new Error('Invalid page name');
    body = toHtml(await readFile(`pages/${name}.md`, 'utf8'));
  } catch {
    status = 404;
    body = '<h1>Page not found</h1>';
  }
  response.writeHead(status, { 'Content-Type': 'text/html; charset=utf-8' });
  response.end(`<!doctype html><title>Zine Corner</title>${body}`);
  await log(`${status} ${request.url}`);
});

server.listen(process.env.PORT ?? 4600, async () => {
  const { port } = server.address();
  await log(`listening on http://localhost:${port}`);
  console.log(`Zine Corner on http://localhost:${port}`);
});
