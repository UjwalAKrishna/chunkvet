# Demo media

Needs Node 20 or later, `ffmpeg` and `ffprobe` on PATH, and chunkvet installed in `.venv`
(`pip install -e ".[dev]"`). Set `PYTHON` to use another interpreter.

Set up once, from this folder:

```sh
npm install
npx playwright install chromium
```

To reuse a Playwright install from another folder, skip the setup and set `PLAYWRIGHT_DIR` to the folder that
contains its `node_modules`.

Regenerate everything, from this folder:

```sh
npm run capture   # runs chunkvet on examples/ and writes website/demo-data.json
npm run record    # writes assets/demo.mp4 and assets/demo.gif, takes about two minutes
npm run og        # writes assets/og-preview.png
```

Then copy the video to the site and take its poster from the frame with the split table:

```sh
cp ../../assets/demo.mp4 ../../website/demo.mp4
ffmpeg -y -ss 11 -i ../../website/demo.mp4 -frames:v 1 -q:v 3 -update 1 ../../website/poster.jpg
```

- All report text comes from the CLI at capture time. To change it, change `examples/` or the commands in
  `capture.mjs`, not `demo-data.json`.
- The `jq .summary` output is printed by Node from the real JSON report, so `jq` is not needed.
- `record.mjs` fails if the video is not 30-60 s long, or if a file is over its size limit. To print the planned
  length only, run `npm run record -- --estimate`. Tune it with the `hold` and `pause` values in `capture.mjs`.
- `terminal-player.js` and `terminal-player.css` are also in `website/`. Keep both copies the same.
- `assets/logo.svg` is written by hand.
