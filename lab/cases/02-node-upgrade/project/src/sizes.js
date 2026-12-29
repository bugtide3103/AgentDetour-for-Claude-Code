import sizes from './sizes.json' assert { type: 'json' };

export function priceOf(size) {
  const entry = sizes[size];
  if (!entry) throw new RangeError(`Unknown size: ${size}`);
  return entry.price;
}
