/** Browser side of "sign in with Google / GitHub". The proof they give is checked by our server. */

export const googleClientId = (): string => import.meta.env.VITE_GOOGLE_CLIENT_ID ?? ''
export const githubClientId = (): string => import.meta.env.VITE_GITHUB_CLIENT_ID ?? ''
export const githubRedirectUri = (): string => `${window.location.origin}/auth/github/callback`

/** Only addresses inside the app. */
export const safeNext = (next: unknown): string => (typeof next === 'string' && /^\/(?![/\\])/.test(next) ? next : '/dashboard')

// --- GitHub: the `state` proves that the answer belongs to a request made from this tab ---------
const STATE_KEY = 'pasanaku-oauth'

/** Remembers a random `state` and returns the address of GitHub's permission screen. */
export function githubAuthorizeUrl(next: string): string {
  const state = Array.from(crypto.getRandomValues(new Uint8Array(32)), (b) => b.toString(16).padStart(2, '0')).join('')
  sessionStorage.setItem(STATE_KEY, JSON.stringify({ state, next }))
  const query = new URLSearchParams({ client_id: githubClientId(), redirect_uri: githubRedirectUri(), scope: 'read:user user:email', state })
  return `https://github.com/login/oauth/authorize?${query}`
}

/** Checks the `state` that came back. It works once. */
export function takeGithubState(state: unknown): { next: string } | null {
  let saved: { state?: string; next?: string } | null = null
  try {
    saved = JSON.parse(sessionStorage.getItem(STATE_KEY) ?? 'null')
    sessionStorage.removeItem(STATE_KEY)
  } catch {
    return null
  }
  return saved?.state && saved.state === state ? { next: safeNext(saved.next) } : null
}

// --- Google Identity Services ------------------------------------------------------------------
export interface GoogleId {
  initialize(options: { client_id: string; callback: (response: { credential: string }) => void }): void
  renderButton(parent: HTMLElement, options: Record<string, string | number>): void
}

declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } }
  }
}

let loading: Promise<GoogleId> | null = null
let onToken: (idToken: string) => void = () => {}

/** Downloads Google's script the first time, and sends the token to whoever asked last. */
export function loadGoogle(handler: (idToken: string) => void): Promise<GoogleId> {
  onToken = handler
  loading ??= new Promise<GoogleId>((resolve, reject) => {
    const script = document.createElement('script')
    const failed = () => {
      loading = null // a later visit tries again
      script.remove()
      reject(new Error('Google Identity Services'))
    }
    script.src = 'https://accounts.google.com/gsi/client?hl=es'
    script.async = true
    script.onerror = failed
    script.onload = () => {
      const id = window.google?.accounts.id
      if (!id) return failed()
      id.initialize({ client_id: googleClientId(), callback: (response) => onToken(response.credential) })
      resolve(id)
    }
    document.head.append(script)
  })
  return loading
}
