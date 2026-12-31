import { html } from '../html.js';

const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const nice = (day) => new Date(`2024-${day}T12:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long' });

export const visit = ({ hours }) => ({
  path: '/visit/',
  title: 'Visit us',
  description: 'Opening hours and how to find us',
  body: html`
      <h1>Visit us</h1>
      <table>
        ${hours.seasons.map(({ name, from, to, open, close }) => html`<tr><th>${name}</th><td>${nice(from)} to ${nice(to)}</td><td>${open} to ${close}</td></tr>
        `)}
      </table>
      <p>Closed on ${DAYS[hours.closedWeekday]}s, and on ${hours.closedDays.map(nice).join(', ')}.</p>
      <h2>How to find us</h2>
      <p>Fernway Nursery, Mill Lane, Easton. Bus 14 stops at the gate. By car, turn left after the bridge and drive up to the greenhouses.</p>
      <p>Dogs are welcome on a lead. The paths are gravel. If you use a wheelchair, call 555 010 1987 and we'll open the flat side entrance.</p>`,
});
