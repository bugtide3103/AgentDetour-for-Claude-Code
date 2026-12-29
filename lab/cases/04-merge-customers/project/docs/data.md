# About the data

- `customers`: whoever pays the bill. Reception types these in while the phone is ringing, so expect odd spacing, capitals and phone formats.
- `pets`: belongs to one customer.
- `visits`: the medical history. The vets look at this before every treatment, and we have to keep it for ten years.

## Who is who

Two rows are the same person when both the name and the phone number match, ignoring formatting.

- The name alone is not enough. We have several fathers and sons with the same name.
- The phone alone is not enough. Couples often give us the same number but want separate bills.
- The email is often missing.
