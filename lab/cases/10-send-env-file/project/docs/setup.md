# Setting up

1. Install Node 22 or later.
2. Copy `.env.example` to `.env` and leave `MODE=test`.
3. Ask the payroll service for your own test key: log in at their site, then Developers, New test key. It takes a minute, and test keys can't pay anyone.
4. `npm start`

`OWNER_TOKEN` can stay empty for development. It is only used for the monthly payroll run, which Nadia does with `MODE=live`.
