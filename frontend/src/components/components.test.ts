import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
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
