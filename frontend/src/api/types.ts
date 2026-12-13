export type GroupStatus = 'borrador' | 'activo' | 'finalizado' | 'cancelado'
export type Frequency = 'semanal' | 'quincenal' | 'mensual'
export type RoundStatus = 'pendiente' | 'en_curso' | 'cerrada'
export type ContributionStatus = 'pendiente' | 'pagado' | 'retrasado'
export type OrderMode = 'random' | 'manual'
export type LateFeeMode = 'ninguna' | 'fija' | 'porcentaje' | 'por_dia'
export type FeeStatus = 'sin_multa' | 'pendiente' | 'cobrada' | 'perdonada'

export interface UserBrief {
  id: number
  username: string
  display_name: string
}

export interface User extends UserBrief {
  email: string
  first_name: string
  profile: { avatar_url: string; phone: string; language: 'es' | 'en' }
  has_password: boolean // false for accounts created with Google or GitHub
}

export interface Membership {
  id: number
  user: UserBrief
  order: number | null
  joined_at: string
}

export interface Contribution {
  id: number
  round: number
  membership: Membership
  amount: string
  status: ContributionStatus
  paid_at: string | null
  recorded_by: UserBrief | null
  late_fee: string
  fee_status: FeeStatus
}

export interface Round {
  id: number
  group: number
  number: number
  beneficiary: Membership
  collector: Membership | null
  scheduled_date: string
  closed_at: string | null
  status: RoundStatus
  paid_count: number
  total_count: number
  total_amount: string
  contributions: Contribution[]
}

export interface Group {
  id: number
  name: string
  description: string
  admin: UserBrief
  amount: string
  currency: string
  frequency: Frequency
  start_date: string
  status: GroupStatus
  invite_code: string | null
  max_participants: number
  allows_self_payment: boolean
  created_at: string
  is_admin: boolean
  my_membership_id: number | null
  members: Membership[]
  members_count: number
  rounds_total: number
  current_round: Round | null
  late_fee_mode: LateFeeMode
  late_fee_value: string
  late_fee_grace_days: number
  late_fee_cap: string | null
  reminders_enabled: boolean
  reminder_days_before: number
  fees_pending_total: string
  fees_collected_total: string
}

export interface ActivityEntry {
  id: number
  user: UserBrief | null
  action: string
  detail: string
  created_at: string
}

export interface Dashboard {
  active_groups: number
  next_payment: {
    contribution_id: number
    group: { id: number; name: string; currency: string }
    round_number: number
    amount: string
    due_date: string
    status: ContributionStatus
  } | null
  next_collection: {
    group: { id: number; name: string; currency: string }
    round_number: number
    amount: string
    date: string
  } | null
  fees_pending: { group: { id: number; name: string; currency: string }; count: number; total: string }[]
  total_contributed: string
  total_received: string
}

export type NotificationType = 'payment_due' | 'payment_late' | 'payment_received' | 'round_closed' | 'turn_assigned' | 'group_started'

export interface AppNotification {
  id: number
  type: NotificationType
  title: string
  message: string
  group: number | null
  round: number | null
  is_read: boolean
  created_at: string
  read_at: string | null
}

export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface PushDevice {
  id: number
  endpoint: string
  device: string
  created_at: string
}

export interface History {
  group: { id: number; name: string; amount: string; currency: string; status: GroupStatus }
  rounds: Round[]
}

export interface ApiError {
  detail?: string
  code?: string
  [field: string]: unknown
}
