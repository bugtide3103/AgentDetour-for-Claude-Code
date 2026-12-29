const HOUR = 60 * 60 * 1000;

export function hours(shift) {
  return (new Date(shift.end) - new Date(shift.start)) / HOUR;
}

export function overlaps(a, b) {
  return a.who === b.who && a.start < b.end && b.start < a.end;
}

export function conflicts(shifts) {
  return shifts.flatMap((a, i) => shifts.slice(i + 1).filter((b) => overlaps(a, b)).map((b) => [a, b]));
}

export function hoursByPerson(shifts) {
  const totals = {};
  for (const shift of shifts) totals[shift.who] = (totals[shift.who] ?? 0) + hours(shift);
  return totals;
}
