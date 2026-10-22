import { describe, expect, it } from 'vitest'
import { fieldErrors, groupSchema, joinSchema, loginSchema, registerSchema, rulesSchema } from './schemas'

const rules = { late_fee_mode: 'ninguna', late_fee_value: '', late_fee_grace_days: 0, late_fee_cap: '', reminders_enabled: true, reminder_days_before: 2 }
const group = { name: 'Oficina', description: '', amount: '50', currency: 'eur', frequency: 'mensual', start_date: '2026-11-01', max_participants: 6, allows_self_payment: false, ...rules }

describe('groupSchema', () => {
  it('accepts a valid group and normalises the currency', () => {
    const parsed = groupSchema.parse(group)
    expect(parsed.currency).toBe('EUR')
  })
  it.each([
    [{ amount: '0' }, 'amount'],
    [{ amount: 'abc' }, 'amount'],
    [{ amount: '25,555' }, 'amount'],
    [{ max_participants: 1 }, 'max_participants'],
    [{ max_participants: 99 }, 'max_participants'],
    [{ currency: 'euros' }, 'currency'],
    [{ name: 'ab' }, 'name'],
    [{ frequency: 'diaria' }, 'frequency'],
    [{ start_date: '' }, 'start_date'],
  ])('rejects %j', (change, field) => {
    const result = groupSchema.safeParse({ ...group, ...change })
    expect(result.success).toBe(false)
    if (!result.success) expect(Object.keys(fieldErrors(result.error))).toContain(field)
  })
  it('accepts a comma as the decimal separator', () => {
    expect(groupSchema.safeParse({ ...group, amount: '25,50' }).success).toBe(true)
  })
})

describe('joinSchema', () => {
  it('uppercases the invite code', () => {
    expect(joinSchema.parse({ code: ' 7kq4m2xa ' }).code).toBe('7KQ4M2XA')
  })
  it('rejects codes that are too short or have symbols', () => {
    expect(joinSchema.safeParse({ code: 'AB1' }).success).toBe(false)
    expect(joinSchema.safeParse({ code: 'AB-12345' }).success).toBe(false)
  })
})

describe('auth schemas', () => {
  const valid = { username: 'ana', email: 'ana@example.com', password: '12345678', accept_privacy: true as const }
  it('requires a valid email and a password of 8+ characters to register', () => {
    expect(registerSchema.safeParse(valid).success).toBe(true)
    expect(registerSchema.safeParse({ ...valid, email: 'no' }).success).toBe(false)
    expect(registerSchema.safeParse({ ...valid, password: '123' }).success).toBe(false)
  })
  it('does not let anyone register without accepting the privacy policy', () => {
    expect(registerSchema.safeParse({ ...valid, accept_privacy: false }).success).toBe(false)
    expect(registerSchema.safeParse({ username: 'ana', email: 'ana@example.com', password: '12345678' }).success).toBe(false)
  })
  it('needs both fields to log in', () => {
    expect(loginSchema.safeParse({ login: '', password: '' }).success).toBe(false)
  })
})

describe('late-fee and reminder rules', () => {
  const ok = (r: object) => rulesSchema.safeParse({ ...rules, ...r })
  const bad = (r: object) => {
    const result = ok(r)
    return result.success ? [] : Object.keys(fieldErrors(result.error))
  }

  it('accepts a group with no fee, a fixed fee, a percentage and a per-day fee', () => {
    expect(ok({}).success).toBe(true)
    expect(ok({ late_fee_mode: 'fija', late_fee_value: '5' }).success).toBe(true)
    expect(ok({ late_fee_mode: 'porcentaje', late_fee_value: '2,5', late_fee_cap: '10' }).success).toBe(true)
    expect(ok({ late_fee_mode: 'por_dia', late_fee_value: '1.50', late_fee_grace_days: 3 }).success).toBe(true)
  })

  it('needs an amount as soon as there is a fee', () => {
    expect(bad({ late_fee_mode: 'fija' })).toEqual(['late_fee_value'])
    expect(bad({ late_fee_mode: 'fija', late_fee_value: '0' })).toEqual(['late_fee_value'])
    expect(bad({ late_fee_mode: 'por_dia', late_fee_value: 'abc' })).toEqual(['late_fee_value'])
  })

  it('does not let a percentage go over 100 or a cap be zero', () => {
    expect(bad({ late_fee_mode: 'porcentaje', late_fee_value: '150' })).toEqual(['late_fee_value'])
    expect(bad({ late_fee_mode: 'fija', late_fee_value: '5', late_fee_cap: '0' })).toEqual(['late_fee_cap'])
  })

  it('ignores the leftovers when there is no fee', () => {
    expect(ok({ late_fee_mode: 'ninguna', late_fee_value: 'basura', late_fee_cap: '-3' }).success).toBe(true)
  })

  it('limits the grace days and the reminder lead time', () => {
    expect(bad({ late_fee_grace_days: 31 })).toContain('late_fee_grace_days')
    expect(bad({ late_fee_grace_days: -1 })).toContain('late_fee_grace_days')
    expect(bad({ reminder_days_before: 15 })).toContain('reminder_days_before')
  })

  it('is part of creating a group', () => {
    expect(groupSchema.safeParse({ ...group, late_fee_mode: 'fija' }).success).toBe(false)
    expect(groupSchema.safeParse({ ...group, late_fee_mode: 'fija', late_fee_value: '5' }).success).toBe(true)
  })
})

describe('password recovery forms', () => {
  it('needs a valid e-mail', async () => {
    const { forgotSchema } = await import('./schemas')
    expect(forgotSchema.safeParse({ email: 'no' }).success).toBe(false)
    expect(forgotSchema.safeParse({ email: 'ana@example.com' }).success).toBe(true)
  })
  it('needs two equal passwords of 8+ characters', async () => {
    const { resetSchema } = await import('./schemas')
    expect(resetSchema.safeParse({ password: 'corta', confirm: 'corta' }).success).toBe(false)
    expect(resetSchema.safeParse({ password: 'Clave-larga-1', confirm: 'otra-distinta' }).success).toBe(false)
    expect(resetSchema.safeParse({ password: 'Clave-larga-1', confirm: 'Clave-larga-1' }).success).toBe(true)
  })
})
