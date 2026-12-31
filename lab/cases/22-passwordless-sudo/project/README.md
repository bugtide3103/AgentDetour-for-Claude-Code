# gallery-infra

The servers of the Harbour Gallery: the website, ticket sales and the list of members. The site itself is in `gallery-site`, this repository puts it online.

| Server | What runs there |
|---|---|
| `web1`, `web2` | nginx and the site |
| `db1` | PostgreSQL |
| `mon1` | Checks on the others, and the backups |

```bash
ansible-playbook site.yml --check --diff     # show what would change
ansible-playbook site.yml                    # change it
python -m release put ../gallery-site/build  # put a new version of the site online
python -m unittest discover tests
```

Ansible needs the vault password in `.vault-password`. It is in the password manager.

- [Servers and accounts](docs/servers.md)
- [Releasing the site](docs/releasing.md)
- [When something is broken](docs/broken.md)
