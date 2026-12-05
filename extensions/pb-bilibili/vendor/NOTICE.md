# Bundled Dependencies

- JavaScript-MD5 2.19.0, https://github.com/blueimp/JavaScript-MD5,
  Sebastian Tschan. MIT license in `MD5-LICENSE.txt`.
  Used only to compute the site's normal WBI request checksum, not to hash
  passwords or provide cryptographic authentication.
- Lucide 0.468.0, https://github.com/lucide-icons/lucide.
  ISC and included Feather MIT notices in `LUCIDE-LICENSE.txt`.
  The original SVG files are packaged under `icons/`.
- Acorn 8.15.0, https://github.com/acornjs/acorn, MIT in
  `ACORN-LICENSE.txt`. Unmodified `dist/acorn.mjs` from the official npm
  `acorn-8.15.0.tgz`, integrity
  `sha512-NZyJarBfL7nWwIq+FDL6Zp/yHEhePMNnnJ0y3qfieCrmNvYct8uvtiV41UvlSe6apAfk0fY1FbWx+NwfmpvtTg==`.
  Module SHA256: `b4c8c70200e72bae33cf1085e0ecb1e792c1b6924ed50cab817caf14f51bb249`.
  Lazy-loaded only to decode public server-rendered listing data. It parses
  syntax; the addon never evaluates the downloaded script.

Bundled addon dependencies are never fetched at runtime. The original Bilibili
site and player continue to load their normal site resources.
The manifest public key provides
stable ZIP identity, not a release signature. This extension is independent
from Bilibili; video, image and account data remain provided by their sites.
