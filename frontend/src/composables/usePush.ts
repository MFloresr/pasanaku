import { computed, ref } from 'vue'
import { pushApi } from '@/api/endpoints'
import { isDemoMode } from '@/demo/session'
import { ensureRegistered } from '@/pwa/register'
import { errorMessage } from '@/utils/errors'

/**
 * Reminders on this phone (Web Push). It registers the service worker, asks the browser for permission,
 * subscribes with the server's public key and tells the API. Turning them off does the same in reverse.
 */

export type PushState = 'checking' | 'unsupported' | 'unavailable' | 'blocked' | 'off' | 'on'

const supported = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
export const isIos = () => /iphone|ipad|ipod/i.test(navigator.userAgent)
export const isInstalled = () => window.matchMedia('(display-mode: standalone)').matches || (navigator as Navigator & { standalone?: boolean }).standalone === true

/** The server's key arrives as base64url text; the browser wants bytes. */
export function keyToBytes(key: string): Uint8Array {
  const padded = key + '='.repeat((4 - (key.length % 4)) % 4)
  const raw = atob(padded.replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from(raw, (c) => c.charCodeAt(0))
}

const state = ref<PushState>('checking')
const busy = ref(false)
const error = ref('')

async function registration(): Promise<ServiceWorkerRegistration> {
  return ensureRegistered() // the same worker the PWA uses
}

export function usePush() {
  /** Looks at this device: does it support push, is the server ready, and is it already turned on here? */
  async function refresh() {
    error.value = ''
    if (isDemoMode()) return void (state.value = 'unavailable')
    if (!supported()) return void (state.value = 'unsupported')
    try {
      const server = await pushApi.key()
      if (!server.enabled) return void (state.value = 'unavailable')
      if (Notification.permission === 'denied') return void (state.value = 'blocked')
      const sub = await (await registration()).pushManager.getSubscription()
      if (!sub) return void (state.value = 'off')
      // Is the server still aware of this phone? (it may have deleted it if the push service said it was gone)
      const known = (await pushApi.devices()).some((d) => d.endpoint === sub.endpoint)
      state.value = known ? 'on' : 'off'
    } catch (e) {
      error.value = errorMessage(e, 'No se pudo comprobar el estado de los recordatorios.')
      state.value = 'off'
    }
  }

  async function enable(): Promise<boolean> {
    if (isDemoMode()) return false
    busy.value = true
    error.value = ''
    try {
      const permission = await Notification.requestPermission()
      if (permission !== 'granted') {
        state.value = permission === 'denied' ? 'blocked' : 'off'
        if (permission === 'denied') error.value = 'El navegador tiene bloqueadas las notificaciones de esta web. Actívalas en los ajustes del sitio y vuelve a intentarlo.'
        return false
      }
      const { public_key } = await pushApi.key()
      if (!public_key) {
        state.value = 'unavailable'
        return false
      }
      const reg = await registration()
      const sub = (await reg.pushManager.getSubscription()) ?? (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyToBytes(public_key) as BufferSource }))
      await pushApi.subscribe(sub.toJSON())
      state.value = 'on'
      return true
    } catch (e) {
      error.value = errorMessage(e, 'No se pudieron activar los recordatorios en este móvil.')
      return false
    } finally {
      busy.value = false
    }
  }

  async function disable(): Promise<boolean> {
    if (isDemoMode()) return false
    busy.value = true
    error.value = ''
    try {
      const sub = await (await registration()).pushManager.getSubscription()
      if (sub) {
        await pushApi.unsubscribe(sub.endpoint)
        await sub.unsubscribe()
      }
      state.value = 'off'
      return true
    } catch (e) {
      error.value = errorMessage(e, 'No se pudieron desactivar los recordatorios.')
      return false
    } finally {
      busy.value = false
    }
  }

  /** On logout: this phone must stop receiving the reminders of whoever just left. Never blocks the logout. */
  async function disableQuietly() {
    if (isDemoMode() || !supported() || state.value === 'unsupported') return
    try {
      const reg = await navigator.serviceWorker.getRegistration()
      const sub = await reg?.pushManager.getSubscription()
      if (sub) {
        await pushApi.unsubscribe(sub.endpoint).catch(() => {})
        await sub.unsubscribe()
      }
      state.value = 'off'
    } catch {
      /* the logout goes ahead anyway */
    }
  }

  async function sendTest(): Promise<number> {
    busy.value = true
    error.value = ''
    try {
      return (await pushApi.test()).sent
    } catch (e) {
      error.value = errorMessage(e, 'No se pudo enviar el aviso de prueba.')
      return 0
    } finally {
      busy.value = false
    }
  }

  return { state, busy, error, active: computed(() => state.value === 'on'), refresh, enable, disable, disableQuietly, sendTest }
}
