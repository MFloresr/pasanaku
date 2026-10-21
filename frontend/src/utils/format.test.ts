import { describe, expect, it } from 'vitest'
import { activityLabel, formatAmount, formatDate } from './format'

describe('formatAmount', () => {
  it('formats amounts in the currency of the group', () => {
    expect(formatAmount('50.00', 'EUR')).toMatch(/50,00\s€/)
    expect(formatAmount(1250.5, 'USD')).toContain('1250,50')
  })
  it('does not break with an unknown currency code', () => {
    expect(formatAmount('10', 'ZZZ')).toContain('10,00')
  })
})

describe('formatDate', () => {
  it('reads plain dates as local dates, never shifted by the time zone', () => {
    expect(formatDate('2026-11-05')).toContain('5')
    expect(formatDate('2026-11-05')).toContain('2026')
  })
  it('shows a dash when there is no date', () => {
    expect(formatDate(null)).toBe('—')
    expect(formatDate('no-es-fecha')).toBe('—')
  })
})

describe('activityLabel', () => {
  it('translates known actions and keeps unknown ones readable', () => {
    expect(activityLabel('round_closed')).toBe('cerró una ronda')
    expect(activityLabel('algo_nuevo')).toBe('algo_nuevo')
  })
})
