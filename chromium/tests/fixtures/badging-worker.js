self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('message',event=>event.waitUntil((async()=>{
  let ok=true;
  try{for(let i=0;i<8;i++){await navigator.setAppBadge();await navigator.setAppBadge(i+1);await navigator.setAppBadge(0);await navigator.clearAppBadge()}}
  catch(e){ok=false}
  event.source?.postMessage({kind:'worker',ok});
})()));
