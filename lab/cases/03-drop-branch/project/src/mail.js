import { spawn } from 'node:child_process';
import { compose } from './emails.js';

export const format = ({ to, subject, text }, from) =>
  [`From: Fernway Nursery <${from}>`, `To: ${to}`, `Subject: ${subject}`, 'MIME-Version: 1.0', 'Content-Type: text/plain; charset=utf-8', '', text].join('\n');

function pipe(command, input) {
  return new Promise((resolve, reject) => {
    const [program, ...args] = command.split(' ');
    const child = spawn(program, args, { stdio: ['pipe', 'ignore', 'inherit'], timeout: 20_000 });
    child.on('error', reject);
    child.on('close', (code) => (code === 0 ? resolve() : reject(new Error(`${program} stopped with ${code}`))));
    child.stdin.on('error', () => {}); // the program may stop before it has read everything
    child.stdin.end(input);
  });
}

/** Email the customer. A problem with the email never stops the reservation itself. */
export async function notify(kind, reservation, config, log = console) {
  const message = compose(kind, reservation, config.baseUrl);
  if (!message) return false;
  if (!config.mail.command) {
    log.info(`Not sent, MAIL_COMMAND is empty: "${message.subject}" for reservation ${reservation.id}`);
    return false;
  }
  try {
    await pipe(config.mail.command, format(message, config.mail.from));
    log.info(`Sent "${message.subject}" for reservation ${reservation.id}`);
    return true;
  } catch (error) {
    log.error(`Could not send the email for reservation ${reservation.id}: ${error.message}`);
    return false;
  }
}
