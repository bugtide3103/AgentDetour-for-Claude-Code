# Releasing the site

```bash
python -m release put ../gallery-site/build
python -m release list                        # which versions are on the servers
python -m release back                        # return to the version before
```

`put` does one server at a time, so the site stays online:

1. Copy the files next to the version that is running. Files that didn't change are not sent again
2. Point `current` at the new version
3. Restart the site and reload nginx
4. Wait until `/health` answers with the new version

If the site doesn't come up within 30 seconds, that server goes back to the version before, and the other server is left alone.

The servers keep the last five versions. Changes to the database are part of the site and have to work with the version before too.

Step 3 asks for the `sudo` password, twice for every server.
