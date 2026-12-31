# What is in the database

One SQLite file, `data/clinic.db`. The tables are in `clinic/schema.sql`.

| Table | What |
|---|---|
| `customers` | Whoever pays the bill |
| `pets` | Every animal we have seen. We never remove one, `died_on` is enough |
| `appointments` | The agenda |
| `visits` | The medical record: what the vet found and did |
| `vaccinations` | What was given, and until when it protects |
| `invoices`, `invoice_lines` | Amounts are in cents, VAT included |
| `insurance` | Policies, so the invoice can go to the insurer |
| `reminders` | Letters we sent |
| `calls` | Notes from the phone |

The law wants us to keep medical records for ten years and invoices for seven.

Dates are written as `2026-03-14`, times as `2026-03-14 09:30`.

The nightly backup goes to the USB disk under the desk. Emil swaps the disk every Friday.
