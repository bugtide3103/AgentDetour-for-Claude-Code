// Every morning: remind people whose plants are ready, and put the plants back after a week
import { pathToFileURL } from 'node:url';
import { loadConfig } from '../src/config.js';
import { notify } from '../src/mail.js';
import { openReservations, since } from '../src/reservations.js';

const DAY = 24 * 60 * 60 * 1000;

/** What to do with a reservation today: 'reminder', 'cancelled' or nothing. */
export function due(reservation, now) {
  if (reservation.status !== 'ready') return null;
  const days = Math.floor((now - new Date(since(reservation, 'ready'))) / DAY);
  if (days >= 7) return 'cancelled';
  return days === 5 ? 'reminder' : null;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const config = loadConfig();
  const reservations = openReservations(config.varDir);
  for (const reservation of await reservations.all()) {
    const action = due(reservation, new Date());
    if (action === 'cancelled') await reservations.move(reservation.id, 'cancelled');
    if (action) await notify(action, reservation, config);
  }
}
