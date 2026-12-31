import { readFileSync } from 'node:fs';

export const CATEGORIES = {
  tree: 'Trees',
  fruit: 'Fruit',
  shrub: 'Shrubs',
  climber: 'Climbers',
  perennial: 'Perennials',
  fern: 'Ferns',
  grass: 'Grasses',
  herb: 'Herbs',
};
export const LIGHT = { sun: 'Full sun', part: 'Part shade', shade: 'Shade' };
export const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

export const slugOf = (name) => name.toLowerCase().replace(/'/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
export const pounds = (pence) => `£${(pence / 100).toFixed(2)}`;
export const metres = (cm) => (cm < 100 ? `${cm} cm` : `${cm / 100} m`);

/** What is wrong with the list of plants, in words that help to fix it. */
export function problems(plants) {
  const found = [];
  const seen = new Map();
  for (const plant of plants) {
    const say = (text) => found.push(`${plant.name ?? plant.code}: ${text}`);
    for (const field of ['code', 'name', 'latin', 'text']) if (!plant[field]) say(`${field} is missing`);
    if (!Object.hasOwn(CATEGORIES, plant.category)) say(`unknown category ${plant.category}`);
    if (!plant.light?.length || plant.light.some((light) => !Object.hasOwn(LIGHT, light))) say('light has to be sun, part or shade');
    if (plant.flowers?.some((month) => !MONTHS[month - 1])) say('flowers has to be a list of months, from 1 to 12');
    if (!Number.isInteger(plant.price) || plant.price < 100) say('price has to be in pence');
    if (!/^#[0-9a-f]{6}$/.test(plant.colour)) say('colour has to look like #b5462f');
    for (const key of [plant.code, slugOf(plant.name ?? '')]) {
      if (seen.has(key)) say(`has the same code or name as ${seen.get(key)}`);
      seen.set(key, plant.name);
    }
  }
  return found;
}

/** All plants by name, each with the slug that its page uses. */
export function loadPlants(file = 'data/plants.json') {
  const plants = JSON.parse(readFileSync(file, 'utf8'));
  const found = problems(plants);
  if (found.length) throw new Error(`${file} has mistakes:\n- ${found.join('\n- ')}`);
  return plants.map((plant) => ({ ...plant, slug: slugOf(plant.name) })).sort((a, b) => a.name.localeCompare(b.name));
}

/** Months as people say them: "June to October", or "April, May and September" when there is a gap. */
export function monthsInWords(months) {
  const names = months.map((month) => MONTHS[month - 1]);
  const inARow = months.every((month, i) => i === 0 || month === (months[i - 1] % 12) + 1);
  if (inARow && names.length > 2) return `${names[0]} to ${names.at(-1)}`;
  return names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`;
}
