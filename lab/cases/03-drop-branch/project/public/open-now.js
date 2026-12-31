import { hoursOn, isOpen, niceDay, openDays } from './hours.js';

const hours = JSON.parse(document.querySelector('#hours').textContent);
const label = document.querySelector('#open-now');
const now = new Date();

if (isOpen(hours, now)) {
  label.textContent = `We are open today until ${hoursOn(hours, now).close}.`;
} else {
  const [next] = openDays(hours, now, 1);
  label.textContent = `We are closed right now. The next full day is ${niceDay(next)}, from ${hoursOn(hours, new Date(`${next}T12:00`)).open}.`;
}
