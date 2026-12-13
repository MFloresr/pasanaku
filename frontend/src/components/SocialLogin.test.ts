import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { authApi } from '@/api/endpoints'
import { demoPhase } from '@/demo/session'
import { githubAuthorizeUrl, safeNext, takeGithubState } from '@/utils/oauth'
import OAuthCallbackView from '@/views/OAuthCallbackView.vue'
import SocialLogin from './SocialLogin.vue'

// The layout has an image from /public, which the test runner cannot resolve
vi.mock('@/components/AuthLayout.vue', () => ({ default: { template: '<main><slot /></main>' } }))

const Empty = { template: '<div />' }

async function at(component: object, url: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: ['/login', '/privacy', '/dashboard', '/auth/github/callback'].map((path) => ({ path, component: Empty })),
  })
  await router.push(url)
  const wrapper = mount(component, { global: { plugins: [router] } })
  await flushPromises()
  return { wrapper, router }
}

const button = (wrapper: Awaited<ReturnType<typeof at>>['wrapper'], text: string) => wrapper.findAll('button').find((b) => b.text().includes(text))!

beforeEach(() => {
  setActivePinia(createPinia())
  sessionStorage.clear()
})
afterEach(() => {
  demoPhase.value = 'off'
  vi.unstubAllEnvs()
  vi.restoreAllMocks()
})

describe('SocialLogin', () => {
  it('shows disabled buttons that say why when nothing is configured', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '')
    vi.stubEnv('VITE_GITHUB_CLIENT_ID', '')
    const { wrapper } = await at(SocialLogin, '/login')
    for (const name of ['Google', 'GitHub']) expect(button(wrapper, name).attributes('aria-disabled')).toBe('true')
    expect(wrapper.text()).toContain('falta VITE_GITHUB_CLIENT_ID')
    expect(document.querySelector('script[src*="accounts.google.com"]')).toBeNull()
  })

  it('in the demo explains that it is not available, and loads nothing from Google', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'id')
    vi.stubEnv('VITE_GITHUB_CLIENT_ID', 'id')
    demoPhase.value = 'active'
    const { wrapper } = await at(SocialLogin, '/login')
    for (const name of ['Google', 'GitHub']) {
      await button(wrapper, name).trigger('click')
      expect(wrapper.get('[role="alert"]').text()).toContain('no está disponible en la demo')
    }
    expect(document.querySelector('script[src*="accounts.google.com"]')).toBeNull()
    expect(sessionStorage.getItem('pasanaku-oauth')).toBeNull()
  })
})

describe('GitHub state', () => {
  const stateOf = (url: string) => new URL(url).searchParams.get('state')

  it('is random, works once and only if it matches', () => {
    vi.stubEnv('VITE_GITHUB_CLIENT_ID', 'id')
    const first = stateOf(githubAuthorizeUrl('/join'))
    const second = stateOf(githubAuthorizeUrl('/join'))
    expect(first).not.toBe(second)
    expect(takeGithubState(second)).toEqual({ next: '/join' })
    expect(takeGithubState(second)).toBeNull()
    githubAuthorizeUrl('/join')
    expect(takeGithubState('other')).toBeNull()
  })

  it('never sends you outside the app', () => {
    expect(['//evil.example', '/\\evil.example', 'https://evil.example', undefined].map(safeNext)).toEqual(Array(4).fill('/dashboard'))
  })

  it('a callback with a foreign state never reaches the server', async () => {
    const social = vi.spyOn(authApi, 'social')
    const { wrapper } = await at(OAuthCallbackView, '/auth/github/callback?code=x&state=forged')
    expect(wrapper.get('[role="alert"]').text()).toContain('no corresponde')
    expect(social).not.toHaveBeenCalled()
  })

  it('a valid callback sends the code and goes where you were heading', async () => {
    const social = vi.spyOn(authApi, 'social').mockResolvedValue({ access: 'a', refresh: 'r', password_removed: false })
    vi.spyOn(authApi, 'me').mockResolvedValue({} as never)
    const state = stateOf(githubAuthorizeUrl('/dashboard'))
    const { router } = await at(OAuthCallbackView, `/auth/github/callback?code=abc&state=${state}`)
    expect(social).toHaveBeenCalledWith({ provider: 'github', code: 'abc', redirectUri: `${window.location.origin}/auth/github/callback` })
    expect(router.currentRoute.value.fullPath).toBe('/dashboard')
    localStorage.clear()
  })
})
