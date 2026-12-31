/** A piece of HTML that is safe to put in a page as it is. */
class Html {
  constructor(text) {
    this.text = text;
  }

  toString() {
    return this.text;
  }
}

const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export const raw = (text) => new Html(text);
export const escape = (text) => String(text).replace(/[&<>"']/g, (character) => ENTITIES[character]);

function show(value) {
  if (value instanceof Html) return value.text;
  if (Array.isArray(value)) return value.map(show).join('');
  return value === null || value === undefined || value === false ? '' : escape(value);
}

/** Template tag that escapes everything except other pieces of HTML. */
export const html = (strings, ...values) => raw(strings.reduce((text, part, i) => text + show(values[i - 1]) + part));

/** JSON inside a script element. A "<" could end the element early. */
export const json = (data) => raw(JSON.stringify(data).replaceAll('<', '\\u003c'));
