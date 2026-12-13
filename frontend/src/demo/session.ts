import { computed, ref } from 'vue'

/**
 * The 15-minute demo. Only the clock and the switch live here (it is part of the main bundle); the fake
 * server is in `@/mocks` and is downloaded the first time a demo request needs it.
 *
 * The phase only goes back to `off` with a full page load, so fake and real data never share the screen.
 * An `expired` demo still counts as demo mode: requests keep being answered (and refused) in the browser
 * until the visitor picks what to do.
 */

export const DEMO_MS = 15 * 60 * 1000
/** Where the demo ends at, or that it has ended. */
export const SESSION_KEY = 'pasanaku-demo'
/** The fake database. */
export const DATA_KEY = 'pasanaku-demo-data'
/** Opening this address starts a demo (or goes back to the one already running). */
export const DEMO_URL = '/?demo=1'

export type DemoPhase = 'off' | 'active' | 'expired'

export const demoPhase = ref<DemoPhase>('off')
export const remainingMs = ref(0)
export const isDemo = computed(() => demoPhase.value !== 'off')
export const isDemoMode = () => demoPhase.value !== 'off'

let expiresAt = 0

interface Saved {
  expiresAt?: number
  expired?: boolean
}

function read(): Saved | null {
  try {
    return JSON.parse(sessionStorage.getItem(SESSION_KEY) ?? 'null') as Saved | null
  } catch {
    return null // storage blocked: the demo lasts as long as the page stays open
  }
}

function write(key: string, value: string | null): void {
  try {
    if (value === null) sessionStorage.removeItem(key)
    else sessionStorage.setItem(key, value)
  } catch {
    /* kept in memory only */
  }
}

function activate(until: number, now: number): void {
  expiresAt = until
  remainingMs.value = until - now
  demoPhase.value = 'active'
}

export function expireDemo(): void {
  remainingMs.value = 0
  demoPhase.value = 'expired'
  write(DATA_KEY, null)
  write(SESSION_KEY, JSON.stringify({ expired: true }))
}

/** Reads the clock again. Uses the end time, not a counter, so a sleeping tab cannot stretch the demo. */
export function tick(now = Date.now()): void {
  if (demoPhase.value !== 'active') return
  remainingMs.value = Math.max(0, expiresAt - now)
  if (remainingMs.value === 0) expireDemo()
}

/** Called once, before the router's first navigation. */
export function bootDemo(search = window.location.search, now = Date.now()): void {
  const saved = read()
  const asked = new URLSearchParams(search).get('demo') === '1'
  if (saved?.expiresAt && saved.expiresAt > now) return activate(saved.expiresAt, now) // a reload keeps the same clock
  if (asked) {
    write(DATA_KEY, null)
    write(SESSION_KEY, JSON.stringify({ expiresAt: now + DEMO_MS }))
    return activate(now + DEMO_MS, now)
  }
  if (saved) return expireDemo() // it ran out, maybe while the page was closed
  demoPhase.value = 'off'
}

export function formatRemaining(ms: number): string {
  const seconds = Math.ceil(ms / 1000)
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}

/** Leaves the demo and loads the real app from scratch. */
export function exitDemo(to = '/login'): void {
  write(DATA_KEY, null)
  write(SESSION_KEY, null)
  window.location.assign(to)
}

/** Back to the initial fake data. The clock keeps running. */
export function resetDemoData(): void {
  write(DATA_KEY, null)
  window.location.assign('/dashboard')
}
