import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import StatusPicker from './StatusPicker.vue'

const make = (busy = false) => mount(StatusPicker, { props: { status: 'pendiente', name: 'Mateo', busy }, attachTo: document.body })

describe('StatusPicker', () => {
  it('shows one button and opens the three choices', async () => {
    const wrapper = make()
    expect(wrapper.findAll('button')).toHaveLength(1)
    await wrapper.get('button').trigger('click')
    expect(wrapper.get('button').attributes('aria-expanded')).toBe('true')
    expect(wrapper.findAll('[role="group"] button')).toHaveLength(3)
    expect(document.activeElement?.textContent).toContain('Pendiente')
    wrapper.unmount()
  })

  it('emits only a different state and closes', async () => {
    const wrapper = make()
    await wrapper.get('button').trigger('click')
    await wrapper.findAll('[role="group"] button')[0]!.trigger('click') // the current one
    expect(wrapper.emitted('set')).toBeUndefined()
    await wrapper.get('button').trigger('click')
    await wrapper.findAll('[role="group"] button')[1]!.trigger('click')
    expect(wrapper.emitted('set')).toEqual([['pagado']])
    expect(wrapper.find('[role="group"]').exists()).toBe(false)
    expect(document.activeElement).toBe(wrapper.get('button').element)
    wrapper.unmount()
  })

  it('closes with Escape and with a click outside, and stays shut while saving', async () => {
    const wrapper = make()
    await wrapper.get('button').trigger('click')
    await wrapper.trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('[role="group"]').exists()).toBe(false)
    await wrapper.get('button').trigger('click')
    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[role="group"]').exists()).toBe(false)
    await wrapper.setProps({ busy: true })
    await wrapper.get('button').trigger('click')
    expect(wrapper.find('[role="group"]').exists()).toBe(false)
    wrapper.unmount()
  })
})
