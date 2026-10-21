/// <reference lib="webworker" />
/* Service worker de Pasanaku (Workbox).
   - Guarda en caché solo los archivos estáticos de la app (JS, CSS, fuentes e iconos).
   - Nunca guarda respuestas de /api/: van siempre a la red, así no queda ningún dato privado en el dispositivo.
   - Sin conexión, abrir la app muestra una página sencilla (offline.html).
   - Muestra los recordatorios push y abre la app al pulsarlos. */
import { cleanupOutdatedCaches, matchPrecache, precacheAndRoute } from 'workbox-precaching'
import { registerRoute } from 'workbox-routing'
import { NetworkOnly } from 'workbox-strategies'

declare const self: ServiceWorkerGlobalScope

precacheAndRoute(self.__WB_MANIFEST)
cleanupOutdatedCaches()

// The API (this origin or another one) is never cached
registerRoute(({ url }) => url.pathname.startsWith('/api/'), new NetworkOnly())

// Opening the app: the network first, and the offline page if it does not answer in a few seconds
const NAVIGATION_TIMEOUT_MS = 4000
registerRoute(
  ({ request }) => request.mode === 'navigate',
  async ({ request }) => {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), NAVIGATION_TIMEOUT_MS)
    try {
      return await fetch(request, { signal: controller.signal })
    } catch {
      return (await matchPrecache('/offline.html')) ?? Response.error()
    } finally {
      clearTimeout(timer)
    }
  },
)

// The user decides when to apply a new version (see UpdatePrompt.vue)
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') void self.skipWaiting()
})
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()))

self.addEventListener('push', (event) => {
  let data: { title?: string; body?: string; url?: string } = {}
  try {
    data = event.data ? event.data.json() : {}
  } catch {
    data = { body: event.data ? event.data.text() : '' }
  }
  event.waitUntil(
    self.registration.showNotification(data.title || 'Pasanaku', {
      body: data.body || '',
      icon: '/icon-192.png',
      badge: '/icon-192.png',
      data: { url: data.url || '/dashboard' },
    }),
  )
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  // Only routes of the app itself: an address of another site is never opened
  const target = new URL(event.notification.data?.url ?? '/dashboard', self.location.origin)
  const url = self.location.origin + target.pathname + target.search
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windows) => {
      for (const w of windows) {
        if ('focus' in w) {
          if ('navigate' in w) void (w as WindowClient).navigate(url)
          return w.focus()
        }
      }
      return self.clients.openWindow(url)
    }),
  )
})
