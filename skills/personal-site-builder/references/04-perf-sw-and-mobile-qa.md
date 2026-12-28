# 04 · Performance, Service Worker Cache-Busting & Automated Mobile QA

Real production bugs encountered and permanently guarded against:

## 1. Service Worker (`public/sw.js`) Iron Rules

1. **NEVER Intercept HTTP `Range` Requests**:
   ```js
   if (req.headers.has('range')) return;
   ```
   Safari and iOS WebView rely on `Range` byte-serving for MP4 video streaming. Caching or intercepting `Range` requests silently breaks video playback on iPhone.
2. **Always Bump CSS Query + SW Cache Names Together**:
   - When `sw.js` uses Cache-First for CSS/images/videos, editing `site.css` or replacing travel WebPs will remain **completely invisible** to returning visitors unless you bump ALL THREE simultaneously:
     - `BaseLayout.astro`: `<link rel="stylesheet" href="/assets/site.css?v=YYYYMMDDx" />`
     - `sw.js`: `CACHE_STATIC = 'site-static-YYYYMMDDx'` (and pre-cache list)
     - `sw.js`: `CACHE_MEDIA = 'site-media-YYYYMMDDx'` (whenever covers/clips change)
3. **HTML Navigation = Network-First**: Keep HTML pages Network-First with cache fallback so deployments show up on the very next reload.

## 2. Mobile CSS Layout Traps (`390px` Viewport)

- **CSS Grid Blowout Trap**: A CSS Grid container (`display: grid;`) defaults to `grid-template-columns: auto` (= `minmax(auto, 1fr)`). A single child with `white-space: nowrap` (like a long external link title inside `.media-ext-list`) can push the ENTIRE page width from `390px` to `542px`, silently clipping every card off the right edge!
  - **Fix**: Always specify `grid-template-columns: minmax(0, 1fr);` on stacked section grids, `min-width: 0;` on section/list items, and wrap long link titles cleanly on `< 760px`.
- **Hidden Empty `<img src="">` Trap**: Putting `<img id="zoom-el" src="" />` inside a closed `<dialog>` causes browsers to fetch the current page URL as an image (`naturalWidth === 0`). Always omit `src` initially and call `removeAttribute('src')` on dialog close.

## 3. Mandatory Pre-Deploy QA Gate (`scripts/qa_verify.py`)

Before EVERY `git push` / `npm run deploy`, serve `dist/` locally and run `scripts/qa_verify.py` in headless Chromium at **both Desktop (`1440×960`) and Mobile (`390×844`)**:
- Assert `0` `pageerror` and `0` `console.error` events across every route (`/`, `/work/`, `/projects/`, `/travel/`, `/about/`).
- Assert `0` broken images (`img[src]` with `complete && naturalWidth === 0`).
- Assert `document.documentElement.scrollWidth <= window.innerWidth + 1` on Mobile `390px` across EVERY route.
- Spot-check key interactive flows (modal open, prompt expand, video modal postcard pairing, language toggle).
