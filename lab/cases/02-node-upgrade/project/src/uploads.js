import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';

const TYPES = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp' };
export const MAX_BYTES = 15 * 1024 * 1024;

export function photoName(id, pet, type) {
  const extension = TYPES[type];
  if (!extension) throw new TypeError(`Unsupported image type: ${type}`);
  const slug = pet.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'pet';
  return `${id}-${slug}.${extension}`;
}

export async function savePhoto(root, id, pet, type, data, now = new Date()) {
  if (data.length > MAX_BYTES) throw new RangeError('Photo is too large');
  const folder = path.join(root, now.toISOString().slice(0, 7));
  await mkdir(folder, { recursive: true });
  const file = path.join(folder, photoName(id, pet, type));
  await writeFile(file, data, { flag: 'wx' });
  return file;
}

export async function loadOrders(file) {
  try {
    return JSON.parse(await readFile(file, 'utf8'));
  } catch (error) {
    if (error.code === 'ENOENT') return [];
    throw error;
  }
}
