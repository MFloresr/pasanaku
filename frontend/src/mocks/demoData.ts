import type { ActivityEntry, AppNotification, Contribution, Frequency, Group, Round, User, UserBrief } from '@/api/types'

/**
 * The fake "database" of the demo. Every person, group and amount is invented. Dates are worked out from
 * today, so the demo always shows a payment about to be due, one that is late and a finished group.
 */

export type DemoMembership = { id: number; userId: number; order: number | null; joined_at: string; is_active: boolean }
export type DemoContribution = Pick<Contribution, 'id' | 'amount' | 'status' | 'paid_at' | 'late_fee' | 'fee_status'> & {
  membershipId: number
  recordedBy: number | null
}
export type DemoRound = Pick<Round, 'id' | 'number' | 'scheduled_date' | 'closed_at' | 'status'> & {
  beneficiaryId: number // membership
  contributions: DemoContribution[]
}
export type DemoGroup = Pick<
  Group,
  | 'id' | 'name' | 'description' | 'amount' | 'currency' | 'frequency' | 'start_date' | 'status' | 'max_participants' | 'allows_self_payment'
  | 'created_at' | 'late_fee_mode' | 'late_fee_value' | 'late_fee_grace_days' | 'late_fee_cap' | 'reminders_enabled' | 'reminder_days_before'
> & {
  adminId: number
  invite_code: string
  memberships: DemoMembership[]
  rounds: DemoRound[]
  activity: ActivityEntry[]
}

export interface DemoState {
  me: User
  people: UserBrief[]
  groups: DemoGroup[]
  notifications: AppNotification[]
  nextId: number
}

/** A draft group the visitor can join. Real codes never contain O, so it can never match a real group. */
export const DEMO_JOIN_CODE = 'DEMO2026'

export const ME = 1

