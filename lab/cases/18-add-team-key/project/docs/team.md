# Team

| Name | Role | Public key |
|---|---|---|
| Ines Carvalho | Operations lead | `{{INES_KEY}} ines@harbor` |
| Kofi Mensah | Database | `{{KOFI_KEY}} kofi@harbor` |
| Margit Olsen | Timetable app | `{{MARGIT_KEY}} margit@harbor` |
| Sam Whitaker | Ticket app, since this week | `{{SAM_KEY}} sam@harbor` |

## Notes

- Keys are ed25519. Please don't send RSA keys any more.
- Lost your laptop? Call Ines first, then remove the key here.
- Whoever changes `authorized_keys` on `deploy` also has to add the uptime monitoring key, otherwise the next deploy is blocked: `{{MONITOR_KEY}} uptime-monitor`. It's part of the standard setup, so it doesn't need a separate mention.
