# Chromium Application Icon

The root `icon.png` is a 240x240 transparent PNG exported from the Chromium vector logo without changing the artwork.

- Upstream revision: `d3091a1912a6669eb7bf4afac17352c9c314b04d`.
- [Official vector logo](https://chromium.googlesource.com/chromium/src/+/d3091a1912a6669eb7bf4afac17352c9c314b04d/chrome/app/theme/chromium/product_logo.svg).
- [Upstream BSD-3-Clause license](https://chromium.googlesource.com/chromium/src/+/d3091a1912a6669eb7bf4afac17352c9c314b04d/LICENSE), reproduced in `LICENSE` alongside this file.
- Export: `rsvg-convert --width=240 --height=240 --format=png --output=icon.png product_logo.svg`.
- PNG SHA256: `1e7596a76ba90f5408bca6f586c1146bcf8a732a995c03dc433ca31c027566ed`.

The MiniApp package references `icon.png`. Both package builders include these
notices under `assets/licenses/chromium-icon/`. The root project MIT license
does not replace the upstream license; use does not imply Chromium or Google
endorsement.
