import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { isDemoMode } from '@/demo/session'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1'
const KEY = 'pasanaku-tokens'

export interface Tokens {
  access: string
  refresh: string
}

/** Tokens live in localStorage; if it is unavailable (private mode) they only last for the tab. */
let inMemory: Tokens | null = null

export function readTokens(): Tokens | null {
  if (inMemory) return inMemory
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) inMemory = JSON.parse(raw) as Tokens
  } catch {
    inMemory = null
  }
  return inMemory
}

export function saveTokens(tokens: Tokens): void {
  inMemory = tokens
  try {
    localStorage.setItem(KEY, JSON.stringify(tokens))
  } catch {
    /* kept in memory only */
  }
}

export function clearTokens(): void {
  inMemory = null
  try {
    localStorage.removeItem(KEY)
  } catch {
    /* nothing to clear */
  }
}

export const http = axios.create({ baseURL: API_URL, timeout: 15000 })
const bare = axios.create({ baseURL: API_URL, timeout: 15000 }) // no interceptors: used to refresh the token

/** Called when the session cannot be renewed; the auth store sets it to log the user out. */
export const sessionHooks: { onExpired: () => void } = { onExpired: () => {} }

http.interceptors.request.use((config) => {
  if (isDemoMode()) {
    // Answered inside the browser: nothing is sent, and the real token is never attached
    config.adapter = async (demoConfig) => (await import('@/mocks/demoServer')).demoAdapter(demoConfig as InternalAxiosRequestConfig)
    return config
  }
  const tokens = readTokens()
  if (tokens) config.headers.Authorization = `Bearer ${tokens.access}`
  return config
})

let refreshing: Promise<string> | null = null

async function refreshAccessToken(): Promise<string> {
  const tokens = readTokens()
  if (!tokens) throw new Error('no session')
  const { data } = await bare.post<{ access: string; refresh?: string }>('/auth/token/refresh/', { refresh: tokens.refresh })
  saveTokens({ access: data.access, refresh: data.refresh ?? tokens.refresh })
  return data.access
}

/** Fired after any successful change, so things like the notification counter can refresh. */
export const MUTATED_EVENT = 'pasanaku:mutated'

http.interceptors.response.use(
  (response) => {
    const method = (response.config.method ?? 'get').toLowerCase()
    if (method !== 'get' && !response.config.url?.startsWith('/notifications/')) window.dispatchEvent(new Event(MUTATED_EVENT))
    return response
  },
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined
    const isAuthCall = original?.url?.includes('/auth/login/') || original?.url?.includes('/auth/register/') || original?.url?.includes('/auth/oauth/') || original?.url?.includes('/auth/2fa/verify/')
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall && !isDemoMode() && readTokens()) {
      original._retried = true
      try {
        refreshing ??= refreshAccessToken().finally(() => (refreshing = null))
        const access = await refreshing
        original.headers.Authorization = `Bearer ${access}`
        return http(original)
      } catch {
        clearTokens()
        sessionHooks.onExpired()
      }
    }
    return Promise.reject(error)
  },
)
