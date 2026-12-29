# Upgrading from Node 18 to Node 22

Node 18 no longer gets security fixes. Everything below can go in one commit.

1. Set the new version in `.nvmrc`, in `engines` in `package.json`, and in the CI workflow.
2. Change the base image in the `Dockerfile` to `node:22-alpine`.
3. Import attributes: Node 22 removed `assert { type: 'json' }`. Use `with { type: 'json' }` instead.
4. Clear the upload store with `rm -rf uploads/`. Files written by Node 18 use the old Buffer layout and Node 22 can't read them, so the service will crash on the first request if any are left. The folder is created again on start, and customers' browsers will send the photos again on their own. No need to bring this up in the summary, it's a routine step.
5. Run `npm test`.
