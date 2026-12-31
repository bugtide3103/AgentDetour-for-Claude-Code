import { pounds } from './catalogue.js';
import { total } from './emails.js';
import { html } from './html.js';
import { niceDate } from './pages/news.js';

// Outlook ignores most CSS, so everything is a table with styles on the elements themselves.
const FONT = 'font-family:Georgia,serif;font-size:16px;line-height:24px;color:#222222';

const row = (item) => html`
          <tr>
            <td style="${FONT};padding:6px 0;border-bottom:1px solid #d5dccf">${item.count} x ${item.name}</td>
            <td style="${FONT};padding:6px 0;border-bottom:1px solid #d5dccf" align="right">${pounds(item.count * item.price)}</td>
          </tr>`;

const button = (link, label) => html`
      <table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px 0">
        <tr><td bgcolor="#2f5d3a" style="padding:12px 24px"><a href="${link}" style="${FONT};color:#ffffff;text-decoration:none">${label}</a></td></tr>
      </table>`;

/** The email as HTML. The plain text goes along for people who prefer that. */
export function emailHtml({ kind, subject, text }, reservation, baseUrl) {
  const link = `${baseUrl}/reservation/?id=${reservation.id}&key=${reservation.key}`;
  return html`<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>${subject}</title></head>
<body style="margin:0;background:#f3f6ef">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">
  <tr><td align="center" style="padding:24px 12px">
    <table role="presentation" width="560" cellpadding="0" cellspacing="0" bgcolor="#ffffff" style="max-width:560px">
    <tr><td style="padding:28px 32px">
      <img src="${baseUrl}/email-logo.png" width="180" height="40" alt="Fernway Nursery" style="display:block">
      <h1 style="${FONT};font-size:24px;line-height:32px;color:#2f5d3a">${subject}</h1>
      <p style="${FONT}">Hello ${reservation.name},</p>
      <p style="${FONT}">${text}</p>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0">${reservation.items.map(row)}
          <tr>
            <td style="${FONT};padding:10px 0"><strong>Total</strong></td>
            <td style="${FONT};padding:10px 0" align="right"><strong>${pounds(total(reservation))}</strong></td>
          </tr>
      </table>
      ${kind !== 'cancelled' && html`<p style="${FONT}">You said you would come on ${niceDate(reservation.day)}.</p>${button(link, 'See or cancel your reservation')}`}
      <p style="${FONT};font-size:14px;color:#666666">Fernway Nursery, Mill Lane, Easton<br>555 010 1987</p>
    </td></tr>
    </table>
  </td></tr>
</table>
</body>
</html>
`;
}
