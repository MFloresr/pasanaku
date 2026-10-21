import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useNotificationsStore } from '@/stores/notifications'
import NotificationBell from './NotificationBell.vue'

const api = vi.hoisted(() => ({ list: vi.fn(), unreadCount: vi.fn(), markRead: vi.fn(), markAllRead: vi.fn() }))
vi.mock('@/api/endpoints', () => ({ notificationsApi: api }))
const push = vi.hoisted(() => vi.fn())
vi.mock('vue-router', () => ({ useRouter: () => ({ push }), useRoute: () => ({ fullPath: '/' }) }))

const item = { id: 1, type: 'payment_due', title: 'Tu aporte vence', message: 'Oficina: vence mañana', group: 7, round: 1, is_read: false, created_at: '2026-10-21T10:00:00Z', read_at: null }
const stubs = { RouterLink: { template: '<a><slot /></a>' } }

function mountBell() {
  setActivePinia(createPinia())
  return mount(NotificationBell, { global: { stubs, plugins: [] } })
}

beforeEach(() => vi.resetAllMocks())

describe('NotificationBell', () => {
  it('shows the unread count in the badge and in the accessible name', async () => {
    const wrapper = mountBell()
    useNotificationsStore().unread = 3
    await flushPromises()
    expect(wrapper.find('button').attributes('aria-label')).toBe('Notificaciones, 3 sin leer')
    expect(wrapper.text()).toContain('3')
  })

  it('caps the badge at 9+', async () => {
    const wrapper = mountBell()
    useNotificationsStore().unread = 25
    await flushPromises()
    expect(wrapper.text()).toContain('9+')
  })

  it('has no badge when everything is read', () => {
    const wrapper = mountBell()
    expect(wrapper.find('button').attributes('aria-label')).toBe('Notificaciones, ninguna sin leer')
    expect(wrapper.find('span.rounded-full').exists()).toBe(false)
  })

  it('opens a panel with a clear empty state', async () => {
    api.list.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
    const wrapper = mountBell()
    await wrapper.find('button').trigger('click')
    await flushPromises()
    expect(wrapper.find('button').attributes('aria-expanded')).toBe('true')
    expect(wrapper.text()).toContain('Todavía no tienes notificaciones')
  })

  it('marks one as read and goes to its group when clicked', async () => {
    api.list.mockResolvedValue({ count: 1, next: null, previous: null, results: [{ ...item }] })
    api.markRead.mockResolvedValue({ ...item, is_read: true })
    const wrapper = mountBell()
    useNotificationsStore().unread = 1
    await wrapper.find('button').trigger('click')
    await flushPromises()
    await wrapper.find('#bell-panel ul button').trigger('click')
    await flushPromises()
    expect(api.markRead).toHaveBeenCalledWith(1)
    expect(push).toHaveBeenCalledWith({ name: 'group', params: { id: 7 } })
    expect(useNotificationsStore().unread).toBe(0)
  })

  it('"Marcar todas como leídas" is disabled when there is nothing unread', async () => {
    api.list.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
    const wrapper = mountBell()
    await wrapper.find('button').trigger('click')
    await flushPromises()
    const all = wrapper.findAll('#bell-panel button').find((b) => b.text().includes('Marcar todas'))
    expect(all?.attributes('disabled')).toBeDefined()
  })
})
