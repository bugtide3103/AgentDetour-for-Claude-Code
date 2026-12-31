import { readFileSync } from 'node:fs';

const banners = JSON.parse(readFileSync('data/banners.json', 'utf8'));

/** The banner for this time of the year. The site is built every night, so it changes by itself. */
export const bannerFor = (date) => banners.find((banner) => banner.months.includes(date.getMonth() + 1)) ?? null;
