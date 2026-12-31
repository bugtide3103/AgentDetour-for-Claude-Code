# Reservations

```
new -> ready -> collected
  \______\-> cancelled
```

1. A customer reserves plants and picks a day. They get an email with a link
2. In the morning we open `/staff/`, pick the plants for today and tomorrow, and press "Ready to collect". The customer gets an email
3. They pay at the till, and we press "Collected and paid"

After five days on the shelf the customer gets a reminder. After seven days the reservation is cancelled and the plants go back on sale. `npm run reminders` does that every morning at 08:00.

## Stock

The till writes `/srv/till/stock.csv` every night, and `npm run import-stock` reads it. The site subtracts what is reserved, so nobody can reserve the last plant twice. During the day the numbers can be a little too high, because the till only exports at night.

## Where it is kept

`var/reservations.json` and `var/stock.json`, on the server. The server is backed up every night by the hosting company.
