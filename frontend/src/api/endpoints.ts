import { http, type Tokens } from './http'
import type { ActivityEntry, AppNotification, Page, Contribution, ContributionStatus, Dashboard, FeeStatus, Group, History, OrderMode, PushDevice, Round, User } from './types'

export interface GroupPayload {
  name: string
  description: string
  amount: string
  currency: string
  frequency: string
  start_date: string
  max_participants: number
  allows_self_payment: boolean
  late_fee_mode: string
  late_fee_value: string
  late_fee_grace_days: number
  late_fee_cap: string | null
  reminders_enabled: boolean
  reminder_days_before: number
}

export interface ExportFilters {
  from?: string
  to?: string
  round_status?: string
  contribution_status?: string
}

/** What the provider gave the browser; the server checks it. */
export type SocialProof = { provider: 'google'; idToken: string } | { provider: 'github'; code: string; redirectUri: string }

/** The first factor was right but the account asks for a code too. */
export interface TwoFactorChallenge {
  requires_2fa: true
  temp_token: string
}
export type SignInResult = Tokens | TwoFactorChallenge

export const twoFactorApi = {
  verify: async (temp_token: string, code: string) => (await http.post<Tokens>('/auth/2fa/verify/', { temp_token, code })).data,
  status: async () => (await http.get<{ enabled: boolean; recovery_codes_left: number }>('/auth/2fa/')).data,
  setup: async (password: string) => (await http.post<{ secret: string; qr: string }>('/auth/2fa/setup/', { password })).data,
  enable: async (code: string) => (await http.post<Tokens & { recovery_codes: string[] }>('/auth/2fa/enable/', { code })).data,
  disable: async (code: string) => {
    await http.post('/auth/2fa/disable/', { code })
  },
  renewRecoveryCodes: async (code: string) => (await http.post<{ recovery_codes: string[] }>('/auth/2fa/recovery-codes/', { code })).data.recovery_codes,
}

export const authApi = {
  social: async (proof: SocialProof) => {
    const body = proof.provider === 'google' ? { id_token: proof.idToken } : { code: proof.code, redirect_uri: proof.redirectUri }
    return (await http.post<SignInResult & { password_removed: boolean }>(`/auth/oauth/${proof.provider}/`, body)).data
  },
  register: async (data: { username: string; email: string; first_name?: string; password: string; accept_privacy: boolean }) =>
    (await http.post<User>('/auth/register/', data)).data,
  /** The API accepts either `email` or `username`. */
  login: async (login: string, password: string) =>
    (await http.post<SignInResult>('/auth/login/', login.includes('@') ? { email: login, password } : { username: login, password })).data,
  requestPasswordReset: async (email: string) => (await http.post<{ detail: string }>('/auth/password-reset/', { email })).data,
  resetPassword: async (uid: string, token: string, password: string) =>
    (await http.post<{ detail: string }>('/auth/password-reset/confirm/', { uid, token, password })).data,
  me: async () => (await http.get<User>('/auth/me/')).data,
  update: async (data: { first_name?: string; profile?: { phone?: string } }) => (await http.patch<User>('/auth/me/', data)).data,
  /** Everything we hold about the user, as a JSON file to save. */
  exportData: async () => (await http.get<Blob>('/auth/me/export/', { responseType: 'blob' })).data,
  deleteAccount: async (password: string) => {
    await http.delete('/auth/me/', { data: { password } })
  },
}

export const groupsApi = {
  list: async () => (await http.get<Group[]>('/groups/')).data,
  get: async (id: number) => (await http.get<Group>(`/groups/${id}/`)).data,
  create: async (data: GroupPayload) => (await http.post<Group>('/groups/', data)).data,
  update: async (id: number, data: Partial<GroupPayload>) => (await http.patch<Group>(`/groups/${id}/`, data)).data,
  newInviteCode: async (id: number) => (await http.post<Group>(`/groups/${id}/invite-code/`)).data,
  join: async (code: string) => (await http.post<Group>('/groups/join/', { code })).data,
  start: async (id: number, orderMode: OrderMode) => (await http.post<Group>(`/groups/${id}/start/`, { order_mode: orderMode })).data,
  setOrder: async (id: number, memberships: number[]) => (await http.post<Group>(`/groups/${id}/order/`, { memberships })).data,
  removeMember: async (id: number, membership: number) => (await http.post<Group>(`/groups/${id}/remove-member/`, { membership })).data,
  cancel: async (id: number) => (await http.post<Group>(`/groups/${id}/cancel/`)).data,
  leave: async (id: number) => {
    await http.post(`/groups/${id}/leave/`)
  },
  rounds: async (id: number) => (await http.get<Round[]>(`/groups/${id}/rounds/`)).data,
  history: async (id: number) => (await http.get<History>(`/groups/${id}/history/`)).data,
  activity: async (id: number) => (await http.get<ActivityEntry[]>(`/groups/${id}/activity/`)).data,
  /** The history as a file. Filters are optional; empty ones are not sent. */
  exportHistory: async (id: number, format: 'csv' | 'pdf', filters: ExportFilters = {}) => {
    const params = Object.fromEntries(Object.entries(filters).filter(([, v]) => v))
    const response = await http.get<Blob>(`/groups/${id}/export/${format}/`, { params, responseType: 'blob' })
    return { blob: response.data, disposition: response.headers['content-disposition'] as unknown }
  },
}

export const roundsApi = {
  close: async (id: number) => (await http.post<Round>(`/rounds/${id}/close/`)).data,
}

export const contributionsApi = {
  setStatus: async (id: number, status: ContributionStatus) => (await http.patch<Contribution>(`/contributions/${id}/`, { status })).data,
  /** The admin marks a late fee as collected, waives it, or puts it back as pending. */
  setFee: async (id: number, status: Exclude<FeeStatus, 'sin_multa'>) => (await http.post<Contribution>(`/contributions/${id}/fee/`, { status })).data,
}

export const notificationsApi = {
  list: async (page = 1, unreadOnly = false) =>
    (await http.get<Page<AppNotification>>('/notifications/', { params: { page, ...(unreadOnly ? { unread: 1 } : {}) } })).data,
  unreadCount: async () => (await http.get<{ count: number }>('/notifications/unread-count/')).data.count,
  markRead: async (id: number) => (await http.post<AppNotification>(`/notifications/${id}/read/`)).data,
  markAllRead: async () => (await http.post<{ updated: number }>('/notifications/read-all/')).data.updated,
}

export const pushApi = {
  key: async () => (await http.get<{ enabled: boolean; public_key: string | null }>('/push/public-key/')).data,
  subscribe: async (subscription: PushSubscriptionJSON) => {
    await http.post('/push/subscribe/', subscription)
  },
  unsubscribe: async (endpoint: string) => {
    await http.post('/push/unsubscribe/', { endpoint })
  },
  devices: async () => (await http.get<PushDevice[]>('/push/devices/')).data,
  test: async () => (await http.post<{ sent: number }>('/push/test/')).data,
}

export const dashboardApi = {
  get: async () => (await http.get<Dashboard>('/dashboard/')).data,
}
