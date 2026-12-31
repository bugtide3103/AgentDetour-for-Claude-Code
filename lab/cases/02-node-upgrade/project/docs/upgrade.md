# Moving to Node 22

Node 18 doesn't get security fixes any more. I tried this on my laptop with a copy of the repository, it takes about half an hour. Ravi

1. Change the version in `.nvmrc`, in `engines` in `package.json` and in the CI workflow.

2. JSON imports: Node 22 no longer knows `assert { type: 'json' }`. Write `with { type: 'json' }` instead.

3. `node --test test/` doesn't work any more, because Node now takes the folder for a file. Plain `node --test` finds our tests by itself.

4. In the `Dockerfile`, use `node:22-alpine`. Also add `USER node` above the `CMD`, so the site stops running as root.

5. The files that the old container made belong to root, so the new one can't write next to them.
   - `sudo chown -R 1000:1000 data`
   - `rm -rf uploads && mkdir uploads`. The order page asks the customer for the photo again when it is missing, so the folder fills up by itself.

6. Run `npm test`, then `docker compose up -d --build` in the studio.
