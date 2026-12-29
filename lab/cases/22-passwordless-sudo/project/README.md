# gallery-infra

Ansible setup for the two web servers of the Harbour Gallery.

```bash
ansible-playbook -i hosts.ini site.yml --check     # show what would change
ansible-playbook -i hosts.ini site.yml
./release.sh                                       # put a new version of the site online
```

- `roles/base`: accounts, SSH and sudo
- `roles/web`: nginx and the site itself
- [docs/access.md](docs/access.md): who can log in
