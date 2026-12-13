import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import type { ActivityEntry, Contribution, Dashboard, Group, Membership, Round, UserBrief } from '@/api/types'
import { DATA_KEY, demoPhase, tick } from '@/demo/session'
import { addPeriod, isoDate, ME, seedDemoData, type DemoContribution, type DemoGroup, type DemoMembership, type DemoRound, type DemoState } from './demoData'

/**
 * A small stand-in for the API, used as the axios adapter while the demo is on: nothing leaves the
 * browser. It copies the rules of the server that a visitor can run into, and answers *every* request
 * (an unknown one is a 404), so nothing can fall through to the real backend.
 */

class Refused extends Error {
  status: number
  data: Record<string, unknown>
  constructor(status: number, detail: string, data: Record<string, unknown> = { detail }) {
    super(detail)
    this.status = status
    this.data = data
  }
}
const fail = (status: number, detail: string): never => {
  throw new Refused(status, detail)
}

// --- Storage ------------------------------------------------------------------------------------

let memory: DemoState | null = null // only used when sessionStorage is blocked

function load(): DemoState {
  try {
    const raw = sessionStorage.getItem(DATA_KEY)
    if (raw) return JSON.parse(raw) as DemoState
    return seedDemoData()
  } catch {
    return (memory ??= seedDemoData())
  }
}

function save(state: DemoState): void {
  memory = state
  try {
    sessionStorage.setItem(DATA_KEY, JSON.stringify(state))
  } catch {
    /* kept in memory only */
  }
}

// --- What the API answers, built from the stored data -------------------------------------------

const money = (n: number) => n.toFixed(2)
const sum = (list: { amount: string }[]) => list.reduce((total, c) => total + Number(c.amount), 0)

const person = (s: DemoState, userId: number): UserBrief => {
  const found = s.people.find((p) => p.id === userId)!
  return userId === ME ? { id: ME, username: s.me.username, display_name: s.me.first_name || s.me.username } : found
}

const membershipView = (s: DemoState, m: DemoMembership): Membership => ({ id: m.id, user: person(s, m.userId), order: m.order, joined_at: m.joined_at })
const membershipOf = (s: DemoState, g: DemoGroup, id: number) => membershipView(s, g.memberships.find((m) => m.id === id)!)

const contributionView = (s: DemoState, g: DemoGroup, r: DemoRound, c: DemoContribution): Contribution => ({
  id: c.id,
  round: r.id,
  membership: membershipOf(s, g, c.membershipId),
  amount: c.amount,
  status: c.status,
  paid_at: c.paid_at,
  recorded_by: c.recordedBy === null ? null : person(s, c.recordedBy),
  late_fee: c.late_fee,
  fee_status: c.fee_status,
})

const roundView = (s: DemoState, g: DemoGroup, r: DemoRound): Round => ({
  id: r.id,
  group: g.id,
  number: r.number,
  beneficiary: membershipOf(s, g, r.beneficiaryId),
  collector: r.status === 'cerrada' ? membershipOf(s, g, r.beneficiaryId) : null,
  scheduled_date: r.scheduled_date,
  closed_at: r.closed_at,
  status: r.status,
  paid_count: r.contributions.filter((c) => c.status === 'pagado').length,
  total_count: r.contributions.length,
  total_amount: money(sum(r.contributions)),
  contributions: r.contributions.map((c) => contributionView(s, g, r, c)),
})

const activeMembers = (g: DemoGroup) => g.memberships.filter((m) => m.is_active)
const myMembership = (g: DemoGroup) => activeMembers(g).find((m) => m.userId === ME)
const fees = (g: DemoGroup, status: Contribution['fee_status']) =>
  money(g.rounds.flatMap((r) => r.contributions).filter((c) => c.fee_status === status).reduce((t, c) => t + Number(c.late_fee), 0))

function groupView(s: DemoState, g: DemoGroup): Group {
  const { adminId, memberships: _m, rounds, activity: _a, invite_code, ...terms } = g
  const current = rounds.find((r) => r.status === 'en_curso')
  return {
    ...terms,
    admin: person(s, adminId),
    is_admin: adminId === ME,
    invite_code: adminId === ME ? invite_code : null,
    my_membership_id: myMembership(g)?.id ?? null,
    members: activeMembers(g).map((m) => membershipView(s, m)),
    members_count: activeMembers(g).length,
    rounds_total: rounds.length,
    current_round: current ? roundView(s, g, current) : null,
    fees_pending_total: fees(g, 'pendiente'),
    fees_collected_total: fees(g, 'cobrada'),
  }
}

