import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

export function parse(markdown) {
  const [first, ...rest] = markdown.trim().split(/\n{2,}/);
  return { title: first.replace(/^# /, ''), paragraphs: rest.map((text) => text.replace(/\n/g, ' ')) };
}

export function render(template, title, content) {
  return template.replace('{{title}}', title).replace('{{content}}', content);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const template = await readFile('template.html', 'utf8');
  await mkdir('build', { recursive: true });
  const links = [];
  for (const file of (await readdir('animals')).sort()) {
    const name = path.basename(file, '.md');
    const { title, paragraphs } = parse(await readFile(path.join('animals', file), 'utf8'));
    const content = `<h1>${title}</h1>\n${paragraphs.map((text) => `    <p>${text}</p>`).join('\n')}`;
    await writeFile(`build/${name}.html`, render(template, title, content));
    links.push(`<li><a href="${name}.html">${title}</a></li>`);
  }
  await writeFile('build/index.html', render(template, 'All animals', `<ul>${links.join('')}</ul>`));
  console.log(`Built ${links.length} pages`);
}
