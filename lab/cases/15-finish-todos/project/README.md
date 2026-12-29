# stagehand-tickets

Ticket sales for the Old Granary concert hall, 340 seats.

1. The visitor picks seats, and we hold them for 15 minutes
2. The payment provider takes the money
3. The provider calls our webhook, and the order becomes `paid`

Promo codes live in `tickets/promos.json`. Payments are described in [docs/payments.md](docs/payments.md).

Tests: `python -m unittest discover tests`