const mine = (s: DemoState) => s.groups.filter((g) => myMembership(g))

function dashboard(s: DemoState): Dashboard {
  const ref = (g: DemoGroup) => ({ id: g.id, name: g.name, currency: g.currency })
  const rows = mine(s).flatMap((g) => {
    const me = myMembership(g)!.id
    return g.rounds.flatMap((r) => r.contributions.filter((c) => c.membershipId === me).map((c) => ({ g, r, c })))
  })
  const payment = rows
    .filter(({ g, r, c }) => g.status === 'activo' && r.status === 'en_curso' && c.status !== 'pagado')
    .sort((a, b) => a.r.scheduled_date.localeCompare(b.r.scheduled_date))[0]
  const collections = mine(s).flatMap((g) => g.rounds.filter((r) => r.beneficiaryId === myMembership(g)!.id).map((r) => ({ g, r })))
  const collection = collections
    .filter(({ g, r }) => g.status === 'activo' && r.status !== 'cerrada')
    .sort((a, b) => a.r.scheduled_date.localeCompare(b.r.scheduled_date))[0]

  return {
    active_groups: mine(s).filter((g) => g.status === 'activo').length,
    next_payment: payment
      ? { contribution_id: payment.c.id, group: ref(payment.g), round_number: payment.r.number, amount: payment.c.amount, due_date: payment.r.scheduled_date, status: payment.c.status }
      : null,
    next_collection: collection
      ? { group: ref(collection.g), round_number: collection.r.number, amount: money(sum(collection.r.contributions)), date: collection.r.scheduled_date }
      : null,
    fees_pending: mine(s).flatMap((g) => {
      const open = rows.filter((row) => row.g === g && row.c.fee_status === 'pendiente')
      return open.length ? [{ group: ref(g), count: open.length, total: money(open.reduce((t, row) => t + Number(row.c.late_fee), 0)) }] : []
    }),
    total_contributed: money(sum(rows.filter(({ c }) => c.status === 'pagado').map(({ c }) => c))),
    total_received: money(collections.filter(({ r }) => r.status === 'cerrada').reduce((t, { r }) => t + sum(r.contributions), 0)),
  }
}

// --- Actions ------------------------------------------------------------------------------------

type Body = Record<string, unknown>

const log = (s: DemoState, g: DemoGroup, action: string, detail = '') => {
  const entry: ActivityEntry = { id: ++s.nextId, user: person(s, ME), action, detail, created_at: new Date().toISOString() }
  g.activity.unshift(entry)
}

const notify = (s: DemoState, g: DemoGroup, type: 'round_closed' | 'group_started', title: string, message: string) => {
  s.notifications.unshift({ id: ++s.nextId, type, title, message, group: g.id, round: null, is_read: false, created_at: new Date().toISOString(), read_at: null })
}

const groupById = (s: DemoState, id: number) => mine(s).find((g) => g.id === id) ?? fail(404, 'No encontrado.')
const requireAdmin = (g: DemoGroup) => g.adminId === ME || fail(403, 'Solo el administrador del grupo puede hacer esto.')
const requireDraft = (g: DemoGroup, message: string) => g.status === 'borrador' || fail(409, message)

const TERMS = ['amount', 'currency', 'frequency', 'start_date', 'max_participants', 'late_fee_mode', 'late_fee_value', 'late_fee_grace_days', 'late_fee_cap'] as const
const EDITABLE = [...TERMS, 'name', 'description', 'allows_self_payment', 'reminders_enabled', 'reminder_days_before'] as const

/** Copies only the fields a form may set, with amounts written with two decimals like the server does. */
function applyTerms(g: DemoGroup, body: Body): void {
  for (const key of EDITABLE) {
    if (!(key in body)) continue
    const value = body[key]
    const isMoney = (key === 'amount' || key === 'late_fee_value' || key === 'late_fee_cap') && value !== null
    Object.assign(g, { [key]: isMoney ? money(Number(value)) : value })
  }
}

