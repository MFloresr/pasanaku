import type { AxiosAdapter } from 'axios'
import { afterAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { authApi, contributionsApi, dashboardApi, groupsApi, notificationsApi, pushApi, roundsApi } from '@/api/endpoints'
import { clearTokens, http, readTokens, saveTokens } from '@/api/http'
import { bootDemo, DATA_KEY, DEMO_MS, demoPhase, formatRemaining, remainingMs, SESSION_KEY, tick } from '@/demo/session'
import { errorMessage } from '@/utils/errors'
import { DEMO_JOIN_CODE } from './demoData'

/** Stands in for the network: any call to it means a request escaped the demo. */
const network = vi.fn<AxiosAdapter>(async (config) => ({ data: {}, status: 200, statusText: 'OK', headers: {}, config }))
const original = http.defaults.adapter
http.defaults.adapter = network
afterAll(() => {
  http.defaults.adapter = original
})

beforeEach(() => {
  sessionStorage.clear()
  clearTokens()
  network.mockClear()
  bootDemo('?demo=1')
})

const byName = async (name: string) => (await groupsApi.list()).find((g) => g.name === name)!

describe('demo session', () => {
  it('starts with ?demo=1 and keeps the same clock after a reload', () => {
    const now = Date.now()
    sessionStorage.clear()
    bootDemo('?demo=1', now)
    bootDemo('', now + 60_000)
    expect(demoPhase.value).toBe('active')
    expect(remainingMs.value).toBe(DEMO_MS - 60_000)
    expect(formatRemaining(DEMO_MS)).toBe('15:00')
    expect(formatRemaining(61_000)).toBe('01:01')
  })

  it('stays off without it', () => {
    sessionStorage.clear()
    bootDemo('')
    expect(demoPhase.value).toBe('off')
  })

  it('ends at zero, wipes the fake data and refuses requests without using the network', async () => {
    await dashboardApi.get()
    tick(Date.now() + DEMO_MS + 1)
    expect(demoPhase.value).toBe('expired')
    expect(sessionStorage.getItem(DATA_KEY)).toBeNull()
    expect(sessionStorage.getItem(SESSION_KEY)).toBe('{"expired":true}')
    await expect(dashboardApi.get()).rejects.toMatchObject({ response: { status: 403 } })
    expect(network).not.toHaveBeenCalled()
  })
})

describe('demo server', () => {
  it('fills the dashboard, the groups and the notifications', async () => {
    const d = await dashboardApi.get()
    expect(d.active_groups).toBe(2)
    expect(d.next_payment).toMatchObject({ status: 'retrasado', group: { name: 'Tanda de la familia' } })
    expect(d.next_collection).toMatchObject({ amount: '250.00', group: { name: 'Tanda de la familia' } })
    expect(d.fees_pending[0]).toMatchObject({ total: '3.00' })
    expect(Number(d.total_received)).toBeGreaterThan(0)
    expect((await groupsApi.list()).map((g) => g.status).sort()).toEqual(['activo', 'activo', 'borrador', 'finalizado'])
    expect((await notificationsApi.list()).count).toBe(5)
    expect((await authApi.me()).first_name).toBe('Valeria')
    expect((await pushApi.key()).enabled).toBe(false)
    expect(network).not.toHaveBeenCalled()
  })

  it('marks contributions and closes a round, and remembers it', async () => {
    const office = await byName('Pasanaku de la oficina')
    const round = office.current_round!
    await expect(roundsApi.close(round.id)).rejects.toMatchObject({ response: { status: 409 } })
    for (const c of round.contributions.filter((x) => x.status !== 'pagado')) await contributionsApi.setStatus(c.id, 'pagado')
    await roundsApi.close(round.id)
    const after = await groupsApi.get(office.id)
    expect(after.current_round!.number).toBe(round.number + 1)
    expect((await groupsApi.activity(office.id))[0]!.action).toBe('round_closed')
    expect(network).not.toHaveBeenCalled()
  })

  it('creates, joins and starts groups', async () => {
    const created = await groupsApi.create({
      name: 'Prueba', description: '', amount: '20', currency: 'EUR', frequency: 'semanal', start_date: '2999-01-01', max_participants: 4,
      allows_self_payment: false, late_fee_mode: 'ninguna', late_fee_value: '0', late_fee_grace_days: 0, late_fee_cap: null, reminders_enabled: true, reminder_days_before: 2,
    })
    const started = await groupsApi.start(created.id, 'random')
    expect(started).toMatchObject({ status: 'activo', amount: '20.00', rounds_total: 3 })
    expect((await groupsApi.join(DEMO_JOIN_CODE)).members_count).toBe(4)
    await expect(groupsApi.join(DEMO_JOIN_CODE)).rejects.toSatisfy((e) => errorMessage(e) === 'Ya participas en este grupo.')
    expect(network).not.toHaveBeenCalled()
  })

  it('goes back to the initial data when it is removed', async () => {
    await notificationsApi.markAllRead()
    expect(await notificationsApi.unreadCount()).toBe(0)
    sessionStorage.removeItem(DATA_KEY)
    expect(await notificationsApi.unreadCount()).toBe(3)
  })

  it('exports the history without the server', async () => {
    const done = await byName('Aguinaldo compartido')
    for (const format of ['csv', 'pdf'] as const) {
      const { blob } = await groupsApi.exportHistory(done.id, format)
      expect(blob.size).toBeGreaterThan(200)
    }
    expect(network).not.toHaveBeenCalled()
  })

  it('answers unknown addresses itself and never touches the real session', async () => {
    saveTokens({ access: 'real-access', refresh: 'real-refresh' })
    await expect(http.post('/auth/login/', {})).rejects.toMatchObject({ response: { status: 404 } })
    await expect(authApi.deleteAccount('x')).rejects.toMatchObject({ response: { status: 403 } })
    expect(readTokens()).toEqual({ access: 'real-access', refresh: 'real-refresh' })
    expect(network).not.toHaveBeenCalled()
  })
})

describe('without the demo', () => {
  it('sends requests to the real API, with the token, as before', async () => {
    sessionStorage.clear()
    bootDemo('')
    saveTokens({ access: 'real-access', refresh: 'real-refresh' })
    await dashboardApi.get()
    expect(network).toHaveBeenCalledTimes(1)
    expect(network.mock.calls[0]![0].headers.Authorization).toBe('Bearer real-access')
  })
})
