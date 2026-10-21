import type { ContributionStatus, Frequency, GroupStatus, RoundStatus } from '@/api/types'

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

const ACTIVITY_LABEL: Record<string, string> = {
  group_created: 'creó el grupo',
  group_updated: 'modificó el grupo',
  group_started: 'inició el pasanaku',
  group_finished: 'cerró el último turno: el pasanaku terminó',
  group_cancelled: 'canceló el grupo',
  member_joined: 'se unió al grupo',
  member_left: 'salió del grupo',
  invite_code_generated: 'generó un código de invitación nuevo',
  order_changed: 'cambió el orden de cobro',
  contribution_updated: 'actualizó un aporte',
  round_closed: 'cerró una ronda',
}

export function activityLabel(action: string): string {
  return ACTIVITY_LABEL[action] ?? action
}
