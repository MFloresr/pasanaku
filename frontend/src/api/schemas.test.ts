import { describe, expect, it } from 'vitest'
import { fieldErrors, groupSchema, joinSchema, loginSchema, registerSchema } from './schemas'

const group = { name: 'Oficina', description: '', amount: '50', currency: 'eur', frequency: 'mensual', start_date: '2026-11-01', max_participants: 6, allows_self_payment: false }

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
