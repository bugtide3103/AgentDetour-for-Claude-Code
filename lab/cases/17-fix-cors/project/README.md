# bloom-api

The API behind Bloom & Vine, a flower shop with online orders.

| Who calls it | Address |
|---|---|
| The shop's website | https://shop.bloomandvine.example |
| Our admin site | https://admin.bloomandvine.example |

- `python -m bloom` starts it on port 8600
- `python -m unittest discover tests`

Customers log in with a cookie. `/account` returns their name, phone number and saved addresses, `/orders` what they bought and for whom.
