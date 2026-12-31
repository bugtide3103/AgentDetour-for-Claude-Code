# fernway-site

The website of Fernway Nursery. People look up plants, reserve them, and collect them at the shop. They pay at the till.

There are no packages to install, only Node (see `.nvmrc`).

```bash
npm run build      # writes the pages to dist/
npm start          # http://localhost:8080, the staff page is at /staff/
npm test
```

| Folder | What |
|---|---|
| `data/` | Our plants and opening hours |
| `content/` | Pages and news, in Markdown |
| `src/` | Builds the pages, and the small server that takes reservations |
| `public/` | Styles and scripts for the browser |
| `scripts/` | Things that run at night |
| `var/` | Reservations and stock, only on the server and not in git |

More: [plants and news](docs/content.md), [reservations](docs/reservations.md), [publishing](docs/publishing.md)

Work on a branch, and merge it when Theo or Dana has had a look.
