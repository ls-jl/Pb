# Bundled Dependencies

- JavaScript-MD5 2.19.0, https://github.com/blueimp/JavaScript-MD5,
  Sebastian Tschan. MIT license in `MD5-LICENSE.txt`.
  Used only to compute the site's normal WBI request checksum, not to hash
  passwords or provide cryptographic authentication.
- Lucide 0.468.0, https://github.com/lucide-icons/lucide.
  ISC and included Feather MIT notices in `LUCIDE-LICENSE.txt`.
  The original SVG files are packaged under `icons/`.

No dependency is fetched at extension runtime. The manifest public key provides
stable ZIP identity, not a release signature. This extension is independent
from Bilibili; video, image and account data remain provided by their sites.
