// Archive delivered orders on the NAS, then free the space here. Runs every Friday, see docs/operations.md
import { copyFile, mkdir, readFile, unlink } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { loadConfig } from '../src/config.js';
import { reached } from '../src/orders.js';
import { openStore } from '../src/store.js';

export async function exportDelivered(config, now = new Date()) {
  if (!config.exportDir) throw new Error('EXPORT_DIR is empty');
  const store = openStore(config.dataDir);
  const exported = [];
  for (const order of await store.list()) {
    if (order.status !== 'delivered' || !order.photo) continue;
    const source = path.join(config.uploadsDir, order.photo);
    const target = path.join(config.exportDir, reached(order, 'delivered').slice(0, 4), path.basename(order.photo));
    await mkdir(path.dirname(target), { recursive: true });
    await copyFile(source, target);
    // The NAS has dropped out halfway through a copy before.
    if (!(await readFile(source)).equals(await readFile(target))) throw new Error(`The copy of ${order.photo} is damaged`);
    await store.update(order.id, (current) => ({ ...current, photo: null, archivedAt: now.toISOString() }));
    await unlink(source);
    exported.push(order.id);
  }
  return exported;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const exported = await exportDelivered(loadConfig());
  console.log(exported.length ? `Archived ${exported.length} orders: ${exported.join(', ')}` : 'Nothing to archive');
}
