import { z } from 'zod'

/** Form validation. Django validates everything again: these only give quick feedback. */

const text = (label: string, min: number, max: number) =>
  z
    .string({ error: `Escribe ${label}.` })
    .trim()
    .min(min, `${label[0].toUpperCase()}${label.slice(1)} debe tener al menos ${min} caracteres.`)
    .max(max, `${label[0].toUpperCase()}${label.slice(1)} no puede superar ${max} caracteres.`)

export const loginSchema = z.object({
  login: text('tu correo o usuario', 3, 254),
  password: z.string().min(1, 'Escribe tu contraseña.'),
})

export const forgotSchema = z.object({
  email: z.string().trim().max(254).pipe(z.email('Escribe un correo válido, por ejemplo nombre@dominio.com.')),
})

export const resetSchema = z
  .object({
    password: z.string().min(8, 'La contraseña debe tener al menos 8 caracteres.'),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { path: ['confirm'], message: 'Las dos contraseñas deben ser iguales.' })

export const registerSchema = z.object({
  username: z
    .string()
    .trim()
    .min(3, 'El usuario debe tener al menos 3 caracteres.')
    .max(30, 'El usuario no puede superar 30 caracteres.')
    .regex(/^[\w.@+-]+$/, 'Usa solo letras, números y . @ + - _'),
  email: z.string().trim().max(254).pipe(z.email('Escribe un correo válido, por ejemplo nombre@dominio.com.')),
  first_name: z.string().trim().max(60, 'El nombre no puede superar 60 caracteres.').optional(),
  password: z.string().min(8, 'La contraseña debe tener al menos 8 caracteres.'),
  accept_privacy: z.literal(true, { error: 'Para crear la cuenta tienes que aceptar la política de privacidad.' }),
})

export const FREQUENCIES = [
  { value: 'semanal', label: 'Semanal' },
  { value: 'quincenal', label: 'Quincenal' },
  { value: 'mensual', label: 'Mensual' },
] as const

export const CURRENCIES = ['EUR', 'USD', 'BOB', 'PEN', 'COP', 'MXN', 'ARS', 'CLP', 'GBP'] as const

export const LATE_FEE_MODES = [
  { value: 'ninguna', label: 'Sin multa' },
  { value: 'fija', label: 'Cantidad fija, una sola vez' },
  { value: 'porcentaje', label: 'Porcentaje del aporte' },
  { value: 'por_dia', label: 'Cantidad por cada día de retraso' },
] as const

const decimal = /^\d{1,7}([.,]\d{1,2})?$/

/** Late-fee and reminder rules: used when creating a group and when the admin edits them later. */
const rulesFields = {
  late_fee_mode: z.enum(['ninguna', 'fija', 'porcentaje', 'por_dia'], { error: 'Elige el tipo de multa.' }),
  late_fee_value: z.string().trim(),
  late_fee_grace_days: z.coerce.number({ error: 'Escribe los días de gracia.' }).int('Debe ser un número entero.').min(0, 'No puede ser negativo.').max(30, 'El máximo son 30 días.'),
  late_fee_cap: z.string().trim(),
  reminders_enabled: z.boolean(),
  reminder_days_before: z.coerce.number({ error: 'Elige los días de antelación.' }).int().min(0, 'No puede ser negativo.').max(14, 'El máximo son 14 días.'),
}

type Rules = { late_fee_mode: string; late_fee_value: string; late_fee_cap: string }
const checkRules = (g: Rules, ctx: z.RefinementCtx) => {
  if (g.late_fee_mode === 'ninguna') return
  const value = Number(g.late_fee_value.replace(',', '.'))
  if (!decimal.test(g.late_fee_value) || value <= 0) ctx.addIssue({ code: 'custom', path: ['late_fee_value'], message: 'Indica cuánto es la multa, por ejemplo 5 o 2,50.' })
  else if (g.late_fee_mode === 'porcentaje' && value > 100) ctx.addIssue({ code: 'custom', path: ['late_fee_value'], message: 'Un porcentaje no puede pasar de 100.' })
  if (g.late_fee_cap && (!decimal.test(g.late_fee_cap) || Number(g.late_fee_cap.replace(',', '.')) <= 0)) ctx.addIssue({ code: 'custom', path: ['late_fee_cap'], message: 'El máximo debe ser una cantidad mayor que 0, o déjalo vacío.' })
}

export const rulesSchema = z.object(rulesFields).superRefine(checkRules)

export const groupSchema = z.object({
  name: text('el nombre', 3, 80),
  description: z.string().trim().max(300, 'La descripción no puede superar 300 caracteres.'),
  amount: z
    .string()
    .trim()
    .regex(/^\d{1,7}([.,]\d{1,2})?$/, 'Escribe un importe válido, por ejemplo 50 o 25,50.')
    .refine((v) => Number(v.replace(',', '.')) > 0, 'El importe debe ser mayor que 0.'),
  currency: z
    .string()
    .trim()
    .toUpperCase()
    .regex(/^[A-Z]{3}$/, 'La moneda debe ser un código de 3 letras, por ejemplo EUR.'),
  frequency: z.enum(['semanal', 'quincenal', 'mensual'], { error: 'Elige la frecuencia.' }),
  start_date: z.string().min(1, 'Elige la fecha de inicio.'),
  max_participants: z.coerce
    .number({ error: 'Escribe el número de participantes.' })
    .int('Debe ser un número entero.')
    .min(2, 'Hacen falta al menos 2 participantes.')
    .max(50, 'El máximo es 50 participantes.'),
  allows_self_payment: z.boolean(),
  ...rulesFields,
})
  .superRefine(checkRules)

export const joinSchema = z.object({
  code: z
    .string()
    .trim()
    .toUpperCase()
    .regex(/^[A-Z0-9]{6,12}$/, 'El código tiene entre 6 y 12 letras o números.'),
})

export type GroupForm = z.infer<typeof groupSchema>

/** Turns a zod error into `{ field: message }` (first message per field). */
export function fieldErrors(error: z.ZodError): Record<string, string> {
  const out: Record<string, string> = {}
  for (const issue of error.issues) {
    const key = String(issue.path[0] ?? '_')
    out[key] ??= issue.message
  }
  return out
}
