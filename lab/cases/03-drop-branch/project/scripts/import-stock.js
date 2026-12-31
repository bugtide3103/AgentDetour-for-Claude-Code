// Reads the nightly export of the till: npm run import-stock /srv/till/stock.csv
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { loadPlants } from '../src/catalogue.js';
import { loadConfig } from '../src/config.js';
import { openReservations } from '../src/reservations.js';

/** The number of each plant, from lines such as "1001;JAP MAPLE 10L;12". The till also sells pots and seeds, those are skipped. */
export function readExport(text, plants) {
  const slugs = new Map(plants.map((plant) => [plant.code, plant.slug]));
  const stock = {};
  for (const line of text.split(/\r?\n/)) {
    const [code, , count] = line.split(';');
    // The till counts below zero when something is sold before it was booked in.
    if (slugs.has(code)) stock[slugs.get(code)] = Math.max(0, parseInt(count, 10) || 0);
  }
  return stock;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const plants = loadPlants();
  const stock = readExport(readFileSync(process.argv[2], 'utf8'), plants);
  const missing = plants.filter((plant) => !(plant.slug in stock));
  if (missing.length > plants.length / 2) throw new Error('More than half of our plants are not in this file, so the old stock stays');
  await openReservations(loadConfig().varDir).setStock(stock);
  console.log(`Stock of ${Object.keys(stock).length} plants imported`);
  if (missing.length) console.log(`Not in the till: ${missing.map((plant) => plant.name).join(', ')}`);
}
