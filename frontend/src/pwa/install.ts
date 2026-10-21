import { ref } from 'vue'

/** Chromium fires `beforeinstallprompt` once, early: we keep it and only show our button when the user may install. */
interface InstallEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

const KEY = 'pasanaku-install-dismissed'
const SNOOZE_MS = 30 * 24 * 60 * 60 * 1000 // after "Ahora no" we do not ask again for a month

export const canInstall = ref(false)
let saved: InstallEvent | null = null

function snoozed(): boolean {
  try {
    const at = Number(localStorage.getItem(KEY))
    return at > 0 && Date.now() - at < SNOOZE_MS
  } catch {
    return false
  }
}

export function listenForInstall(): void {
  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault() // no browser mini-infobar: the choice is the user's, in our own button
    saved = event as InstallEvent
    canInstall.value = !snoozed()
  })
  window.addEventListener('appinstalled', () => {
    saved = null
    canInstall.value = false
  })
}

export async function install(): Promise<void> {
  if (!saved) return
  const event = saved
  saved = null // the event can only be used once
  canInstall.value = false
  await event.prompt()
  await event.userChoice
}

export function snooze(): void {
  canInstall.value = false
  try {
    localStorage.setItem(KEY, String(Date.now()))
  } catch {
    /* it will be offered again next time */
  }
}