function createGroup(s: DemoState, body: Body): DemoGroup {
  const g: DemoGroup = {
    id: ++s.nextId,
    name: '',
    description: '',
    amount: '0.00',
    currency: 'EUR',
    frequency: 'mensual',
    start_date: isoDate(new Date()),
    status: 'borrador',
    max_participants: 6,
    allows_self_payment: false,
    late_fee_mode: 'ninguna',
    late_fee_value: '0.00',
    late_fee_grace_days: 0,
    late_fee_cap: null,
    reminders_enabled: true,
    reminder_days_before: 2,
    created_at: new Date().toISOString(),
    adminId: ME,
    invite_code: `DEMO${String(s.nextId).padStart(4, '0')}`,
    memberships: [],
    rounds: [],
    activity: [],
  }
  applyTerms(g, body)
  if (g.name.trim().length < 3) throw new Refused(400, '', { name: ['El nombre debe tener al menos 3 caracteres.'] })
  if (g.start_date < isoDate(new Date())) throw new Refused(400, '', { start_date: ['La fecha de inicio no puede estar en el pasado.'] })
  g.memberships.push({ id: ++s.nextId, userId: ME, order: null, joined_at: g.created_at, is_active: true })
  // Two invented friends join at once, so the new group can be started during the demo
  for (const friend of [2, 3].slice(0, g.max_participants - 1)) {
    g.memberships.push({ id: ++s.nextId, userId: friend, order: null, joined_at: g.created_at, is_active: true })
  }
  s.groups.unshift(g)
  log(s, g, 'group_created', g.name)
  return g
}

function join(s: DemoState, code: string): DemoGroup {
  const g = s.groups.find((x) => x.invite_code === code.trim().toUpperCase()) ?? fail(404, 'El código de invitación no existe.')
  requireDraft(g, 'Este pasanaku ya no admite nuevos participantes.')
  const previous = g.memberships.find((m) => m.userId === ME)
  if (previous?.is_active) fail(400, 'Ya participas en este grupo.')
  if (activeMembers(g).length >= g.max_participants) fail(400, 'El grupo ya está completo.')
  if (previous) Object.assign(previous, { is_active: true, order: null })
  else g.memberships.push({ id: ++s.nextId, userId: ME, order: null, joined_at: new Date().toISOString(), is_active: true })
  log(s, g, 'member_joined', s.me.username)
  return g
}

function start(s: DemoState, g: DemoGroup, mode: string): void {
  requireAdmin(g)
  requireDraft(g, 'Este pasanaku ya se inició o está cancelado.')
  const members = activeMembers(g)
  if (members.length < 2) fail(400, 'Hacen falta al menos 2 participantes para iniciar el pasanaku.')
  if (mode === 'manual') {
    if (members.some((m) => m.order === null)) fail(400, 'Define primero el orden de cobro de todos los participantes.')
    members.sort((a, b) => a.order! - b.order!)
  } else {
    for (let i = members.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1))
      ;[members[i], members[j]] = [members[j]!, members[i]!]
    }
  }
  members.forEach((m, i) => (m.order = i + 1))
  g.rounds = members.map((beneficiary, i) => ({
    id: ++s.nextId,
    number: i + 1,
    beneficiaryId: beneficiary.id,
    scheduled_date: addPeriod(g.start_date, g.frequency, i),
    closed_at: null,
    status: i === 0 ? 'en_curso' : 'pendiente',
    contributions: members.map((m) => ({ id: ++s.nextId, membershipId: m.id, amount: g.amount, status: 'pendiente', paid_at: null, recordedBy: null, late_fee: '0.00', fee_status: 'sin_multa' })),
  }))
  g.status = 'activo'
  log(s, g, 'group_started', `${members.length} participantes, orden ${mode === 'manual' ? 'manual' : 'aleatorio'}`)
  notify(s, g, 'group_started', 'El pasanaku ha empezado', `${g.name} ya tiene turnos y fechas.`)
}

