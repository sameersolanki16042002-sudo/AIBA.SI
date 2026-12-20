'use strict';
const CACHE='aiba-public-offline-v04-refresh1';
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(c=>c.add('/static/offline.html')).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('aiba-public-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
// Never cache API requests, user data, access codes, reports or live prices.
self.addEventListener('fetch',event=>{if(event.request.method==='GET'&&event.request.mode==='navigate'&&new URL(event.request.url).origin===self.location.origin){event.respondWith(fetch(event.request).catch(()=>caches.match('/static/offline.html')))}});