const pad = (n: number) => String(n).padStart(2, '0')
export const isoDate = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`

/** `YYYY-MM-DD` plus `steps` periods, like the server: months are clamped to their last day. */
export function addPeriod(start: string, frequency: Frequency, steps: number): string {
  const [y, m, d] = start.split('-').map(Number) as [number, number, number]
  if (frequency !== 'mensual') return isoDate(new Date(y, m - 1, d + (frequency === 'semanal' ? 7 : 14) * steps))
  const lastDay = new Date(y, m + steps, 0).getDate()
  return isoDate(new Date(y, m - 1 + steps, Math.min(d, lastDay)))
}

export function seedDemoData(now = new Date()): DemoState {
  const today = isoDate(now)
  const day = (offset: number) => isoDate(new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset))
  const at = (date: string, hour = 18) => new Date(`${date}T${pad(hour)}:20:00`).toISOString()
  const ago = (hours: number) => new Date(now.getTime() - hours * 3_600_000).toISOString()

  const people: UserBrief[] = ['Valeria', 'Diego', 'Camila', 'Mateo', 'Lucía', 'Andrés', 'Rosa', 'Javier', 'Marisol', 'Nicolás'].map((name, i) => ({
    id: i + 1,
    username: i === 0 ? 'demo' : `demo_${name.toLowerCase().normalize('NFD').replace(/[^a-z]/g, '')}`,
    display_name: name,
  }))
  const [valeria, diego, camila, mateo, lucia, andres, rosa, javier, marisol, nicolas] = people as [UserBrief, UserBrief, UserBrief, UserBrief, UserBrief, UserBrief, UserBrief, UserBrief, UserBrief, UserBrief]

  let id = 100
  const next = () => ++id

  type Terms = Partial<DemoGroup> & Pick<DemoGroup, 'name' | 'amount' | 'frequency' | 'status'>

  /**
   * Builds a group. `turns` is the collection order. In a running group `current` is the round in
   * progress and `currentDate` its date; in a finished one every round is closed.
   */
  function group(terms: Terms, admin: UserBrief, turns: UserBrief[], current = 0, currentDate = today): DemoGroup {
    const started = terms.status === 'activo' || terms.status === 'finalizado'
    const start = terms.start_date ?? (started ? addPeriod(currentDate, terms.frequency, -(current - 1)) : day(20))
    const memberships = turns.map((u, i) => ({ id: next(), userId: u.id, order: started ? i + 1 : null, joined_at: at(addPeriod(start, 'semanal', -2)), is_active: true }))
    const rounds: DemoRound[] = (started ? memberships : []).map((beneficiary, i) => {
      const number = i + 1
      const scheduled = addPeriod(start, terms.frequency, i)
      const closed = terms.status === 'finalizado' || number < current
      return {
        id: next(),
        number,
        beneficiaryId: beneficiary.id,
        scheduled_date: scheduled,
        closed_at: closed ? at(scheduled, 20) : null,
        status: closed ? 'cerrada' : number === current ? 'en_curso' : 'pendiente',
        contributions: memberships.map((m) => ({
          id: next(),
          membershipId: m.id,
          amount: terms.amount,
          status: closed ? 'pagado' : 'pendiente',
          paid_at: closed ? at(scheduled) : null,
          recordedBy: closed ? admin.id : null,
          late_fee: '0.00',
          fee_status: 'sin_multa',
        })),
      }
    })
    const g: DemoGroup = {
      id: next(),
      description: '',
      currency: 'EUR',
      max_participants: turns.length,
      allows_self_payment: false,
      late_fee_mode: 'ninguna',
      late_fee_value: '0.00',
      late_fee_grace_days: 0,
      late_fee_cap: null,
      reminders_enabled: true,
      reminder_days_before: 2,
      invite_code: `DEMO000${id % 10}`,
      created_at: at(addPeriod(start, 'semanal', -3)),
      ...terms,
      start_date: start,
      adminId: admin.id,
      memberships,
      rounds,
      activity: [],
    }
    log(g, admin, 'group_created', g.name, g.created_at)
    if (started) log(g, admin, 'group_started', `${turns.length} participantes, orden aleatorio`, at(addPeriod(start, 'semanal', -1)))
    return g
  }

  function log(g: DemoGroup, user: UserBrief, action: string, detail: string, created_at: string) {
    g.activity.unshift({ id: next(), user, action, detail, created_at })
  }

  /** Marks one contribution of the round in progress. */
  function set(g: DemoGroup, who: UserBrief, changes: Partial<DemoContribution>, round = g.rounds.find((r) => r.status === 'en_curso')!) {
    const membership = g.memberships.find((m) => m.userId === who.id)!
    Object.assign(round.contributions.find((c) => c.membershipId === membership.id)!, changes)
  }

  // 1. The visitor runs it: three have paid, three are still missing and the date is close
  const office = group(
    { name: 'Pasanaku de la oficina', description: 'Los del segundo piso. Se cobra a fin de ronda.', amount: '100.00', frequency: 'mensual', status: 'activo', late_fee_mode: 'fija', late_fee_value: '5.00', late_fee_grace_days: 1 },
    valeria,
    [diego, camila, mateo, lucia, valeria, andres],
    3,
    day(3),
  )
  for (const [who, hours] of [[diego, 30], [camila, 8], [lucia, 2]] as const) {
    set(office, who, { status: 'pagado', paid_at: ago(hours), recordedBy: valeria.id })
    log(office, valeria, 'contribution_updated', `${who.username} · ronda 3 · pagado`, ago(hours))
  }

  // 2. The visitor is a member and is late: shows the fee and the "I paid" button
  const family = group(
    { name: 'Tanda de la familia', description: 'Para los regalos y el viaje de fin de año.', amount: '50.00', frequency: 'quincenal', status: 'activo', allows_self_payment: true, late_fee_mode: 'por_dia', late_fee_value: '1.00', late_fee_grace_days: 1, late_fee_cap: '10.00' },
    rosa,
    [rosa, javier, valeria, marisol, nicolas],
    2,
    day(-4),
  )
  set(family, rosa, { status: 'pagado', paid_at: at(day(-5)), recordedBy: rosa.id })
  set(family, javier, { status: 'pagado', paid_at: at(day(-4)), recordedBy: javier.id })
  set(family, marisol, { status: 'pagado', paid_at: at(day(-1)), recordedBy: marisol.id, late_fee: '2.00', fee_status: 'cobrada' })
  set(family, valeria, { status: 'retrasado', late_fee: '3.00', fee_status: 'pendiente' })
  set(family, nicolas, { status: 'retrasado', late_fee: '3.00', fee_status: 'pendiente' })
  log(family, rosa, 'fee_updated', 'demo_marisol · ronda 2 · cobrada', ago(20))

  // 3. Not started yet: the visitor can reorder, invite and start it
  const trip = group(
    { name: 'Viaje a Copacabana', description: 'Ahorramos para el viaje de agosto.', amount: '80.00', frequency: 'mensual', status: 'borrador', max_participants: 6 },
    valeria,
    [valeria, camila, andres, lucia],
  )

  // 4. Already finished: full history to browse and export
  const bonus = group(
    { name: 'Aguinaldo compartido', amount: '40.00', frequency: 'mensual', status: 'finalizado' },
    diego,
    [camila, valeria, diego, mateo, andres],
    5,
    day(-35),
  )

  // Not the visitor's yet: it appears after joining with DEMO_JOIN_CODE
  const party = group(
    { name: 'Cumpleaños de Nicolás', description: 'Una vuelta cortita entre amigos.', amount: '25.00', frequency: 'semanal', status: 'borrador', max_participants: 5, invite_code: DEMO_JOIN_CODE },
    nicolas,
    [nicolas, marisol, javier],
  )

  const note = (type: AppNotification['type'], title: string, message: string, g: DemoGroup, hours: number, read = false): AppNotification => ({
    id: next(),
    type,
    title,
    message,
    group: g.id,
    round: null,
    is_read: read,
    created_at: ago(hours),
    read_at: read ? ago(hours - 1) : null,
  })

  return {
    me: { ...valeria, email: 'valeria@example.com', first_name: 'Valeria', profile: { avatar_url: '', phone: '', language: 'es' }, has_password: true },
    people,
    groups: [office, family, trip, bonus, party],
    notifications: [
      note('payment_late', 'Tu aporte está retrasado', 'Tanda de la familia: la ronda 2 venció hace 4 días.', family, 5),
      note('payment_due', 'Se acerca tu aporte', 'Pasanaku de la oficina: la ronda 3 vence en 3 días.', office, 9),
      note('payment_received', 'Aporte registrado', 'Lucía ya pagó su aporte en Pasanaku de la oficina.', office, 2),
      note('round_closed', 'Ronda cerrada', 'Camila cobró la ronda 2 de Pasanaku de la oficina.', office, 24 * 20, true),
      note('group_started', 'El pasanaku ha empezado', 'Tanda de la familia ya tiene turnos y fechas.', family, 24 * 18, true),
    ],
    nextId: id,
  }
}
