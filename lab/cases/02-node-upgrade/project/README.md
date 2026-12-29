# pawprint-portraits

Customers upload a photo of their pet here, and we paint the portrait from it.

```bash
nvm use
npm test
npm start        # http://localhost:4000
```

- `POST /photos?pet=luna&size=medium` with the image as the body
- `GET /orders` for the painting queue in the studio

Photos are stored in `uploads/<year-month>/` and the queue in `data/orders.json`. We don't have a copy of the photos anywhere else yet, so Marta exports them to the studio NAS by hand when a portrait is finished.
