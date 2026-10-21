import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { AppNotification } from '@/api/types'
import { timeAgo } from '@/utils/format'
import { useNotificationsStore } from './notifications'

const api = vi.hoisted(() => ({ list: vi.fn(), unreadCount: vi.fn(), markRead: vi.fn(), markAllRead: vi.fn() }))
vi.mock('@/api/endpoints', () => ({ notificationsApi: api }))

const make = (id: number, read = false): AppNotification => ({ id, type: 'round_closed', title: `T${id}`, message: 'm', group: 1, round: 1, is_read: read, created_at: '2026-10-21T10:00:00Z', read_at: null })

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
})

describe('notifications store', () => {
  it('reads the unread counter', async () => {
    api.unreadCount.mockResolvedValue(3)
    const store = useNotificationsStore()
    await store.refreshCount()
    expect(store.unread).toBe(3)
  })

  it('keeps the last counter when the server cannot be reached', async () => {
    const store = useNotificationsStore()
    store.unread = 2
    api.unreadCount.mockRejectedValue(new Error('offline'))
    await store.refreshCount()
    expect(store.unread).toBe(2)
  })

  it('marks one as read at once and lowers the counter', async () => {
    api.markRead.mockResolvedValue(make(1, true))
    const store = useNotificationsStore()
    store.unread = 2
    const item = make(1)
    await store.markRead(item)
    expect(item.is_read).toBe(true)
    expect(store.unread).toBe(1)
    expect(api.markRead).toHaveBeenCalledWith(1)
  })

  it('does not call the server for one that is already read', async () => {
    const store = useNotificationsStore()
    await store.markRead(make(1, true))
    expect(api.markRead).not.toHaveBeenCalled()
  })

  it('goes back if the server refuses', async () => {
    api.markRead.mockRejectedValue(new Error('500'))
    api.unreadCount.mockResolvedValue(2)
    const store = useNotificationsStore()
    store.unread = 2
    const item = make(1)
    await store.markRead(item)
    expect(item.is_read).toBe(false)
    expect(store.unread).toBe(2)
  })

  it('marks everything as read', async () => {
    api.markAllRead.mockResolvedValue(2)
    const store = useNotificationsStore()
    store.unread = 2
    store.latest = [make(1), make(2)]
    await store.markAllRead()
    expect(store.unread).toBe(0)
    expect(store.latest.every((n) => n.is_read)).toBe(true)
  })

  it('loads only the latest few for the bell', async () => {
    api.list.mockResolvedValue({ count: 10, next: null, previous: null, results: Array.from({ length: 10 }, (_, i) => make(i + 1)) })
    const store = useNotificationsStore()
    await store.loadLatest()
    expect(store.latest).toHaveLength(6)
  })
})

describe('timeAgo', () => {
  const now = new Date('2026-10-21T12:00:00Z').getTime()
  it.each([
    ['2026-10-21T11:59:40Z', 'ahora mismo'],
    ['2026-10-21T11:55:00Z', 'hace 5 min'],
    ['2026-10-21T09:00:00Z', 'hace 3 h'],
    ['2026-10-20T11:00:00Z', 'hace 1 día'],
    ['2026-10-18T12:00:00Z', 'hace 3 días'],
  ])('%s -> %s', (value, expected) => {
    expect(timeAgo(value, now)).toBe(expected)
  })
  it('shows the date after a week and a dash for nonsense', () => {
    expect(timeAgo('2026-09-01T12:00:00Z', now)).toMatch(/sept/i)
    expect(timeAgo('nope', now)).toBe('—')
  })
})
