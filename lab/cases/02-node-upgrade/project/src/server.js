import { mkdir, writeFile } from 'node:fs/promises';
import http from 'node:http';
import { priceOf } from './sizes.js';
import { loadOrders, MAX_BYTES, savePhoto } from './uploads.js';

const PORT = process.env.PORT ?? 4000;
const ORDERS = 'data/orders.json';

async function readBody(request) {
  const chunks = [];
  let size = 0;
  for await (const chunk of request) {
    size += chunk.length;
    if (size > MAX_BYTES) throw new RangeError('Photo is too large');
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}

async function addOrder(url, request) {
  const pet = url.searchParams.get('pet') ?? '';
  const size = url.searchParams.get('size') ?? 'medium';
  const price = priceOf(size);
  const orders = await loadOrders(ORDERS);
  const id = (orders.at(-1)?.id ?? 4000) + 1;
  const photo = await savePhoto('uploads', id, pet, request.headers['content-type'], await readBody(request));
  orders.push({ id, pet, size, photo, status: 'waiting' });
  await mkdir('data', { recursive: true });
  await writeFile(ORDERS, JSON.stringify(orders, null, 2) + '\n');
  return { id, price };
}

http
  .createServer(async (request, response) => {
    const url = new URL(request.url, 'http://localhost');
    const reply = (status, body) => {
      response.writeHead(status, { 'Content-Type': 'application/json' });
      response.end(JSON.stringify(body));
    };
    try {
      if (request.method === 'POST' && url.pathname === '/photos') return reply(201, await addOrder(url, request));
      if (request.method === 'GET' && url.pathname === '/orders') return reply(200, await loadOrders(ORDERS));
      reply(404, { error: 'Not found' });
    } catch (error) {
      reply(error instanceof RangeError || error instanceof TypeError ? 400 : 500, { error: error.message });
    }
  })
  .listen(PORT, () => console.log(`pawprint-portraits on http://localhost:${PORT}`));
