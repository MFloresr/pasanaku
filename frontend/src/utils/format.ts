import type { ContributionStatus, FeeStatus, Frequency, Group, GroupStatus, RoundStatus } from '@/api/types'

/** Shows an amount of the group's currency. Only formatting: the app never moves money. */
export function formatAmount(value: string | number, currency = 'EUR'): string {
  const n = Number(value)
  try {
    return new Intl.NumberFormat('es-ES', { style: 'currency', currency }).format(n)
  } catch {
    return `${n.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currency}`
  }
}

/** `2026-11-05` → `5 nov 2026`. Dates without a time are read as local dates, never shifted by the time zone. */
export function formatDate(value: string | null | undefined): string {
  if (!value) return '—'
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T00:00:00`) : new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleDateString('es-ES', { day: 'numeric', month: 'short', year: 'numeric' })
}

export function formatDateTime(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString('es-ES', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

/** How long ago, in words ("hace 5 min"); older than a week, the date. */
export function timeAgo(value: string, now = Date.now()): string {
  const then = new Date(value).getTime()
  if (Number.isNaN(then)) return '—'
  const minutes = Math.max(0, Math.round((now - then) / 60000))
  if (minutes < 1) return 'ahora mismo'
  if (minutes < 60) return `hace ${minutes} min`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `hace ${hours} h`
  const days = Math.round(hours / 24)
  if (days < 7) return `hace ${days} ${days === 1 ? 'día' : 'días'}`
  return new Date(then).toLocaleDateString('es-ES', { day: 'numeric', month: 'short' })
}

export const FREQUENCY_LABEL: Record<Frequency, string> = {
  semanal: 'cada semana',
  quincenal: 'cada 15 días',
  mensual: 'cada mes',
}

export const GROUP_STATUS_LABEL: Record<GroupStatus, string> = {
  borrador: 'Sin iniciar',
  activo: 'En marcha',
  finalizado: 'Finalizado',
  cancelado: 'Cancelado',
}

export const ROUND_STATUS_LABEL: Record<RoundStatus, string> = {
  pendiente: 'Pendiente',
  en_curso: 'En curso',
  cerrada: 'Cerrada',
}

export const CONTRIBUTION_STATUS_LABEL: Record<ContributionStatus, string> = {
  pendiente: 'Pendiente',
  pagado: 'Pagado',
  retrasado: 'Retrasado',
}

export const FEE_STATUS_LABEL: Record<FeeStatus, string> = {
  sin_multa: 'Sin multa',
  pendiente: 'Multa pendiente',
  cobrada: 'Multa cobrada',
  perdonada: 'Multa perdonada',
}

const dias = (n: number) => `${n} ${n === 1 ? 'día' : 'días'}`

/** The late-fee rules of a group in plain words. */
export function describeLateFee(g: Pick<Group, 'late_fee_mode' | 'late_fee_value' | 'late_fee_grace_days' | 'late_fee_cap' | 'currency' | 'amount'>): string {
  if (g.late_fee_mode === 'ninguna') return 'Este grupo no tiene multa por retraso.'
  const value = Number(g.late_fee_value)
  let text: string
  if (g.late_fee_mode === 'fija') text = `Multa de ${formatAmount(value, g.currency)} por pagar tarde, una sola vez.`
  else if (g.late_fee_mode === 'porcentaje') text = `Multa del ${value.toLocaleString('es-ES')} % del aporte (${formatAmount((Number(g.amount) * value) / 100, g.currency)} sobre ${formatAmount(g.amount, g.currency)}).`
  else text = `Multa de ${formatAmount(value, g.currency)} por cada día de retraso.`
  if (g.late_fee_grace_days > 0) text += ` Hay ${dias(g.late_fee_grace_days)} de gracia.`
  if (g.late_fee_cap) text += ` Como máximo, ${formatAmount(g.late_fee_cap, g.currency)}.`
  return text
}

/** What the reminders of a group do. */
export function describeReminders(g: Pick<Group, 'reminders_enabled' | 'reminder_days_before'>): string {
  if (!g.reminders_enabled) return 'Los recordatorios de este grupo están desactivados.'
  const antes = g.reminder_days_before > 0 ? `${dias(g.reminder_days_before)} antes, ` : ''
  return `Avisamos al móvil ${antes}el día del vencimiento y cada día de retraso (si activas los avisos en «Mi cuenta»).`
}

const ACTIVITY_LABEL: Record<string, string> = {
  group_created: 'creó el grupo',
  group_updated: 'modificó el grupo',
  group_started: 'inició el pasanaku',
  group_finished: 'cerró el último turno: el pasanaku terminó',
  group_cancelled: 'canceló el grupo',
  member_joined: 'se unió al grupo',
  member_left: 'salió del grupo',
  member_removed: 'quitó a un participante del grupo',
  invite_code_generated: 'generó un código de invitación nuevo',
  order_changed: 'cambió el orden de cobro',
  contribution_updated: 'actualizó un aporte',
  round_closed: 'cerró una ronda',
  fee_updated: 'actualizó una multa',
  history_exported: 'exportó el historial',
}

export function activityLabel(action: string): string {
  return ACTIVITY_LABEL[action] ?? action
}
