import { describe, expect, it } from 'vitest'
import { activityLabel, describeLateFee, describeReminders, formatAmount, formatDate } from './format'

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

const regla = { amount: '50.00', currency: 'EUR', late_fee_grace_days: 0, late_fee_cap: null }

describe('describeLateFee', () => {
  it('explains each kind of fee in plain words', () => {
    expect(describeLateFee({ ...regla, late_fee_mode: 'ninguna', late_fee_value: '0.00' })).toMatch(/no tiene multa/)
    expect(describeLateFee({ ...regla, late_fee_mode: 'fija', late_fee_value: '5.00' })).toMatch(/Multa de 5,00\s€ por pagar tarde, una sola vez/)
    expect(describeLateFee({ ...regla, late_fee_mode: 'porcentaje', late_fee_value: '10.00' })).toMatch(/10 % del aporte \(5,00\s€ sobre 50,00\s€\)/)
    expect(describeLateFee({ ...regla, late_fee_mode: 'por_dia', late_fee_value: '2.00' })).toMatch(/2,00\s€ por cada día de retraso/)
  })
  it('mentions the grace days and the cap only when there are any', () => {
    const texto = describeLateFee({ ...regla, late_fee_mode: 'por_dia', late_fee_value: '2.00', late_fee_grace_days: 1, late_fee_cap: '10.00' })
    expect(texto).toMatch(/Hay 1 día de gracia/)
    expect(texto).toMatch(/Como máximo, 10,00\s€/)
    expect(describeLateFee({ ...regla, late_fee_mode: 'fija', late_fee_value: '5.00', late_fee_grace_days: 3 })).toMatch(/3 días de gracia/)
  })
})

describe('describeReminders', () => {
  it('says what the reminders do', () => {
    expect(describeReminders({ reminders_enabled: false, reminder_days_before: 2 })).toMatch(/desactivados/)
    expect(describeReminders({ reminders_enabled: true, reminder_days_before: 2 })).toMatch(/2 días antes/)
    expect(describeReminders({ reminders_enabled: true, reminder_days_before: 1 })).toMatch(/1 día antes/)
    expect(describeReminders({ reminders_enabled: true, reminder_days_before: 0 })).not.toMatch(/antes,/)
  })
})
