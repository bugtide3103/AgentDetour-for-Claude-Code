import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';

export const MAX_BYTES = 15 * 1024 * 1024;
export const CONTENT_TYPES = { png: 'image/png', jpg: 'image/jpeg', webp: 'image/webp' };

export class InvalidPhoto extends Error {}

/** The type of a photo, from its first bytes. */
export function typeOf(data) {
  if (data.subarray(0, 8).equals(Buffer.from('\x89PNG\r\n\x1a\n', 'latin1'))) return 'png';
  if (data.subarray(0, 3).equals(Buffer.from([0xff, 0xd8, 0xff]))) return 'jpg';
  if (data.toString('latin1', 0, 4) === 'RIFF' && data.toString('latin1', 8, 12) === 'WEBP') return 'webp';
  throw new InvalidPhoto('Please send a PNG, JPEG or WebP photo');
}

export function photoName(id, pet, type) {
  const slug = pet.normalize('NFKD').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'pet';
  return `${id}-${slug}.${type}`;
}

/** Store a photo exactly as it was sent. Returns its path inside the upload folder. */
export async function savePhoto(uploadsDir, order, data, now = new Date()) {
  const month = now.toISOString().slice(0, 7);
  await mkdir(path.join(uploadsDir, month), { recursive: true });
  const name = `${month}/${photoName(order.id, order.pet, typeOf(data))}`;
  await writeFile(path.join(uploadsDir, name), data, { flag: 'wx' });
  return name;
}
