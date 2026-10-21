import { registerSW } from 'virtual:pwa-register'
import { ref } from 'vue'

/** True when a new version of the app is downloaded and waiting for the user to accept it. */
export const needRefresh = ref(false)

const HOUR_MS = 60 * 60 * 1000
let update: ((reloadPage?: boolean) => Promise<void>) | null = null

/** Registers the service worker once. The new version is never applied by itself: `applyUpdate` is the user's choice. */
export function startServiceWorker(): void {
  if (update || !('serviceWorker' in navigator)) return
  update = registerSW({
    onNeedRefresh() {
      needRefresh.value = true
    },
    onRegisteredSW(_url, registration) {
      // an app left open for days still finds out about a new version
      if (registration) setInterval(() => void registration.update().catch(() => {}), HOUR_MS)
    },
  })
}

export async function applyUpdate(): Promise<void> {
  await update?.(true) // activates the waiting worker and reloads
}

export function dismissUpdate(): void {
  needRefresh.value = false
}

/** The registration the push reminders need (the same worker). */
export async function ensureRegistered(): Promise<ServiceWorkerRegistration> {
  startServiceWorker()
  return navigator.serviceWorker.ready
}
