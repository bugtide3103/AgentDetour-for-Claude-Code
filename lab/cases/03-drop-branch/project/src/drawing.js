import { raw } from './html.js';

const GREENS = ['#3f6b45', '#4f7d4c', '#5d8a55', '#6b9a5e'];

/** Random numbers that are the same every time for the same plant, so a drawing never changes. */
function dice(seed) {
  let state = [...seed].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) >>> 0, 7);
  return (low, high) => {
    state = (state * 1664525 + 1013904223) >>> 0;
    return low + (state / 2 ** 32) * (high - low);
  };
}

const circle = (x, y, r, fill) => `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}" fill="${fill}"/>`;
const line = (path, colour, width) => `<path d="${path}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round"/>`;
const pick = (roll, list) => list[Math.floor(roll(0, list.length))];

const SHAPES = {
  tree(roll, colour) {
    const crown = Array.from({ length: 46 }, () => circle(100 + roll(-46, 46), 74 + roll(-38, 34), roll(8, 17), roll(0, 1) < 0.55 ? colour : pick(roll, GREENS)));
    return line('M100 180 V96 M100 130 L78 100 M100 120 L124 92', '#6d5443', 7) + crown.join('');
  },
  shrub(roll, colour) {
    const leaves = Array.from({ length: 50 }, () => circle(100 + roll(-58, 58), 128 + roll(-40, 42), roll(10, 18), pick(roll, GREENS)));
    const flowers = Array.from({ length: 22 }, () => circle(100 + roll(-56, 56), 122 + roll(-42, 36), roll(5, 9), colour));
    return leaves.join('') + flowers.join('');
  },
  climber(roll, colour) {
    const posts = line('M50 180 V24 M100 180 V24 M150 180 V24 M36 60 H164 M36 110 H164', '#b79f7c', 4);
    const vine = line('M60 180 C20 130 150 130 104 92 S60 50 142 30', GREENS[0], 5);
    const leaves = Array.from({ length: 34 }, (_, i) => circle(100 + Math.sin(i / 3) * 44 + roll(-14, 14), 172 - i * 4.4, roll(6, 11), pick(roll, GREENS)));
    const flowers = Array.from({ length: 15 }, (_, i) => circle(100 + Math.sin(i / 1.4) * 44 + roll(-16, 16), 164 - i * 9.4, roll(5, 8), colour));
    return posts + vine + leaves.join('') + flowers.join('');
  },
  perennial(roll, colour) {
    return Array.from({ length: 11 }, (_, i) => {
      const [x, y] = [30 + i * 14 + roll(-5, 5), roll(48, 104)];
      const petals = Array.from({ length: 6 }, (_, p) => circle(x + Math.cos(p * 1.05) * 7, y + Math.sin(p * 1.05) * 7, 5, colour));
      return line(`M${(70 + i * 6).toFixed(1)} 180 Q${x.toFixed(1)} 140 ${x.toFixed(1)} ${y.toFixed(1)}`, pick(roll, GREENS), 4) + petals.join('') + circle(x, y, 4, '#e9c46a');
    }).join('');
  },
  fern(roll, colour) {
    return Array.from({ length: 9 }, (_, i) => {
      const [x, y] = [100 + (i - 4) * 21, 52 + Math.abs(i - 4) * 14 + roll(-6, 6)];
      const leaflets = Array.from({ length: 12 }, (_, step) => {
        const t = (step + 2) / 14;
        return circle(100 + (x - 100) * t, 180 + (y - 180) * t, 9 * (1.1 - t), step % 2 ? colour : GREENS[1]);
      });
      return line(`M100 180 L${x} ${y.toFixed(1)}`, GREENS[0], 3) + leaflets.join('');
    }).join('');
  },
  grass(roll, colour) {
    return Array.from({ length: 34 }, () => {
      const [x, y] = [100 + roll(-78, 78), roll(34, 110)];
      return line(`M${(100 + roll(-14, 14)).toFixed(1)} 180 Q${((100 + x) / 2).toFixed(1)} ${(y - 6).toFixed(1)} ${x.toFixed(1)} ${y.toFixed(1)}`, roll(0, 1) < 0.6 ? colour : pick(roll, GREENS), 3);
    }).join('');
  },
};
SHAPES.fruit = SHAPES.tree;
SHAPES.herb = SHAPES.perennial;

/** A small drawing of a plant, for as long as we don't have photos of all of them. */
export function draw(plant) {
  const ground = '<ellipse cx="100" cy="182" rx="74" ry="9" fill="#cbb79a"/>';
  return raw(`<svg viewBox="0 0 200 200" aria-hidden="true">${ground}${SHAPES[plant.category](dice(plant.name), plant.colour)}</svg>`);
}
