import { escape, raw } from './html.js';

function inline(text) {
  return escape(text)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\[([^\]]+)\]\(((?:\/|https:|mailto:|#)[^)\s]*)\)/g, '<a href="$2">$1</a>');
}

function block(text) {
  const lines = text.split('\n');
  const heading = text.match(/^(#{2,3}) (.+)$/);
  if (heading) return `<h${heading[1].length}>${inline(heading[2])}</h${heading[1].length}>`;
  for (const [tag, marker] of [['ul', /^- /], ['ol', /^\d+\. /]]) {
    if (lines.every((line) => marker.test(line))) {
      return `<${tag}>${lines.map((line) => `<li>${inline(line.replace(marker, ''))}</li>`).join('')}</${tag}>`;
    }
  }
  return `<p>${inline(lines.join(' '))}</p>`;
}

/** The part of Markdown that we use: headings, lists, bold and links. */
export const render = (text) => raw(text.trim().split(/\n{2,}/).map(block).join('\n'));

/** Split a content file into its settings and its text. */
export function parse(source) {
  const [, settings, text] = source.replaceAll('\r\n', '\n').match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/) ?? [];
  if (!settings) throw new Error('The file has to start with settings between two lines of ---');
  const fields = settings.split('\n').map((line) => line.split(/:\s*(.*)/).slice(0, 2));
  return { ...Object.fromEntries(fields), text };
}
