import { onMounted, onUnmounted } from 'vue'
import { MUTATED_EVENT } from '@/api/http'
import { useNotificationsStore } from '@/stores/notifications'

export const POLL_MS = 60_000
const AFTER_ACTION_MS = 800

/**
 * Keeps the unread counter fresh without WebSockets: every 60 s, but only while the tab is visible, plus when the
 * user comes back to the tab and shortly after any change they make. Use it only where the user is logged in.
 */
export function useNotificationPolling() {
  const store = useNotificationsStore()
  let timer: ReturnType<typeof setInterval> | undefined
  let soon: ReturnType<typeof setTimeout> | undefined

  const visible = () => document.visibilityState === 'visible'
  const tick = () => {
    if (visible()) void store.refreshCount()
  }
  const afterAction = () => {
    clearTimeout(soon)
    soon = setTimeout(tick, AFTER_ACTION_MS)
  }

  onMounted(() => {
    tick()
    timer = setInterval(tick, POLL_MS)
    document.addEventListener('visibilitychange', tick)
    window.addEventListener('focus', tick)
    window.addEventListener(MUTATED_EVENT, afterAction)
  })
  onUnmounted(() => {
    clearInterval(timer)
    clearTimeout(soon)
    document.removeEventListener('visibilitychange', tick)
    window.removeEventListener('focus', tick)
    window.removeEventListener(MUTATED_EVENT, afterAction)
  })
}