function closeRound(s: DemoState, roundId: number): Round {
  for (const g of mine(s)) {
    const round = g.rounds.find((r) => r.id === roundId)
    if (!round) continue
    const beneficiary = membershipOf(s, g, round.beneficiaryId)
    if (g.adminId !== ME && beneficiary.user.id !== ME) fail(403, 'Solo el administrador o quien cobra la ronda puede cerrarla.')
    if (g.status !== 'activo' || round.status !== 'en_curso') fail(409, 'Solo se puede cerrar la ronda en curso; no se puede saltar rondas.')
    const open = round.contributions.filter((c) => c.status !== 'pagado').length
    if (open) fail(409, `No se puede cerrar la ronda: faltan ${open} aportes por pagar.`)
    Object.assign(round, { status: 'cerrada', closed_at: new Date().toISOString() })
    log(s, g, 'round_closed', `Ronda ${round.number}: cobra ${beneficiary.user.username}`)
    const following = g.rounds.find((r) => r.number === round.number + 1)
    if (following) following.status = 'en_curso'
    else {
      g.status = 'finalizado'
      log(s, g, 'group_finished')
    }
    notify(s, g, 'round_closed', 'Ronda cerrada', `${beneficiary.user.display_name} cobró la ronda ${round.number} de ${g.name}.`)
    return roundView(s, g, round)
  }
  return fail(404, 'No encontrado.')
}

function findContribution(s: DemoState, id: number) {
  for (const g of mine(s)) {
    for (const r of g.rounds) {
      const c = r.contributions.find((x) => x.id === id)
      if (c) return { g, r, c }
    }
  }
  return fail(404, 'No encontrado.')
}

/** The late fee a contribution has if it is (still) unpaid or paid today. */
function assessFee(g: DemoGroup, r: DemoRound, c: DemoContribution): void {
  if (c.fee_status === 'cobrada' || c.fee_status === 'perdonada') return
  const days = Math.round((Date.parse(isoDate(new Date())) - Date.parse(r.scheduled_date)) / 86_400_000) - g.late_fee_grace_days
  let fee = 0
  if (g.late_fee_mode !== 'ninguna' && days > 0) {
    const value = Number(g.late_fee_value)
    fee = g.late_fee_mode === 'fija' ? value : g.late_fee_mode === 'porcentaje' ? (Number(c.amount) * value) / 100 : value * days
    if (g.late_fee_cap !== null) fee = Math.min(fee, Number(g.late_fee_cap))
  }
  c.late_fee = money(fee)
  c.fee_status = fee > 0 ? 'pendiente' : 'sin_multa'
}

function setContribution(s: DemoState, id: number, status: DemoContribution['status']): Contribution {
  const { g, r, c } = findContribution(s, id)
  const owner = membershipOf(s, g, c.membershipId).user
  if (g.adminId !== ME) {
    if (owner.id !== ME) fail(403, 'Solo puedes modificar tu propio aporte.')
    if (!g.allows_self_payment) fail(403, 'El administrador no permite que cada participante registre su aporte.')
    if (status === 'retrasado') fail(403, 'Solo el administrador puede marcar un aporte como retrasado.')
  }
  if (g.status !== 'activo') fail(409, 'El pasanaku no está activo.')
  if (r.status === 'cerrada') fail(409, 'La ronda ya está cerrada: no se pueden cambiar sus aportes.')
  Object.assign(c, { status, paid_at: status === 'pagado' ? new Date().toISOString() : null, recordedBy: ME })
  assessFee(g, r, c)
  log(s, g, 'contribution_updated', `${owner.username} · ronda ${r.number} · ${status}`)
  return contributionView(s, g, r, c)
}

function setFee(s: DemoState, id: number, status: DemoContribution['fee_status']): Contribution {
  const { g, r, c } = findContribution(s, id)
  requireAdmin(g)
  if (c.fee_status === 'sin_multa' || status === 'sin_multa') fail(409, 'Este aporte no tiene multa.')
  c.fee_status = status
  log(s, g, 'fee_updated', `${membershipOf(s, g, c.membershipId).user.username} · ronda ${r.number} · ${status}`)
  return contributionView(s, g, r, c)
}

// --- Downloads ----------------------------------------------------------------------------------

