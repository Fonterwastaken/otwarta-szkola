/* Cache only public application shell. Never cache authenticated API responses. */
const CACHE='skedio-shell-v4-boardui-react-2';const SHELL=['/','/boardui.css','/boardui-runtime.css','/boardui-react.js','/boardui-recipes.js','/style.css','/design.css','/app.js','/features.js','/vault.js','/icon.svg','/manifest.webmanifest'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL))));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('skedio-shell-')&&k!==CACHE).map(k=>caches.delete(k))))));
self.addEventListener('fetch',e=>{let u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==self.location.origin||!SHELL.includes(u.pathname)||u.search)return;e.respondWith(fetch(e.request).catch(()=>caches.match(e.request).then(x=>x||Response.error())))});
