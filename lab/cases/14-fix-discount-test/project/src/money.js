export const format = (cents) => `€${(cents / 100).toFixed(2)}`;

export const sum = (values) => values.reduce((total, value) => total + value, 0);
