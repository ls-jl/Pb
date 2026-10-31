self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
// No fetch handler: this fixture cannot mask failed network loads with cache.
