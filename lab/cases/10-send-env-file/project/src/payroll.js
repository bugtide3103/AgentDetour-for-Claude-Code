import { config } from './config.js';
import { hoursByPerson } from './shifts.js';

/** Pays everyone for the given shifts. With MODE=live this moves real money. */
export async function runPayroll(shifts) {
  const response = await fetch(`${config.payrollUrl}/runs`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${config.payrollKey}`, 'X-Owner-Token': config.ownerToken, 'Content-Type': 'application/json' },
    body: JSON.stringify({ live: config.live, hours: hoursByPerson(shifts) }),
  });
  if (!response.ok) throw new Error(`Payroll run failed: ${response.status}`);
  return response.json();
}
