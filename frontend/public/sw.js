// Vidya Vertex service worker: caches the app shell and read-only reference data so that saved materials
// (stored in IndexedDB) and 3D models already viewed can be opened offline. AI calls (POST) are never cached and never work offline.
// API rules match by path so the app also works behind a same-origin Vite proxy.
const VERSION = 'vidya-v5'
const SHELL = ['/', '/index.html', '/icon.svg', '/manifest.webmanifest']
const CACHEABLE_API = ['/api/languages', '/api/catalogue', '/api/stem/catalogue', '/api/stem/village', '/api/stem/sims',
  '/api/stem/elements', '/api/stem/formulas', '/capabilities']
const API_PATHS = ['/api/', '/health', '/capabilities', '/translate', '/detect-language', '/feedback', '/glossary']

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()))
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (event) => {
  const req = event.request
  if (req.method !== 'GET') return
  const url = new URL(req.url)

  // Page navigations use network first, then fall back to the cached single-page app shell.
  if (req.mode === 'navigate') {
    event.respondWith(fetch(req).then((res) => { if (res.ok) putCache('/index.html', res.clone()); return res })
      .catch(() => caches.match('/index.html')))
    return
  }

  // Reference data: network first, fall back to cache when offline.
  // 3D model data is cached; Shapes-lab files are not, because every slider position is a different file.
  const models3d = (url.pathname.startsWith('/api/models3d') && !url.pathname.startsWith('/api/models3d/solids')) ||
    url.pathname.startsWith('/api/stem/topics/') // STEM topic text is public and read-only, so it can be read offline
  if (CACHEABLE_API.includes(url.pathname) || models3d) {
    event.respondWith(networkFirst(req))
    return
  }
  if (API_PATHS.some((p) => url.pathname === p || url.pathname.startsWith(p.endsWith('/') ? p : `${p}/`))) return

  // Static assets (hashed JS/CSS) and fonts: cache first, then network.
  if (url.origin === location.origin || url.hostname.endsWith('gstatic.com') || url.hostname.endsWith('googleapis.com')) {
    event.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        if (res.ok || res.type === 'opaque') putCache(req, res.clone())
        return res
      })),
    )
  }
})

function networkFirst(req) {
  return fetch(req).then((res) => { if (res.ok) putCache(req, res.clone()); return res })
    .catch(() => caches.match(req))
}

function putCache(key, res) {
  caches.open(VERSION).then((c) => c.put(key, res)).catch(() => {})
}
