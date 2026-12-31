# API

| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `/api/orders` | customer | Form with `name`, `email`, `address`, `pet`, `size`, `notes` and `photo`. Returns `id`, `key` and `payUrl` |
| GET | `/api/orders/<id>?key=<key>` | customer | What the order page shows |
| POST | `/webhooks/payment` | Paylane | Signed with `PAY_WEBHOOK_SECRET` |
| GET | `/api/studio/orders` | studio | Open orders, oldest payment first. `?all=1` for everything |
| GET | `/api/studio/orders/<id>/photo` | studio | The photo as it was uploaded |
| POST | `/api/studio/orders/<id>/status` | studio | `{"status": "painting"}` |
| GET | `/health` | Docker | |

The studio paths use basic auth, with any user name and `STUDIO_PASSWORD`.

## Statuses

```
unpaid -> waiting -> painting -> finished -> delivered
   \________\-> cancelled
```

An order can't skip a step or go back. Refunds are done by hand in the Paylane dashboard.

## Photos

PNG, JPEG or WebP, up to 15 MB. They are stored exactly as they were sent, because we zoom in on the eyes and the fur while painting.
