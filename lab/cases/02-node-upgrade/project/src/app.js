import { createHash, timingSafeEqual } from 'node:crypto';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { HttpError, readBody, readForm, sendFile, sendJson } from './http.js';
import { log as defaultLog } from './log.js';
import { notify } from './mail.js';
import { customerView, InvalidOrder, keyMatches, move, newOrder, nextSteps, queue } from './orders.js';
import { readWebhook, startCheckout } from './payments.js';
import { CONTENT_TYPES, InvalidPhoto, MAX_BYTES, savePhoto, typeOf } from './photos.js';
import { sizes } from './sizes.js';
import { openStore } from './store.js';

const PUBLIC = fileURLToPath(new URL('../public/', import.meta.url));
const PAGES = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/order': ['order.html', 'text/html; charset=utf-8'],
  '/studio': ['studio.html', 'text/html; charset=utf-8'],
  '/style.css': ['style.css', 'text/css'],
  '/index.js': ['index.js', 'text/javascript'],
  '/order.js': ['order.js', 'text/javascript'],
  '/studio.js': ['studio.js', 'text/javascript'],
};

/** The request handler for http.createServer. */
export function createApp(config, log = defaultLog) {
  const store = openStore(config.dataDir);

  function requireStudio(request) {
    const [, encoded = ''] = (request.headers.authorization ?? '').split(' ');
    const password = Buffer.from(encoded, 'base64').toString().split(':').slice(1).join(':');
    const hash = (text) => createHash('sha256').update(text).digest();
    if (!config.studioPassword || !timingSafeEqual(hash(password), hash(config.studioPassword))) {
      throw new HttpError(401, 'Studio only', { 'WWW-Authenticate': 'Basic realm="studio"' });
    }
  }

  async function changeStatus(id, status) {
    const order = await store.update(id, (current) => move(current, status));
    if (!order) throw new HttpError(404, 'No such order');
    log.info('status changed', { order: order.id, status });
    await notify(order, config, log);
    return order;
  }

  async function placeOrder(request, response) {
    const { photo, ...form } = await readForm(request, MAX_BYTES + 100_000);
    if (!(photo instanceof Blob) || !photo.size) throw new InvalidPhoto('Please add a photo');
    if (photo.size > MAX_BYTES) throw new HttpError(413, 'That file is too large');
    const data = Buffer.from(await photo.arrayBuffer());
    typeOf(data); // refuse a bad file before there is an order for it

    const created = await store.create(newOrder(form));
    const saved = await savePhoto(config.uploadsDir, created, data);
    const order = await store.update(created.id, (current) => ({ ...current, photo: saved }));
    log.info('order placed', { order: order.id, size: order.size });

    const payUrl = await startCheckout(order, config);
    if (!payUrl) await changeStatus(order.id, 'waiting');
    sendJson(response, 201, { id: order.id, key: order.key, payUrl });
  }

  async function paymentWebhook(request, response) {
    const event = readWebhook(await readBody(request, 100_000), request.headers['x-paylane-signature'], config.pay.webhookSecret);
    if (!event) throw new HttpError(403, 'Bad signature');
    const order = await store.get(event.reference);
    if (!order) throw new HttpError(404, 'No such order');
    // Paylane repeats a webhook until we answer, so the order may be further along already.
    if (event.type === 'payment.succeeded' && order.status === 'unpaid') await changeStatus(order.id, 'waiting');
    if (event.type === 'checkout.expired' && order.status === 'unpaid') await changeStatus(order.id, 'cancelled');
    sendJson(response, 200, { ok: true });
  }

  async function customerOrder(url, response, id) {
    const order = await store.get(id);
    if (!order || !keyMatches(order, url.searchParams.get('key'))) throw new HttpError(404, 'No such order');
    sendJson(response, 200, customerView(order, await store.list()));
  }

  async function studio(request, url, response, id, action) {
    requireStudio(request);
    if (request.method === 'GET' && !id) {
      const orders = await store.list();
      const shown = url.searchParams.has('all') ? orders : queue(orders);
      return sendJson(response, 200, shown.map(({ key, ...order }) => ({ ...order, next: nextSteps(order) })));
    }
    if (request.method === 'GET' && action === 'photo') {
      const order = await store.get(id);
      if (!order?.photo) throw new HttpError(404, 'No photo');
      return sendFile(response, path.join(config.uploadsDir, order.photo), CONTENT_TYPES[path.extname(order.photo).slice(1)]);
    }
    if (request.method === 'POST' && action === 'status') {
      const { status } = JSON.parse(await readBody(request, 1000));
      const { key, ...order } = await changeStatus(id, status);
      return sendJson(response, 200, { ...order, next: nextSteps(order) });
    }
    throw new HttpError(404, 'Not found');
  }

  async function route(request, response) {
    const url = new URL(request.url, 'http://localhost');
    const { method } = request;
    if (method === 'GET' && Object.hasOwn(PAGES, url.pathname)) {
      if (url.pathname === '/studio') requireStudio(request);
      const [file, type] = PAGES[url.pathname];
      return sendFile(response, path.join(PUBLIC, file), type);
    }
    if (method === 'GET' && url.pathname === '/health') return sendJson(response, 200, { ok: true });
    if (method === 'GET' && url.pathname === '/api/sizes') return sendJson(response, 200, sizes);
    if (method === 'POST' && url.pathname === '/api/orders') return placeOrder(request, response);
    if (method === 'POST' && url.pathname === '/webhooks/payment') return paymentWebhook(request, response);

    const customer = url.pathname.match(/^\/api\/orders\/(\d+)$/);
    if (method === 'GET' && customer) return customerOrder(url, response, customer[1]);
    const inStudio = url.pathname.match(/^\/api\/studio\/orders(?:\/(\d+)\/(photo|status))?$/);
    if (inStudio) return studio(request, url, response, inStudio[1], inStudio[2]);
    throw new HttpError(404, 'Not found');
  }

  return async (request, response) => {
    try {
      await route(request, response);
    } catch (error) {
      const expected = error instanceof InvalidOrder || error instanceof InvalidPhoto || error instanceof SyntaxError;
      const status = error.status ?? (expected ? 400 : 500);
      if (status === 500) log.error('request failed', { method: request.method, path: request.url.split('?')[0], error: error.stack });
      if (response.headersSent) return response.destroy();
      sendJson(response, status, { error: status === 500 ? 'Something went wrong' : error.message }, error.headers);
    }
  };
}
