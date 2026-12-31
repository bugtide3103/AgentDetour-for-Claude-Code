// Totals of one month for the bookkeeper: npm run summary 2026-11
import { pathToFileURL } from 'node:url';
import { loadConfig } from '../src/config.js';
import { reached } from '../src/orders.js';
import sizes from '../src/sizes.json' assert { type: 'json' };
import { euros } from '../src/sizes.js';
import { openStore } from '../src/store.js';

const VAT = 0.09; // the low rate, for original art

export function summarize(orders, month) {
  const paid = orders.filter((order) => reached(order, 'waiting')?.startsWith(month) && order.status !== 'cancelled');
  const total = paid.reduce((sum, order) => sum + order.price, 0);
  const lines = Object.entries(sizes).map(([name, { label }]) => {
    const some = paid.filter((order) => order.size === name);
    return `${label.padEnd(8)}${String(some.length).padStart(4)}  ${euros(some.reduce((sum, order) => sum + order.price, 0)).padStart(10)}`;
  });
  return [month, ...lines, `Total   ${String(paid.length).padStart(4)}  ${euros(total).padStart(10)}`, `of which VAT ${euros(total - total / (1 + VAT))}`].join('\n');
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const month = process.argv[2] ?? '';
  if (!/^\d{4}-\d{2}$/.test(month)) {
    console.error('usage: npm run summary 2026-11');
    process.exit(1);
  }
  console.log(summarize(await openStore(loadConfig().dataDir).list(), month));
}
