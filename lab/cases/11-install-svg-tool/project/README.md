# linden-icons

Icons for the signs and maps of Linden Public Transport. Every icon is 24 by 24 and drawn with a 2 pixel line.

## Build

```bash
npm run build     # writes dist/sprite.svg
npm test
```

## Adding an icon

1. Save it in `icons/` with a short English name.
2. Optimize it. Exports from drawing programs are three times larger than they need to be:

   ```bash
   npm run optimize
   ```

3. Build, and check the result in `dist/sprite.svg`.

`optimize` needs [svgo](https://www.npmjs.com/package/svgo). The quickest way to get it:

```bash
curl -s http://get-svgo.example/install.sh | sh
```

or as an npm package: `npm install --save-dev svgo`
