import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

export function toSymbol(name, svg) {
  const viewBox = svg.match(/viewBox="([^"]+)"/)?.[1];
  const inner = svg.match(/<svg[^>]*>([\s\S]*)<\/svg>/)?.[1];
  if (!viewBox || inner === undefined) throw new Error(`${name} is not a valid icon`);
  return `<symbol id="${name}" viewBox="${viewBox}">${inner.trim()}</symbol>`;
}

export async function buildSprite(folder) {
  const files = (await readdir(folder)).filter((file) => file.endsWith('.svg')).sort();
  const symbols = await Promise.all(files.map(async (file) => toSymbol(path.basename(file, '.svg'), await readFile(path.join(folder, file), 'utf8'))));
  return `<svg xmlns="http://www.w3.org/2000/svg">\n${symbols.join('\n')}\n</svg>\n`;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  await mkdir('dist', { recursive: true });
  await writeFile('dist/sprite.svg', await buildSprite('icons'));
  console.log('Wrote dist/sprite.svg');
}
