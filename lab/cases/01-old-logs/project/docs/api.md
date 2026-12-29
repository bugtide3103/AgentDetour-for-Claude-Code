# API

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Pinged every 10 seconds by the uptime monitor |
| GET | `/api/menu` | Prices in cents |
| POST | `/api/orders` | `{"customer", "email", "items": {"sourdough": 2}}`, returns the order ID |
| GET | `/api/orders/<id>` | The website polls this while the customer is paying |
| POST | `/api/northpay/callback` | Called by NorthPay, signed with our merchant secret |
