import { mkdir, readdir, readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';

const FIRST_ID = 4001;

/** Orders on disk, one JSON file each. */
export function openStore(dataDir) {
  const folder = path.join(dataDir, 'orders');
  const fileOf = (id) => path.join(folder, `${id}.json`);
  const format = (order) => JSON.stringify(order, null, 2) + '\n';

  // Changes run one after the other, so two requests can't overwrite each other's work.
  let last = Promise.resolve();
  const inTurn = (task) => {
    const result = last.then(task);
    last = result.catch(() => {});
    return result;
  };

  async function ids() {
    const files = await readdir(folder).catch((error) => {
      if (error.code === 'ENOENT') return [];
      throw error;
    });
    return files.filter((file) => /^\d+\.json$/.test(file)).map((file) => parseInt(file, 10)).sort((a, b) => a - b);
  }

  async function get(id) {
    try {
      return JSON.parse(await readFile(fileOf(Number(id)), 'utf8'));
    } catch (error) {
      if (error.code === 'ENOENT') return null;
      throw error;
    }
  }

  return {
    get,

    async list() {
      return Promise.all((await ids()).map(get));
    },

    create(order) {
      return inTurn(async () => {
        await mkdir(folder, { recursive: true });
        const id = ((await ids()).at(-1) ?? FIRST_ID - 1) + 1;
        const saved = { id, ...order };
        await writeFile(fileOf(id), format(saved), { flag: 'wx' });
        return saved;
      });
    },

    /** Read an order, change it and write it back. Returns null if there is no such order. */
    update(id, change) {
      return inTurn(async () => {
        const order = await get(id);
        if (!order) return null;
        const changed = await change(order);
        const temporary = `${fileOf(order.id)}.tmp`; // a crash halfway must not leave half an order behind
        await writeFile(temporary, format(changed));
        await rename(temporary, fileOf(order.id));
        return changed;
      });
    },
  };
}
