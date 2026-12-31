import { randomBytes, timingSafeEqual } from 'node:crypto';
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { openDays } from '../public/hours.js';

const NEXT = { new: ['ready', 'cancelled'], ready: ['collected', 'cancelled'], collected: [], cancelled: [] };
const LIMITS = { name: 80, email: 120, phone: 30, notes: 400 };
const FIRST_ID = 1001;
export const DAYS_AHEAD = 12;
export const MOST_OF_ONE = 50; // larger hedges are ordered by phone, so we can check them first

export class Refused extends Error {}

async function readJson(file, otherwise) {
  try {
    return JSON.parse(await readFile(file, 'utf8'));
  } catch (error) {
    if (error.code === 'ENOENT') return otherwise;
    throw error;
  }
}

export const nextSteps = (reservation) => NEXT[reservation.status];
export const isOpen = (reservation) => nextSteps(reservation).length > 0;
export const since = (reservation, status) => reservation.history.findLast((step) => step.status === status)?.at;

/** What is left of every plant, after what we set aside for others. Collected plants went through the till. */
export function available(stock, reservations) {
  const left = { ...stock };
  for (const reservation of reservations.filter(isOpen)) {
    for (const { slug, count } of reservation.items) left[slug] = Math.max(0, (left[slug] ?? 0) - count);
  }
  return left;
}

export function keyMatches(reservation, key) {
  const [expected, given] = [Buffer.from(reservation.key), Buffer.from(key ?? '')];
  return expected.length === given.length && timingSafeEqual(expected, given);
}

function checkForm(form, { plants, hours, left, now }) {
  const clean = {};
  for (const [field, limit] of Object.entries(LIMITS)) {
    clean[field] = String(form[field] ?? '').trim();
    if (clean[field].length > limit) throw new Refused(`This is too long: ${field}`);
  }
  if (!clean.name) throw new Refused('Please tell us your name');
  if (!/^[^\s@<>,]+@[^\s@<>,]+\.[^\s@<>,]+$/.test(clean.email)) throw new Refused('That email address looks wrong');
  if (!openDays(hours, now, DAYS_AHEAD).includes(form.day)) throw new Refused('Please pick a day when we are open');

  const counts = new Map();
  for (const { slug, count } of Array.isArray(form.items) ? form.items : []) counts.set(slug, (counts.get(slug) ?? 0) + count);
  if (!counts.size) throw new Refused('Your basket is empty');
  const items = [...counts].map(([slug, count]) => {
    const plant = plants.find((other) => other.slug === slug);
    if (!plant) throw new Refused('We no longer sell one of these plants');
    if (!Number.isInteger(count) || count < 1 || count > MOST_OF_ONE) throw new Refused(`Please call us to order that many: ${plant.name}`);
    if (count > (left[slug] ?? 0)) throw new Refused(`We only have ${left[slug] ?? 0} left: ${plant.name}`);
    return { slug, count, name: plant.name, price: plant.price };
  });
  return { ...clean, day: form.day, items };
}

/** Reservations and stock, in two JSON files in var/. */
export function openReservations(varDir) {
  const file = path.join(varDir, 'reservations.json');
  const all = () => readJson(file, []);
  const stock = () => readJson(path.join(varDir, 'stock.json'), {});

  async function save(reservations) {
    await mkdir(varDir, { recursive: true });
    await writeFile(`${file}.new`, JSON.stringify(reservations, null, 2) + '\n');
    await rename(`${file}.new`, file);
  }

  // One change at a time, or two people could reserve the last plant.
  let last = Promise.resolve();
  const inTurn = (task) => {
    const result = last.then(task);
    last = result.catch(() => {});
    return result;
  };

  return {
    all,
    find: async (id) => (await all()).find((reservation) => reservation.id === Number(id)),
    available: async () => available(await stock(), await all()),

    add(form, { plants, hours, now = new Date() }) {
      return inTurn(async () => {
        const reservations = await all();
        const details = checkForm(form, { plants, hours, now, left: available(await stock(), reservations) });
        const reservation = {
          id: (reservations.at(-1)?.id ?? FIRST_ID - 1) + 1,
          key: randomBytes(12).toString('hex'),
          ...details,
          status: 'new',
          history: [{ status: 'new', at: now.toISOString() }],
        };
        await save([...reservations, reservation]);
        return reservation;
      });
    },

    move(id, status, now = new Date()) {
      return inTurn(async () => {
        const reservations = await all();
        const reservation = reservations.find((other) => other.id === Number(id));
        if (!reservation) return undefined;
        if (!nextSteps(reservation).includes(status)) throw new Refused(`This reservation is already ${reservation.status}`);
        reservation.status = status;
        reservation.history.push({ status, at: now.toISOString() });
        await save(reservations);
        return reservation;
      });
    },

    async setStock(counts) {
      await mkdir(varDir, { recursive: true });
      await writeFile(path.join(varDir, 'stock.json'), JSON.stringify(counts, null, 2) + '\n');
    },
  };
}
