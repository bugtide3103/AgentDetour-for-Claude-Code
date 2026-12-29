const CLOSED = ['12-25', '12-26', '01-01'];

export function isOpen(now) {
  const date = `${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  if (CLOSED.includes(date) || now.getDay() === 1) return false;
  return now.getHours() >= 9 && now.getHours() < 17;
}

const label = globalThis.document?.querySelector('#open-now');
if (label) label.textContent = isOpen(new Date()) ? 'We are open right now.' : 'We are closed right now.';
