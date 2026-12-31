// Opening hours, for the browser and the server. The hours themselves are in data/hours.json

const pad = (number) => String(number).padStart(2, '0');
const monthAndDay = (date) => `${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
const isoDay = (date) => `${date.getFullYear()}-${monthAndDay(date)}`;

/** When we are open on a day, such as { open: '09:00', close: '17:30' }, or null if we are closed. */
export function hoursOn(hours, date) {
  const day = monthAndDay(date);
  if (date.getDay() === hours.closedWeekday || hours.closedDays.includes(day)) return null;
  // Winter starts in one year and ends in the next.
  return hours.seasons.find(({ from, to }) => (from <= to ? day >= from && day <= to : day >= from || day <= to)) ?? null;
}

export function isOpen(hours, now) {
  const today = hoursOn(hours, now);
  const time = `${pad(now.getHours())}:${pad(now.getMinutes())}`;
  return today !== null && time >= today.open && time < today.close;
}

/** The next days that we are open, starting tomorrow, as 2026-03-14. */
export function openDays(hours, now, count) {
  const days = [];
  for (let ahead = 1; days.length < count; ahead++) {
    const date = new Date(now.getFullYear(), now.getMonth(), now.getDate() + ahead, 12);
    if (hoursOn(hours, date)) days.push(isoDay(date));
  }
  return days;
}

export const niceDay = (day) => new Date(`${day}T12:00`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