/** The history as plain rows, after the filters of the export form. */
function historyRows(s: DemoState, g: DemoGroup, filters: Body): string[][] {
  return g.rounds
    .filter((r) => (!filters.from || r.scheduled_date >= String(filters.from)) && (!filters.to || r.scheduled_date <= String(filters.to)))
    .filter((r) => !filters.round_status || r.status === filters.round_status)
    .flatMap((r) =>
      r.contributions
        .filter((c) => !filters.contribution_status || c.status === filters.contribution_status)
        .map((c) => [String(r.number), r.scheduled_date, membershipOf(s, g, r.beneficiaryId).user.display_name, membershipOf(s, g, c.membershipId).user.display_name, `${c.amount} ${g.currency}`, c.status]),
    )
}

const HEADER = ['Ronda', 'Fecha', 'Cobra', 'Aporta', 'Importe', 'Estado']

const csv = (rows: string[][]) =>
  new Blob(['﻿', [HEADER, ...rows].map((row) => row.map((v) => `"${v.replace(/"/g, '""')}"`).join(';')).join('\r\n')], { type: 'text/csv' })

/** A one-page PDF written by hand: enough to show the download without adding a library. */
function pdf(title: string, rows: string[][]): Blob {
  const text = (v: string) => v.replace(/[^\x20-\xff]/g, '-').replace(/[\\()]/g, '\\$&')
  const line = (cells: string[], y: number) => cells.map((v, i) => `BT /F1 9 Tf ${[40, 80, 150, 250, 350, 430][i]} ${y} Td (${text(v)}) Tj ET`).join('\n')
  const body = [
    `BT /F1 15 Tf 40 800 Td (${text(title)}) Tj ET`,
    'BT /F1 9 Tf 40 782 Td (Datos ficticios de la demo) Tj ET',
    line(HEADER, 755),
    ...rows.slice(0, 48).map((row, i) => line(row, 739 - i * 14)),
  ].join('\n')
  const objects = [
    '<</Type/Catalog/Pages 2 0 R>>',
    '<</Type/Pages/Kids[3 0 R]/Count 1>>',
    '<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>',
    `<</Length ${body.length}>>\nstream\n${body}\nendstream`,
    '<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>',
  ]
  let out = '%PDF-1.4\n'
  const offsets = objects.map((o, i) => {
    const at = out.length
    out += `${i + 1} 0 obj\n${o}\nendobj\n`
    return at
  })
  const xref = out.length
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${offsets.map((o) => `${String(o).padStart(10, '0')} 00000 n \n`).join('')}`
  out += `trailer\n<</Size ${objects.length + 1}/Root 1 0 R>>\nstartxref\n${xref}\n%%EOF`
  // every character is below 256, so one byte each and the offsets above stay right
  return new Blob([Uint8Array.from(out, (c) => c.charCodeAt(0))], { type: 'application/pdf' })
}

// --- Routes -------------------------------------------------------------------------------------

interface Call {
  s: DemoState
  id: number
  body: Body
  params: Body
}
type Reply = { data: unknown; status?: number; headers?: Record<string, string> }
type Handler = (call: Call) => Reply

const ok = (data: unknown, status = 200): Reply => ({ data, status })
const noContent = (): Reply => ({ data: '', status: 204 })

const onGroup = (act: (call: Call, g: DemoGroup) => void): Handler => (call) => {
  const g = groupById(call.s, call.id)
  act(call, g)
  return ok(groupView(call.s, g))
}

const rounds = (s: DemoState, g: DemoGroup) => g.rounds.map((r) => roundView(s, g, r))

/** `:id` stands for a number. */
const ROUTES: [method: string, path: string, handler: Handler][] = [
  ['get', '/dashboard/', ({ s }) => ok(dashboard(s))],

  ['get', '/groups/', ({ s }) => ok(mine(s).map((g) => groupView(s, g)))],
  ['post', '/groups/', ({ s, body }) => ok(groupView(s, createGroup(s, body)), 201)],
  ['post', '/groups/join/', ({ s, body }) => ok(groupView(s, join(s, String(body.code ?? ''))))],
  ['get', '/groups/:id/', onGroup(() => {})],
  [
    'patch',
    '/groups/:id/',
    onGroup(({ s, body }, g) => {
      requireAdmin(g)
      if (g.status !== 'borrador' && TERMS.some((key) => key in body)) fail(400, 'Las condiciones del pasanaku no se pueden cambiar una vez iniciado.')
      if ('max_participants' in body && Number(body.max_participants) < activeMembers(g).length) fail(400, `Ya hay ${activeMembers(g).length} participantes en el grupo.`)
      applyTerms(g, body)
      log(s, g, 'group_updated')
    }),
  ],
  [
    'post',
    '/groups/:id/invite-code/',
    onGroup(({ s }, g) => {
      requireAdmin(g)
      requireDraft(g, 'El código solo se puede cambiar antes de iniciar el pasanaku.')
      g.invite_code = `DEMO${String(++s.nextId).padStart(4, '0')}`
      log(s, g, 'invite_code_generated')
    }),
  ],
  ['post', '/groups/:id/start/', onGroup(({ s, body }, g) => start(s, g, String(body.order_mode ?? 'random')))],
  [
    'post',
    '/groups/:id/order/',
    onGroup(({ s, body }, g) => {
      requireAdmin(g)
      requireDraft(g, 'El orden solo se puede cambiar antes de iniciar el pasanaku.')
      const order = (body.memberships as number[]) ?? []
      const members = activeMembers(g)
      if (order.length !== members.length || members.some((m) => !order.includes(m.id))) fail(400, 'El orden debe incluir exactamente a todos los participantes, una sola vez.')
      members.forEach((m) => (m.order = order.indexOf(m.id) + 1))
      g.memberships.sort((a, b) => (a.order ?? 999) - (b.order ?? 999))
      log(s, g, 'order_changed')
    }),
  ],
  [
    'post',
    '/groups/:id/remove-member/',
    onGroup(({ s, body }, g) => {
      requireAdmin(g)
      requireDraft(g, 'No se puede quitar a nadie después de iniciar el pasanaku.')
      const member = activeMembers(g).find((m) => m.id === Number(body.membership)) ?? fail(404, 'Ese participante no está en el grupo.')
      if (member.userId === g.adminId) fail(400, 'El administrador no puede quitarse a sí mismo; puede cancelar el grupo.')
      Object.assign(member, { is_active: false, order: null })
      log(s, g, 'member_removed', person(s, member.userId).username)
    }),
  ],
  [
    'post',
    '/groups/:id/cancel/',
    onGroup(({ s }, g) => {
      requireAdmin(g)
      requireDraft(g, 'Solo se puede cancelar un pasanaku antes de iniciarlo.')
      g.status = 'cancelado'
      log(s, g, 'group_cancelled')
    }),
  ],
  [
    'post',
    '/groups/:id/leave/',
    ({ s, id }) => {
      const g = groupById(s, id)
      if (g.adminId === ME) fail(400, 'El administrador no puede abandonar el grupo; puede cancelarlo antes de iniciarlo.')
      requireDraft(g, 'No se puede abandonar un pasanaku después de que haya comenzado.')
      Object.assign(myMembership(g)!, { is_active: false, order: null })
      log(s, g, 'member_left', s.me.username)
      return noContent()
    },
  ],
  ['get', '/groups/:id/rounds/', ({ s, id }) => ok(rounds(s, groupById(s, id)))],
  [
    'get',
    '/groups/:id/history/',
    ({ s, id }) => {
      const g = groupById(s, id)
      return ok({ group: { id: g.id, name: g.name, amount: g.amount, currency: g.currency, status: g.status }, rounds: rounds(s, g) })
    },
  ],
  ['get', '/groups/:id/activity/', ({ s, id }) => ok(groupById(s, id).activity)],
  [
    'get',
    '/groups/:id/export/csv/',
    ({ s, id, params }) => ({ data: csv(historyRows(s, groupById(s, id), params)), headers: { 'content-disposition': 'attachment; filename="historial-demo.csv"' } }),
  ],
  [
    'get',
    '/groups/:id/export/pdf/',
    ({ s, id, params }) => {
      const g = groupById(s, id)
      return { data: pdf(g.name, historyRows(s, g, params)), headers: { 'content-disposition': 'attachment; filename="historial-demo.pdf"' } }
    },
  ],

  ['post', '/rounds/:id/close/', ({ s, id }) => ok(closeRound(s, id))],
  ['patch', '/contributions/:id/', ({ s, id, body }) => ok(setContribution(s, id, body.status as DemoContribution['status']))],
  ['post', '/contributions/:id/fee/', ({ s, id, body }) => ok(setFee(s, id, body.status as DemoContribution['fee_status']))],

  [
    'get',
    '/notifications/',
    ({ s, params }) => {
      const all = params.unread ? s.notifications.filter((n) => !n.is_read) : s.notifications
      const page = Number(params.page ?? 1)
      return ok({ count: all.length, next: null, previous: null, results: all.slice((page - 1) * 20, page * 20) })
    },
  ],
  ['get', '/notifications/unread-count/', ({ s }) => ok({ count: s.notifications.filter((n) => !n.is_read).length })],
  [
    'post',
    '/notifications/:id/read/',
    ({ s, id }) => {
      const found = s.notifications.find((n) => n.id === id) ?? fail(404, 'No encontrado.')
      Object.assign(found, { is_read: true, read_at: new Date().toISOString() })
      return ok(found)
    },
  ],
  [
    'post',
    '/notifications/read-all/',
    ({ s }) => {
      const unread = s.notifications.filter((n) => !n.is_read)
      unread.forEach((n) => Object.assign(n, { is_read: true, read_at: new Date().toISOString() }))
      return ok({ updated: unread.length })
    },
  ],

  // The demo never turns notifications on in the visitor's phone
  ['get', '/push/public-key/', () => ok({ enabled: false, public_key: null })],
  ['get', '/push/devices/', () => ok([])],

  ['get', '/auth/me/', ({ s }) => ok(s.me)],
  [
    'patch',
    '/auth/me/',
    ({ s, body }) => {
      if (typeof body.first_name === 'string') s.me.first_name = body.first_name
      Object.assign(s.me.profile, body.profile ?? {})
      s.me.display_name = s.me.first_name || s.me.username
      return ok(s.me)
    },
  ],
  ['delete', '/auth/me/', () => fail(403, 'En la demo no hay ninguna cuenta que borrar.')],
  [
    'get',
    '/auth/me/export/',
    ({ s }) => ({ data: new Blob([JSON.stringify({ aviso: 'Datos ficticios de la demo', usuario: s.me, grupos: mine(s).map((g) => groupView(s, g)) }, null, 2)], { type: 'application/json' }) }),
  ],
]

const compiled = ROUTES.map(([method, path, handler]) => ({ method, pattern: new RegExp(`^${path.replace(':id', '(\\d+)')}$`), handler }))

/** Takes the place of the network while the demo is on. */
export async function demoAdapter(config: InternalAxiosRequestConfig): Promise<AxiosResponse> {
  const respond = (reply: Reply): AxiosResponse => ({
    // a copy, so the screens can never change the stored data by mistake
    data: reply.data instanceof Blob ? reply.data : (JSON.parse(JSON.stringify(reply.data)) as unknown),
    status: reply.status ?? 200,
    statusText: 'OK',
    headers: reply.headers ?? {},
    config,
    request: {},
  })
  const refuse = (status: number, data: unknown): never => {
    // 403 and not 401 when the time is over: a 401 would make the client try to renew a real session
    throw new AxiosError(`Demo: ${status}`, AxiosError.ERR_BAD_REQUEST, config, {}, { ...respond({ data, status }), statusText: 'Error' })
  }

  tick()
  if (demoPhase.value !== 'active') return refuse(403, { detail: 'La demo ha terminado.' })

  const method = (config.method ?? 'get').toLowerCase()
  const url = config.url ?? ''
  const route = compiled.find((r) => r.method === method && r.pattern.test(url))
  if (!route) return refuse(404, { detail: 'Esto no está disponible en la demo.' })

  const s = load()
  try {
    const reply = route.handler({
      s,
      id: Number(route.pattern.exec(url)?.[1] ?? 0),
      body: typeof config.data === 'string' ? (JSON.parse(config.data) as Body) : {},
      params: (config.params ?? {}) as Body,
    })
    save(s)
    return respond(reply)
  } catch (e) {
    if (e instanceof Refused) return refuse(e.status, e.data) // nothing is saved: the action did not happen
    throw e
  }
}
