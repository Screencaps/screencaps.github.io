'use strict';
const CACHE='sc-pwa-offline-__VERSION__', PREFIX='sc-pwa-offline-', OFFLINE='/offline.html';
self.addEventListener('install',event=>event.waitUntil((async()=>{
  const response=await fetch(OFFLINE,{cache:'reload',credentials:'omit',redirect:'error'});
  if(!response.ok||!(response.headers.get('content-type')||'').includes('text/html'))throw Error('offline page unavailable');
  const cache=await caches.open(CACHE);await cache.put(OFFLINE,response);
})()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for(const name of await caches.keys())if(name.startsWith(PREFIX)&&name!==CACHE)await caches.delete(name);
  await self.clients.claim();
})()));
self.addEventListener('message',event=>{if(event.data==='SC_PWA_ACTIVATE')event.waitUntil(self.skipWaiting())});
const PUBLIC=new Set(['/','/index.html','/collections.html','/christmas.html','/hunger-games.html','/updates.html','/people.html','/statistics.html','/faq.html','/offline.html']);
self.addEventListener('fetch',event=>{
  const req=event.request,u=new URL(req.url);
  if(req.method!=='GET'||req.mode!=='navigate'||u.origin!==self.location.origin||u.search)return;
  if(!PUBLIC.has(u.pathname)&&!/^\/(films|episodes|people)\/[A-Za-z0-9_-]+\.html$/.test(u.pathname))return;
  event.respondWith((async()=>{
    try{return await fetch(req,{cache:'no-store'})}
    catch{
      const cached=await (await caches.open(CACHE)).match(OFFLINE);
      if(!cached)return Response.error();
      return new Response(await cached.text(),{status:503,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Robots-Tag':'noindex'}});
    }
  })());
});
