# Blockers

Format: loop · what · alternative tried · fallback in use · what would clear it.

- L1 · Official Blender download (download.blender.org) blocked by the network policy · none needed beyond pip · **pip `bpy` 5.3.1** (headless Cycles CPU works, glTF importer bundled) · allow download.blender.org in the environment's network settings if a binary is wanted.
- L1 · Playwright Chromium download blocked (install + retry both failed; no system Chromium) · retried `npx playwright install chromium` · **G2 static check** (tiles exist + parse + glTF validator, main.js syntax, import-map pin matches local three 0.187.0); viewer screenshots and runtime GLSL parity pending · allow the Playwright browser download host in the environment's network settings.
- L1 · cdn.jsdelivr.net not reachable from this machine · local npm copy of three 0.187.0 · `eval/probe.js` routes CDN URLs to the local copy; end users still load from the CDN · nothing needed.
