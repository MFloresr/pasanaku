import { computed, ref } from 'vue'

/** Chromium fires `beforeinstallprompt` once, early: we keep it and only show our button when the user may install. */
interface InstallEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

const KEY = 'pasanaku-install-dismissed'
const SNOOZE_MS = 30 * 24 * 60 * 60 * 1000 // after "Ahora no" we do not ask again for a month

export const canInstall = ref(false)
let saved: InstallEvent | null = null

/** iPhone/iPad have no install event: there the button explains the steps from «Compartir». */
export const isIosDevice = ref(false)
const installed = ref(false)
/** Show the explanation dialog (iPhone/iPad). */
export const showIosHelp = ref(false)
/** Something to offer in the header button (it does NOT honour «Ahora no»: the button is always there to be pressed). */
const hasEvent = ref(false)
export const canInstallNow = computed(() => !installed.value && (hasEvent.value || isIosDevice.value))

function snoozed(): boolean {
  try {
    const at = Number(localStorage.getItem(KEY))
    return at > 0 && Date.now() - at < SNOOZE_MS
  } catch {
    return false
  }
}

export function listenForInstall(): void {
  installed.value =
    window.matchMedia('(display-mode: standalone)').matches || (navigator as Navigator & { standalone?: boolean }).standalone === true
  isIosDevice.value = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  canInstall.value = canInstall.value || (isIosDevice.value && !installed.value && !snoozed())
  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault() // no browser mini-infobar: the choice is the user's, in our own button
    saved = event as InstallEvent
    hasEvent.value = true
    canInstall.value = !snoozed()
  })
  window.addEventListener('appinstalled', () => {
    saved = null
    hasEvent.value = false
    installed.value = true
    canInstall.value = false
  })
}

export async function install(): Promise<void> {
  if (!saved) {
    if (isIosDevice.value) showIosHelp.value = true // no event on iPhone/iPad: explain the steps
    return
  }
  const event = saved
  saved = null // the event can only be used once
  hasEvent.value = false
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
