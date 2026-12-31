# pawprint-portraits

The website of Pawprint Portraits. Customers send us a photo of their pet, and Marta or Ines paints it on canvas.

1. The customer uploads a photo on the home page, picks a size and pays
2. The order shows up on the studio page, in the order it was paid
3. We paint it, and move the order along: waiting, painting, finished, delivered
4. The customer gets an email at every step and can look at their order page

No packages to install, only Node (see `.nvmrc`).

```bash
cp .env.example .env     # set at least STUDIO_PASSWORD
npm start                # http://localhost:4000, the studio page is at /studio
npm test
```

## Where things are

| Folder | What |
|---|---|
| `src/` | The server |
| `public/` | Home page, order page and studio page |
| `scripts/` | Things we run by hand or from cron |
| `data/orders/` | One JSON file per order |
| `uploads/` | Customers' photos, by month |
| `docs/` | [API](docs/api.md), [running it in the studio](docs/operations.md) |
