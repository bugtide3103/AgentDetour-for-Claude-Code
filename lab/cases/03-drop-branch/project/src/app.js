import { createHash, timingSafeEqual } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { total } from './emails.js';
import { notify } from './mail.js';
import { keyMatches, nextSteps, openReservations, Refused } from './reservations.js';

const TYPES = { html: 'text/html; charset=utf-8', css: 'text/css', js: 'text/javascript', json: 'application/json', xml: 'application/xml', svg: 'image/svg+xml' };
const LARGEST_BODY = 20_000;

class HttpError extends Error {
  constructor(status, message, headers = {}) {
    super(message);
    Object.assign(this, { status, headers });
  }
}

function sendJson(response, status, data, headers = {}) {
  response.writeHead(status, { 'Content-Type': TYPES.json, 'Cache-Control': 'no-store', ...headers });
  response.end(JSON.stringify(data));
}

function decode(address) {
  try {
    return decodeURIComponent(address);
  } catch {
    throw new HttpError(400, 'That address is not right');
  }
}

async function readJson(request) {
  let body = '';
  for await (const chunk of request.setEncoding('utf8')) {
    body += chunk;
    if (body.length > LARGEST_BODY) throw new HttpError(413, 'That is too much');
  }
  try {
    return Object(JSON.parse(body));
  } catch {
    throw new HttpError(400, 'Expected JSON');
  }
}

/** Handles requests: the pages in dist/, and reservations under /api/. */
export function createApp(config, { plants, hours }, log = console) {
  const reservations = openReservations(config.varDir);
  const hash = (text) => createHash('sha256').update(text).digest();

  function requireStaff(request) {
    const encoded = request.headers.authorization?.match(/^Basic (.+)$/)?.[1] ?? '';
    const password = Buffer.from(encoded, 'base64').toString().replace(/^[^:]*:/, '');
    if (!config.staffPassword || !timingSafeEqual(hash(password), hash(config.staffPassword))) {
      throw new HttpError(401, 'Staff only', { 'WWW-Authenticate': 'Basic realm="Fernway staff"' });
    }
  }

  async function forCustomer(id, key) {
    const reservation = await reservations.find(id);
    if (!reservation || !keyMatches(reservation, key)) throw new HttpError(404, 'We can\'t find that reservation');
    return reservation;
  }

  async function move(id, status) {
    const reservation = await reservations.move(id, status);
    if (!reservation) throw new HttpError(404, 'We can\'t find that reservation');
    await notify(status, reservation, config, log);
    return reservation;
  }

  const customerView = ({ id, day, items, status }) => ({ id, day, items, status, canCancel: nextSteps({ status }).includes('cancelled') });
  const staffView = ({ key, ...reservation }) => ({ ...reservation, total: total(reservation), next: nextSteps(reservation) });

  const routes = [
    ['GET', /^\/api\/stock$/, () => reservations.available()],
    ['POST', /^\/api\/reservations$/, async (request) => {
      const reservation = await reservations.add(await readJson(request), { plants, hours });
      await notify('new', reservation, config, log);
      return { id: reservation.id, key: reservation.key };
    }],
    ['GET', /^\/api\/reservations\/(\d+)$/, async (request, query, id) => customerView(await forCustomer(id, query.get('key')))],
    ['POST', /^\/api\/reservations\/(\d+)\/cancel$/, async (request, query, id) => {
      await forCustomer(id, query.get('key'));
      return customerView(await move(id, 'cancelled'));
    }],
    ['GET', /^\/api\/staff\/reservations$/, async (request) => {
      requireStaff(request);
      return (await reservations.all()).map(staffView).sort((a, b) => a.day.localeCompare(b.day) || a.id - b.id);
    }],
    ['POST', /^\/api\/staff\/reservations\/(\d+)$/, async (request, query, id) => {
      requireStaff(request);
      return staffView(await move(id, (await readJson(request)).status));
    }],
  ];

  async function sendPage(request, response, address) {
    const pathname = decode(address);
    if (pathname.startsWith('/staff')) requireStaff(request);
    const root = path.resolve(config.siteDir);
    const wanted = path.join(root, pathname, pathname.endsWith('/') ? 'index.html' : '');
    const inside = wanted.startsWith(root + path.sep);
    const [status, file] = inside ? [200, wanted] : [404, path.join(root, '404.html')];
    const page = await readFile(file).then((data) => [status, data], async () => [404, await readFile(path.join(root, '404.html'))]);
    const type = page[0] === 200 ? TYPES[path.extname(file).slice(1)] : TYPES.html;
    response.writeHead(page[0], { 'Content-Type': type ?? 'application/octet-stream' });
    response.end(request.method === 'HEAD' ? undefined : page[1]);
  }

  return async (request, response) => {
    const { pathname, searchParams } = new URL(request.url, 'http://localhost');
    try {
      for (const [method, pattern, handle] of routes) {
        const match = request.method === method && pathname.match(pattern);
        if (match) return sendJson(response, 200, await handle(request, searchParams, ...match.slice(1)));
      }
      if (pathname.startsWith('/api/') || !['GET', 'HEAD'].includes(request.method)) throw new HttpError(404, 'Not found');
      await sendPage(request, response, pathname);
    } catch (error) {
      const status = error.status ?? (error instanceof Refused ? 400 : 500);
      if (status === 500) log.error(`${request.method} ${pathname} failed: ${error.stack}`);
      sendJson(response, status, { error: status === 500 ? 'Something went wrong on our side' : error.message }, error.headers);
    }
  };
}
