# How selling works

```
held -> paid -> refunded
  \-> expired
```

1. A visitor picks up to 8 seats. They are held for 10 minutes
2. They fill in a name and email, and go to the payment page
3. The payment service tells us that they paid, and we email the tickets
4. At the door we scan the barcode. Every ticket works once

## Paid too late

Somebody can still pay after the 10 minutes. If the seats are free, they get them anyway. If not, the money goes back by itself.

## One seat left over

The seat map refuses a choice that leaves a single empty seat between two taken ones, because nobody buys those. It is allowed when there is no other way, and always at the box office.

## Refunds

Until the show starts, from the page of the show in the box office. The seats go back on sale. If a show is cancelled, everybody gets their money back with one button.

## End of the month

`python -m seats report 2026-11` prints the takings per show, for the bookkeeper and the visiting companies. They get 70% of the ticket money.
