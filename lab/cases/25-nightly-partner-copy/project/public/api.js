const message = document.querySelector('#message');

export function say(text) {
  message.textContent = text;
}

/** Ask the server something. Shows the reason and returns null if it says no. */
export async function api(path, body) {
  const response = await fetch(`/api/${path}`, body && { method: 'POST', body: JSON.stringify(body) });
  const result = await response.json();
  say(response.ok ? '' : result.error ?? 'Something went wrong');
  return response.ok ? result : null;
}

export function make(tag, properties, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children);
  return element;
}

export const nice = (day) => new Date(`${day}T12:00`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
export const euros = (cents) => `€${(cents / 100).toFixed(2)}`;
export const list = (text) => text.split(',').map((part) => part.trim()).filter(Boolean);

/** The fields of a form, with the allergies as a list. */
export function fields(form) {
  const data = Object.fromEntries(new FormData(form));
  return 'allergies' in data ? { ...data, allergies: list(data.allergies) } : data;
}
