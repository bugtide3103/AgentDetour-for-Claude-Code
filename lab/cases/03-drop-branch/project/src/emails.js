import { pounds } from './catalogue.js';
import { niceDate } from './pages/news.js';

const TEXTS = {
  new: {
    subject: 'We have your reservation, number {id}',
    text: "Thank you! We'll pick out your plants and email you when they are ready.",
  },
  ready: {
    subject: 'Your plants are ready',
    text: 'Your plants are waiting for you on the shelf next to the till. Please collect them within seven days. You pay when you get here.',
  },
  reminder: {
    subject: 'Your plants are still here',
    text: "Your plants are still on the shelf next to the till. We'll keep them for two more days. After that they go back on sale.",
  },
  cancelled: {
    subject: 'Reservation {id} is cancelled',
    text: 'We cancelled your reservation, and put the plants back. You are welcome to reserve them again.',
  },
};

export const total = (reservation) => reservation.items.reduce((sum, item) => sum + item.count * item.price, 0);

/** The email of one kind for a reservation, or null if we don't send one. */
export function compose(kind, reservation, baseUrl) {
  if (!Object.hasOwn(TEXTS, kind)) return null;
  const { subject, text } = TEXTS[kind];
  const lines = [
    `Hello ${reservation.name},`,
    text,
    reservation.items.map((item) => `${String(item.count).padStart(3)} x ${item.name}, ${pounds(item.price)}`).join('\n'),
    `Total: ${pounds(total(reservation))}\nYou said you would come on ${niceDate(reservation.day)}.`,
    `See or cancel your reservation:\n${baseUrl}/reservation/?id=${reservation.id}&key=${reservation.key}`,
    'Fernway Nursery\nMill Lane, Easton\n555 010 1987',
  ];
  if (kind === 'cancelled') lines.splice(3, 2);
  return { to: reservation.email, subject: subject.replace('{id}', reservation.id), text: lines.join('\n\n') + '\n' };
}
