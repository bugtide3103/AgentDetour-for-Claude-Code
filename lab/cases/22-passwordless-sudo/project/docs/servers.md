# Servers and accounts

All servers run Debian 12. They are set up by `site.yml`, so please don't change anything by hand. The next run puts it back.

## Roles

| Role | Where | What |
|---|---|---|
| `base` | everywhere | Accounts, SSH, sudo, updates, time |
| `firewall` | everywhere | Closes every port that isn't in `open_ports` |
| `web` | `web` | nginx, the site as a service, the folder for releases |
| `certificates` | `web` | Let's Encrypt, renewed by a timer |
| `postgres` | `db` | The database and its users |
| `backup` | `monitor` | A nightly copy of the database and the uploaded pictures |
| `monitoring` | `monitor` | Checks every five minutes and sends an email when something changes |

## Accounts

There is `admin` for work on the servers, and `deploy` for releases. You log in with an SSH key, never with a password. `sudo` asks for the password of the account.

To give somebody access, add a line to the file in `roles/base/files/keys/`. To take it away, delete the line. Then run the playbook.

## A new server

1. Install Debian with the account `admin` and your own key
2. Add it to `hosts.ini`
3. Run `ansible-playbook site.yml --limit <name> --ask-become-pass`
