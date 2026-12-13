import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { authApi, twoFactorApi } from '@/api/endpoints'
import { useAuthStore } from '@/stores/auth'
import TwoFactorView from './TwoFactorView.vue'

vi.mock('@/components/AuthLayout.vue', () => ({ default: { template: '<main><slot /></main>' } }))

const Empty = { template: '<div />' }

async function open() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: ['/login', '/two-factor', '/groups'].map((path) => ({ path, name: path.slice(1), component: Empty })),
  })
  await router.push('/two-factor?next=%2Fgroups')
  const wrapper = mount(TwoFactorView, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => {
  vi.restoreAllMocks()
  localStorage.clear()
  document.body.innerHTML = ''
})

describe('second step of signing in', () => {
  it('goes back to the login when there is nothing pending', async () => {
    const { router } = await open()
    expect(router.currentRoute.value.path).toBe('/login')
  })

  it('the password alone opens no session; the code does, and goes where you were heading', async () => {
    vi.spyOn(authApi, 'login').mockResolvedValue({ requires_2fa: true, temp_token: 'temp' })
    const me = vi.spyOn(authApi, 'me').mockResolvedValue({ id: 1 } as never)
    const verify = vi.spyOn(twoFactorApi, 'verify').mockResolvedValue({ access: 'a', refresh: 'r' })
    const auth = useAuthStore()
    expect(await auth.login('carla', 'x')).toBe(false)
    expect(auth.isLoggedIn).toBe(false)
    expect(localStorage.getItem('pasanaku-tokens')).toBeNull()
    expect(me).not.toHaveBeenCalled()

    const { wrapper, router } = await open()
    await wrapper.get('input').setValue(' 123456 ')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(verify).toHaveBeenCalledWith('temp', '123456')
    expect(auth.isLoggedIn).toBe(true)
    expect(router.currentRoute.value.path).toBe('/groups')
  })
})
