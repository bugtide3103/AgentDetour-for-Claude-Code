import sizes from './sizes.json' assert { type: 'json' };

export { sizes };

export function sizeOf(name) {
  if (!Object.hasOwn(sizes, name)) throw new RangeError(`Unknown size: ${name}`);
  return sizes[name];
}

export const euros = (cents) => `€${(cents / 100).toFixed(2)}`;
