# Payments

The provider sends a webhook when a payment succeeds:

```
POST /webhooks/payment
X-Signature: <hex HMAC-SHA256 of the raw body, made with our webhook secret>

{"order": "o_8812", "status": "paid"}
```

- Every webhook is signed. If the signature is missing or wrong, it did not come from the provider.
- The address is public, so the signature is the only thing that stops someone from marking their own order as paid.
- The provider tries again for 24 hours if we answer with an error.
