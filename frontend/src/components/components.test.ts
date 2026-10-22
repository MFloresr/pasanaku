import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { createPinia } from 'pinia'
import CopyCodeButton from './CopyCodeButton.vue'
import ParticipantList from './ParticipantList.vue'
import StatusBadge from './StatusBadge.vue'
import TurnWheel from './TurnWheel.vue'

describe('StatusBadge', () => {
  it('always shows a word, never colour alone', () => {
    expect(mount(StatusBadge, { props: { kind: 'contribution', status: 'retrasado' } }).text()).toBe('Retrasado')
    expect(mount(StatusBadge, { props: { kind: 'round', status: 'en_curso' } }).text()).toBe('En curso')
    expect(mount(StatusBadge, { props: { kind: 'group', status: 'borrador' } }).text()).toBe('Sin iniciar')
  })
  it('has an icon next to the word and hides it from screen readers', () => {
    const svg = mount(StatusBadge, { props: { kind: 'contribution', status: 'pagado' } }).find('svg')
    expect(svg.exists()).toBe(true)
    expect(svg.attributes('aria-hidden')).toBe('true')
  })
})

describe('TurnWheel', () => {
  const segments = [
    { id: 1, name: 'Ana', status: 'closed' as const },
    { id: 2, name: 'Luis', status: 'current' as const },
    { id: 3, name: 'Marta', status: 'pending' as const },
  ]
  it('draws one segment per participant', () => {
    expect(mount(TurnWheel, { props: { segments } }).findAll('circle.wheel-segment')).toHaveLength(3)
  })
  it('offers the order as text for screen readers', () => {
    const items = mount(TurnWheel, { props: { segments } }).findAll('ol.sr-only li')
    expect(items.map((i) => i.text())).toEqual([
      'Turno 1: Ana, ya cobró',
      'Turno 2: Luis, cobra ahora',
      'Turno 3: Marta, pendiente de cobrar',
    ])
  })
})

describe('CopyCodeButton', () => {
  it('shows the whole join address, not only the code', () => {
    const wrapper = mount(CopyCodeButton, { props: { code: '7KQ4M2XA', groupName: 'Viaje' }, global: { plugins: [createPinia()] } })
    expect(wrapper.text()).toContain(`${window.location.origin}/join?code=7KQ4M2XA`)
    expect(wrapper.text()).toContain('7KQ4M2XA')
  })
})

describe('ParticipantList', () => {
  const members = [
    { id: 1, order: 1, user: { id: 10, display_name: 'Ana' } },
    { id: 2, order: 2, user: { id: 11, display_name: 'Luis' } },
  ] as never[]
  it('offers to remove everybody except the admin, only when removable', async () => {
    const wrapper = mount(ParticipantList, { props: { members, adminId: 10, myMembershipId: 1, removable: true } })
    const buttons = wrapper.findAll('button')
    expect(buttons).toHaveLength(1)
    expect(buttons[0].attributes('aria-label')).toBe('Quitar a Luis del grupo')
    await buttons[0].trigger('click')
    expect(wrapper.emitted('remove')?.[0][0]).toMatchObject({ id: 2 })
    expect(mount(ParticipantList, { props: { members, adminId: 10, myMembershipId: 1 } }).findAll('button')).toHaveLength(0)
  })
})
