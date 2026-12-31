import assert from 'node:assert/strict';
import test from 'node:test';
import { bannerFor } from '../src/banner.js';
import { allPages, loadSite } from '../src/build.js';
import { guideFor } from '../src/pages/care.js';

const site = loadSite();
const plant = (slug) => site.plants.find((other) => other.slug === slug);

test('a plant gets its own guide first, then the one for its kind', () => {
  assert.equal(guideFor(plant('rose-iceberg'), site.care).slug, 'roses');
  assert.equal(guideFor(plant('hawthorn'), site.care).slug, 'hedges');
  assert.equal(guideFor(plant('silver-birch'), site.care).slug, 'trees');
  assert.equal(guideFor(plant('hellebore'), site.care), undefined);
});

test('every plant or kind that a guide mentions exists', () => {
  const known = new Set(site.plants.flatMap((other) => [other.slug, other.category]));
  for (const guide of site.care) for (const name of guide.for?.split(', ') ?? []) assert.ok(known.has(name), `${guide.slug}: ${name}`);
});

test('there is a banner in every month, and its link works', () => {
  const pages = new Set(allPages(site).map((page) => page.path));
  for (let month = 0; month < 12; month++) assert.ok(pages.has(bannerFor(new Date(2026, month, 10)).link.split('?')[0]));
});
