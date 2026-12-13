<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { fieldErrors, rulesSchema } from '@/api/schemas'
import type { Contribution, ContributionStatus, FeeStatus, Group, Membership, OrderMode } from '@/api/types'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import ContributionRow from '@/components/ContributionRow.vue'
import CopyCodeButton from '@/components/CopyCodeButton.vue'
import EmptyState from '@/components/EmptyState.vue'
import ExportHistory from '@/components/ExportHistory.vue'
import FeeRulesCard from '@/components/FeeRulesCard.vue'
import Icon from '@/components/Icon.vue'
import LateFeeFields, { type RulesForm } from '@/components/LateFeeFields.vue'
import ParticipantList from '@/components/ParticipantList.vue'
import RoundCard from '@/components/RoundCard.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import TurnWheel, { type WheelSegment } from '@/components/TurnWheel.vue'
import { useGroupsStore } from '@/stores/groups'
import { useUiStore } from '@/stores/ui'
import { apiFieldErrors, errorMessage } from '@/utils/errors'
import { FEE_STATUS_LABEL, FREQUENCY_LABEL, activityLabel, formatAmount, formatDate, formatDateTime } from '@/utils/format'
import { focusFirstError } from '@/utils/focus'

const props = defineProps<{ id: string }>()
const router = useRouter()
const route = useRoute()
const store = useGroupsStore()
const ui = useUiStore()

const groupId = computed(() => Number(props.id))
const group = computed(() => store.current)
const loading = ref(true)
const notFound = ref(false)
const busy = ref(false)
const busyContribution = ref<number | null>(null)
type Tab = 'history' | 'people' | 'activity'
const TABS: Tab[] = ['history', 'people', 'activity']
/** The open section lives in the URL (?tab=), so it survives a reload and can be shared. */
const tab = computed<Tab>({
  get: () => (TABS.includes(route.query.tab as Tab) ? (route.query.tab as Tab) : 'history'),
  set: (value) => void router.replace({ query: { ...route.query, tab: value } }),
})

// --- Loading ---------------------------------------------------------------------------------

async function load() {
  loading.value = true
  notFound.value = false
  try {
    await store.reload(groupId.value)
  } catch (e) {
    notFound.value = true
    ui.error(errorMessage(e, 'No se pudo cargar el pasanaku.'))
  } finally {
    loading.value = false
  }
}
onMounted(load)
watch(groupId, load)

// --- Derived state ---------------------------------------------------------------------------

const rounds = computed(() => store.history?.rounds ?? [])
const round = computed(() => group.value?.current_round ?? null)
const sortedMembers = computed(() => [...(group.value?.members ?? [])].sort((a, b) => (a.order ?? 999) - (b.order ?? 999)))
const isDraft = computed(() => group.value?.status === 'borrador')
const isRunning = computed(() => group.value?.status === 'activo' || group.value?.status === 'finalizado')
const pendingCount = computed(() => (round.value ? round.value.total_count - round.value.paid_count : 0))
const isBeneficiary = computed(() => !!round.value && round.value.beneficiary.id === group.value?.my_membership_id)
const canClose = computed(() => group.value?.status === 'activo' && !!round.value && pendingCount.value === 0)
const collectedIds = computed(() => rounds.value.filter((r) => r.status === 'cerrada').map((r) => r.beneficiary.id))

const segments = computed<WheelSegment[]>(() =>
  rounds.value.map((r) => ({
    id: r.id,
    name: r.beneficiary.user.display_name,
    status: r.status === 'cerrada' ? 'closed' : r.status === 'en_curso' ? 'current' : 'pending',
  })),
)
const wheelTitle = computed(() => {
  if (group.value?.status === 'finalizado') return 'Terminó'
  return round.value ? `Ronda ${round.value.number} de ${group.value?.rounds_total}` : ''
})

function rowMode(c: Contribution): 'admin' | 'self' | 'readonly' {
  const g = group.value
  if (!g || g.status !== 'activo' || round.value?.status !== 'en_curso') return 'readonly'
  if (g.is_admin) return 'admin'
  return c.membership.id === g.my_membership_id && g.allows_self_payment ? 'self' : 'readonly'
}

// --- Order (draft) ---------------------------------------------------------------------------

const draftOrder = ref<Membership[]>([])
const orderDirty = ref(false)
watch(
  sortedMembers,
  (list) => {
    draftOrder.value = [...list]
    orderDirty.value = false
  },
  { immediate: true },
)
const orderSaved = computed(() => sortedMembers.value.length > 0 && sortedMembers.value.every((m) => m.order !== null))

function move(index: number, delta: -1 | 1) {
  const list = [...draftOrder.value]
  const target = index + delta
  if (target < 0 || target >= list.length) return
  ;[list[index], list[target]] = [list[target], list[index]]
  draftOrder.value = list
  orderDirty.value = true
}

// Leaving with an order that was moved but not saved loses it: ask first.
onBeforeRouteLeave(() => (orderDirty.value ? window.confirm('Has cambiado el orden de cobro y no lo has guardado. ¿Salir sin guardarlo?') : true))
function warnBeforeUnload(event: BeforeUnloadEvent) {
  if (orderDirty.value) event.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', warnBeforeUnload))
onUnmounted(() => window.removeEventListener('beforeunload', warnBeforeUnload))

// --- Start mode ------------------------------------------------------------------------------

const orderMode = ref<OrderMode>('random')
const canStart = computed(() => (group.value?.members_count ?? 0) >= 2 && (orderMode.value === 'random' || (orderSaved.value && !orderDirty.value)))

// --- Confirmations and actions ---------------------------------------------------------------

type ConfirmKind = 'start' | 'order' | 'close' | 'cancel' | 'leave' | 'code' | 'remove'
const confirmKind = ref<ConfirmKind | null>(null)
const memberToRemove = ref<Membership | null>(null)

function askRemove(member: Membership) {
  memberToRemove.value = member
  confirmKind.value = 'remove'
}

// --- Number of people (draft only) -----------------------------------------------------------

const seats = ref(2)
const seatsError = ref('')
watch(() => group.value?.max_participants, (n) => n && (seats.value = n), { immediate: true })
const seatsDirty = computed(() => !!group.value && seats.value !== group.value.max_participants)

async function saveSeats() {
  const g = group.value
  if (!g) return
  seatsError.value = ''
  if (!Number.isInteger(seats.value) || seats.value < 2 || seats.value > 50) {
    seatsError.value = 'Pon un número entre 2 y 50.'
    return
  }
  if (seats.value < g.members_count) {
    seatsError.value = `Ya hay ${g.members_count} personas en el grupo: quita a alguien antes de bajar el número.`
    return
  }
  busy.value = true
  try {
    await store.update(g.id, { max_participants: seats.value })
    ui.success(`Ahora el grupo es de ${seats.value} personas.`)
  } catch (e) {
    seatsError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}

const CONFIRM = computed(() => {
  const g = group.value
  return {
    start: {
      title: 'Iniciar el pasanaku',
      text: `Se crearán ${g?.members_count} rondas, una por participante, con el orden ${orderMode.value === 'random' ? 'sorteado al azar' : 'que has definido'}. Después no se podrán cambiar el orden, el importe ni los participantes.`,
      label: 'Iniciar pasanaku',
      danger: false,
    },
    order: { title: 'Guardar el orden de cobro', text: 'Los participantes verán este orden. Podrás cambiarlo hasta que inicies el pasanaku.', label: 'Guardar orden', danger: false },
    close: {
      title: `Cerrar la ronda ${round.value?.number ?? ''}`,
      text: isBeneficiary.value
        ? 'Confirmas que ya recibiste el dinero fuera de la app. La ronda quedará cerrada y empezará la siguiente.'
        : `Confirmas que ${round.value?.beneficiary.user.display_name ?? 'quien cobra'} ya recibió el dinero fuera de la app. La ronda quedará cerrada y empezará la siguiente.`,
      label: isBeneficiary.value ? 'Cobrado' : 'Cerrar ronda',
      danger: false,
    },
    cancel: { title: 'Cancelar el grupo', text: 'El grupo se cancelará y nadie podrá unirse. No se puede deshacer.', label: 'Cancelar grupo', danger: true },
    leave: { title: 'Salir del grupo', text: 'Dejarás de ver este pasanaku. Podrás volver a entrar con el código mientras no haya empezado.', label: 'Salir del grupo', danger: true },
    remove: {
      title: `Quitar a ${memberToRemove.value?.user.display_name ?? 'este participante'}`,
      text: 'Dejará de ver el grupo y su sitio quedará libre. Si quieres que no pueda volver a entrar con el enlace que ya compartiste, genera después un código nuevo.',
      label: 'Quitar del grupo',
      danger: true,
    },
    code: { title: 'Generar un código nuevo', text: 'El código anterior dejará de funcionar. Quien ya esté dentro del grupo no se ve afectado.', label: 'Generar código', danger: false },
  }
})

async function run(action: () => Promise<unknown>, success: string) {
  busy.value = true
  try {
    await action()
    ui.success(success)
    confirmKind.value = null
  } catch (e) {
    ui.error(errorMessage(e))
    confirmKind.value = null
    await load()
  } finally {
    busy.value = false
  }
}

async function confirmAction() {
  const id = groupId.value
  switch (confirmKind.value) {
    case 'start':
      return run(() => store.start(id, orderMode.value), 'Pasanaku iniciado. Ya están las rondas y los aportes.')
    case 'order':
      return run(() => store.setOrder(id, draftOrder.value.map((m) => m.id)), 'Orden guardado.')
    case 'close':
      return run(() => store.closeRound(id, round.value!.id), 'Ronda cerrada.')
    case 'cancel':
      return run(() => store.cancel(id), 'Grupo cancelado.')
    case 'code':
      return run(() => store.newInviteCode(id), 'Código nuevo generado.')
    case 'remove': {
      const member = memberToRemove.value
      if (!member) return
      return run(() => store.removeMember(id, member.id), `${member.user.display_name} ya no está en el grupo.`)
    }
    case 'leave': {
      busy.value = true
      try {
        await store.leave(id)
        ui.success('Has salido del grupo.')
        await router.push({ name: 'groups' })
      } catch (e) {
        ui.error(errorMessage(e))
        confirmKind.value = null
      } finally {
        busy.value = false
      }
    }
  }
}

async function setContribution(c: Contribution, status: ContributionStatus) {
  busyContribution.value = c.id
  try {
    await store.setContribution(groupId.value, c.id, status)
    ui.success(status === 'pagado' ? `Aporte de ${c.membership.user.display_name} marcado como pagado.` : 'Aporte actualizado.')
  } catch (e) {
    ui.error(errorMessage(e))
    await load()
  } finally {
    busyContribution.value = null
  }
}

async function toggleSelfPayment() {
  const g = group.value
  if (!g) return
  busy.value = true
  try {
    await store.update(g.id, { allows_self_payment: !g.allows_self_payment })
    ui.success(!g.allows_self_payment ? 'Ahora cada participante puede marcar su aporte.' : 'Ahora solo tú marcas los aportes.')
  } catch (e) {
    ui.error(errorMessage(e))
  } finally {
    busy.value = false
  }
}

// --- Late fees: the admin collects or waives each one ----------------------------------------

async function setFee(c: Contribution, status: Exclude<FeeStatus, 'sin_multa'>) {
  busyContribution.value = c.id
  try {
    await store.setFee(groupId.value, c.id, status)
    ui.success(status === 'cobrada' ? `Multa de ${c.membership.user.display_name} marcada como cobrada.` : status === 'perdonada' ? `Multa de ${c.membership.user.display_name} perdonada.` : 'Multa dejada como pendiente.')
  } catch (e) {
    ui.error(errorMessage(e))
    await load()
  } finally {
    busyContribution.value = null
  }
}

// --- Rules of the group (fees and reminders), edited by the admin ---------------------------

const rules = reactive<RulesForm>({ late_fee_mode: 'ninguna', late_fee_value: '', late_fee_grace_days: 0, late_fee_cap: '', reminders_enabled: true, reminder_days_before: 2 })
const ruleErrors = ref<Record<string, string>>({})
const savingRules = ref(false)

function loadRules(g: Group) {
  rules.late_fee_mode = g.late_fee_mode
  rules.late_fee_value = g.late_fee_mode === 'ninguna' ? '' : String(Number(g.late_fee_value))
  rules.late_fee_grace_days = g.late_fee_grace_days
  rules.late_fee_cap = g.late_fee_cap ? String(Number(g.late_fee_cap)) : ''
  rules.reminders_enabled = g.reminders_enabled
  rules.reminder_days_before = g.reminder_days_before
}
// Only what the server says resets the form, so a reload after another action never erases what the admin is typing
watch(
  () => group.value && [group.value.id, group.value.late_fee_mode, group.value.late_fee_value, group.value.late_fee_grace_days, group.value.late_fee_cap, group.value.reminders_enabled, group.value.reminder_days_before].join('|'),
  () => group.value && loadRules(group.value),
  { immediate: true },
)

async function saveRules() {
  const g = group.value
  if (!g) return
  ruleErrors.value = {}
  const parsed = rulesSchema.safeParse(rules)
  if (!parsed.success) {
    ruleErrors.value = fieldErrors(parsed.error)
    return focusFirstError(ruleErrors.value)
  }
  const d = parsed.data
  const sinMulta = d.late_fee_mode === 'ninguna'
  savingRules.value = true
  try {
    // Once the pasanaku has started only the reminders can change: the fee rules stay as everyone agreed
    await store.update(g.id, g.status === 'borrador'
      ? { late_fee_mode: d.late_fee_mode, late_fee_value: sinMulta ? '0' : d.late_fee_value.replace(',', '.'), late_fee_grace_days: d.late_fee_grace_days, late_fee_cap: sinMulta || !d.late_fee_cap ? null : d.late_fee_cap.replace(',', '.'), reminders_enabled: d.reminders_enabled, reminder_days_before: d.reminder_days_before }
      : { reminders_enabled: d.reminders_enabled, reminder_days_before: d.reminder_days_before })
    ui.success('Reglas guardadas.')
  } catch (e) {
    ruleErrors.value = apiFieldErrors(e)
    if (Object.keys(ruleErrors.value).length) focusFirstError(ruleErrors.value)
    else ui.error(errorMessage(e))
  } finally {
    savingRules.value = false
  }
}
</script>

<template>
  <div>
    <RouterLink to="/groups" class="btn btn-ghost -ml-3 min-h-11"><Icon name="back" /> Mis pasanakus</RouterLink>

    <div v-if="loading && !group" class="mt-4 grid gap-4">
      <p class="sr-only" role="status">Cargando el pasanaku…</p>
      <SkeletonCard v-for="n in 3" :key="n" />
    </div>

    <EmptyState v-else-if="notFound || !group" title="No encontramos este pasanaku" text="Puede que no participes en él o que el enlace no sea correcto.">
      <RouterLink to="/groups" class="btn btn-primary min-h-11">Ir a mis pasanakus</RouterLink>
    </EmptyState>

    <template v-else>
      <header class="mt-2 flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <h1 class="break-words text-3xl font-bold">{{ group.name }}</h1>
          <p v-if="group.description" class="mt-1 text-base-content/80">{{ group.description }}</p>
        </div>
        <StatusBadge kind="group" :status="group.status" />
      </header>

      <dl class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div class="rounded-[14px] border border-base-300 bg-base-100 p-3">
          <dt class="text-sm text-base-content/70">Aporte por ronda</dt>
          <dd class="num font-display text-xl font-bold text-primary">{{ formatAmount(group.amount, group.currency) }}</dd>
        </div>
        <div class="rounded-[14px] border border-base-300 bg-base-100 p-3">
          <dt class="text-sm text-base-content/70">Frecuencia</dt>
          <dd class="font-semibold capitalize">{{ group.frequency }}</dd>
          <dd class="text-xs text-base-content/70">{{ FREQUENCY_LABEL[group.frequency] }}</dd>
        </div>
        <div class="rounded-[14px] border border-base-300 bg-base-100 p-3">
          <dt class="text-sm text-base-content/70">Participantes</dt>
          <dd class="font-semibold">{{ group.members_count }} de {{ group.max_participants }}</dd>
        </div>
        <div class="rounded-[14px] border border-base-300 bg-base-100 p-3">
          <dt class="text-sm text-base-content/70">Empieza</dt>
          <dd class="font-semibold">{{ formatDate(group.start_date) }}</dd>
        </div>
      </dl>

      <FeeRulesCard :group="group" />

      <details v-if="group.is_admin && (isDraft || group.status === 'activo')" class="mt-3 rounded-[14px] border border-base-300 bg-base-100 p-4">
        <summary class="min-h-11 cursor-pointer font-medium text-primary">{{ isDraft ? 'Cambiar las reglas de multas y avisos' : 'Cambiar los recordatorios' }}</summary>
        <form class="mt-3" novalidate @submit.prevent="saveRules">
          <LateFeeFields :form="rules" :errors="ruleErrors" :amount="group.amount" :currency="group.currency" :show-fees="isDraft" />
          <p v-if="!isDraft" class="mb-3 text-sm text-base-content/70">Las reglas de la multa ya no se pueden cambiar porque el pasanaku está en marcha.</p>
          <button type="submit" class="btn btn-primary min-h-11" :disabled="savingRules">
            <span v-if="savingRules" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
            {{ savingRules ? 'Guardando…' : 'Guardar reglas' }}
          </button>
        </form>
      </details>

      <!-- DRAFT -->
      <template v-if="isDraft">
        <section v-if="group.is_admin && group.invite_code" class="mt-6 rounded-[20px] border border-base-300 bg-base-100 p-5" aria-labelledby="invite">
          <h2 id="invite" class="text-xl font-bold">Invita a los participantes</h2>
          <p class="mt-1 text-base-content/70">Manda el enlace por el chat: quien lo abra entra directo a unirse al grupo, sin tener que buscar dónde poner el código.</p>
          <div class="mt-3"><CopyCodeButton :code="group.invite_code" :group-name="group.name" /></div>
          <button type="button" class="btn btn-ghost mt-3 min-h-11" :disabled="busy" @click="confirmKind = 'code'"><Icon name="key" /> Generar un código nuevo</button>
        </section>

        <section class="mt-6 rounded-[20px] border border-base-300 bg-base-100 p-5" aria-labelledby="people-draft">
          <h2 id="people-draft" class="text-xl font-bold">Participantes y orden de cobro</h2>
          <p v-if="group.is_admin" class="mt-1 text-base-content/70">Si quieres un orden propio, muévelos y guárdalo. Si no, puedes sortearlo al iniciar.</p>
          <ParticipantList
            class="mt-2"
            :members="group.is_admin ? draftOrder : sortedMembers"
            :admin-id="group.admin.id"
            :my-membership-id="group.my_membership_id"
            :reorderable="group.is_admin && draftOrder.length > 1"
            :removable="group.is_admin"
            :busy="busy"
            @move="move"
            @remove="askRemove"
          />
          <form v-if="group.is_admin" class="mt-4 flex flex-wrap items-end gap-3 border-t border-base-300 pt-4" novalidate @submit.prevent="saveSeats">
            <div>
              <label for="seats" class="mb-1 block font-medium">Cantidad de personas del grupo</label>
              <input
                id="seats"
                v-model.number="seats"
                type="number"
                inputmode="numeric"
                min="2"
                max="50"
                class="input input-bordered min-h-12 w-32"
                :aria-invalid="!!seatsError"
                :aria-describedby="seatsError ? 'seats-error' : 'seats-hint'"
              />
            </div>
            <button type="submit" class="btn btn-outline min-h-12" :disabled="busy || !seatsDirty">Guardar cantidad</button>
            <p id="seats-hint" class="w-full text-sm text-base-content/70">Ahora hay {{ group.members_count }} de {{ group.max_participants }}. Puedes cambiarlo hasta que inicies el pasanaku.</p>
            <p v-if="seatsError" id="seats-error" class="w-full text-sm font-medium text-error" role="alert">{{ seatsError }}</p>
          </form>
          <button v-if="group.is_admin && draftOrder.length > 1" type="button" class="btn btn-outline mt-3 min-h-11" :disabled="busy || !orderDirty" @click="confirmKind = 'order'">
            Guardar el orden
          </button>
        </section>

        <section v-if="group.is_admin" class="mt-6 rounded-[20px] border-2 border-primary bg-base-100 p-5" aria-labelledby="start">
          <h2 id="start" class="text-xl font-bold">Iniciar el pasanaku</h2>
          <fieldset class="mt-3">
            <legend class="mb-2 font-medium">¿Cómo se decide quién cobra primero?</legend>
            <label class="mb-2 flex cursor-pointer items-start gap-3">
              <input v-model="orderMode" type="radio" value="random" class="radio radio-primary mt-1" />
              <span>Al azar<span class="block text-sm text-base-content/70">La app sortea el orden al iniciar.</span></span>
            </label>
            <label class="flex cursor-pointer items-start gap-3">
              <input v-model="orderMode" type="radio" value="manual" class="radio radio-primary mt-1" />
              <span>El orden que he definido<span class="block text-sm text-base-content/70">Guarda el orden en la lista de arriba antes de iniciar.</span></span>
            </label>
          </fieldset>
          <p v-if="group.members_count < 2" class="mt-3 text-sm font-medium text-error" role="status">Hacen falta al menos 2 participantes para iniciar.</p>
          <p v-else-if="orderMode === 'manual' && !canStart" class="mt-3 text-sm font-medium text-error" role="status">Guarda primero el orden de cobro.</p>
          <button type="button" class="btn btn-primary mt-4 min-h-12" :disabled="busy || !canStart" @click="confirmKind = 'start'"><Icon name="repeat" /> Iniciar pasanaku</button>
          <button type="button" class="btn btn-ghost btn-error ml-2 mt-4 min-h-12" :disabled="busy" @click="confirmKind = 'cancel'">Cancelar grupo</button>
        </section>

        <div v-else class="mt-6">
          <button type="button" class="btn btn-outline btn-error min-h-11" :disabled="busy" @click="confirmKind = 'leave'">Salir del grupo</button>
          <p class="mt-2 text-sm text-base-content/70">Esperando a que {{ group.admin.display_name }} inicie el pasanaku.</p>
        </div>
      </template>

      <EmptyState v-else-if="group.status === 'cancelado'" class="mt-6" title="Este grupo se canceló antes de empezar" text="No se registraron rondas ni aportes." />

      <!-- RUNNING / FINISHED -->
      <template v-else-if="isRunning">
        <section class="mt-6 rounded-[20px] border border-base-300 bg-base-100 p-5" aria-labelledby="wheel">
          <h2 id="wheel" class="sr-only">Rueda de turnos</h2>
          <TurnWheel :segments="segments">
            <p class="font-display text-2xl font-extrabold leading-tight">{{ wheelTitle }}</p>
            <p v-if="round" class="mt-1 text-sm">Cobra <strong>{{ round.beneficiary.user.display_name }}</strong></p>
            <p v-if="round" class="text-sm text-base-content/70">{{ round.paid_count }}/{{ round.total_count }} aportes pagados</p>
            <p v-else class="mt-1 text-sm text-base-content/70">Todos han cobrado</p>
          </TurnWheel>
        </section>

        <div v-if="round" class="mt-6">
          <RoundCard :round="round" :currency="group.currency" featured>
            <ul class="mt-4 divide-y divide-base-300">
              <ContributionRow
                v-for="c in round.contributions"
                :key="c.id"
                :contribution="c"
                :currency="group.currency"
                :is-mine="c.membership.id === group.my_membership_id"
                :mode="rowMode(c)"
                :busy="busyContribution === c.id"
                :can-manage-fee="group.is_admin"
                @set="(status) => setContribution(c, status)"
                @fee="(status) => setFee(c, status)"
              />
            </ul>
            <p v-if="group.is_admin" class="mt-3 text-sm text-base-content/70">Toca el estado de una persona para cambiarlo. Márcalo como pagado cuando el dinero ya se haya entregado fuera de la app.</p>
            <div v-if="group.is_admin || isBeneficiary" class="mt-4 border-t border-base-300 pt-4">
              <button type="button" class="btn btn-primary min-h-12" :disabled="busy || !canClose" @click="confirmKind = 'close'">
                <Icon name="check" /> {{ isBeneficiary ? `Cobrado · cerrar la ronda ${round.number}` : `Cerrar la ronda ${round.number}` }}
              </button>
              <p v-if="!canClose" class="mt-2 text-sm font-medium text-error" role="status">
                Faltan {{ pendingCount }} {{ pendingCount === 1 ? 'aporte' : 'aportes' }} por marcar como pagados.
              </p>
            </div>
          </RoundCard>
        </div>

        <EmptyState v-else class="mt-6" title="El pasanaku ha terminado" text="Todas las rondas están cerradas. Puedes consultar el historial completo debajo." />

        <label v-if="group.is_admin && group.status === 'activo'" class="mt-4 flex cursor-pointer items-start gap-3 rounded-[14px] border border-base-300 bg-base-100 p-4">
          <input type="checkbox" class="toggle toggle-primary mt-0.5" :checked="group.allows_self_payment" :disabled="busy" @change="toggleSelfPayment" />
          <span>
            <span class="font-medium">Cada participante marca su propio aporte</span>
            <span class="block text-sm text-base-content/70">Si lo desactivas, solo tú marcas los aportes.</span>
          </span>
        </label>

        <div class="mt-8" role="group" aria-label="Más información del grupo">
          <div class="flex gap-1 overflow-x-auto border-b border-base-300">
            <button
              v-for="t in [{ id: 'history', label: 'Historial de rondas', icon: 'repeat' }, { id: 'people', label: 'Participantes', icon: 'users' }, { id: 'activity', label: 'Actividad', icon: 'list' }] as const"
              :key="t.id"
              type="button"
              class="btn btn-ghost min-h-12 shrink-0 rounded-b-none border-b-2"
              :class="tab === t.id ? 'border-primary font-bold text-primary' : 'border-transparent'"
              :aria-pressed="tab === t.id"
              @click="tab = t.id"
            >
              <Icon :name="t.icon" :size="18" /> {{ t.label }}
            </button>
          </div>
        </div>

        <section v-show="tab === 'history'" aria-labelledby="h-history" class="mt-4 grid gap-3">
          <h2 id="h-history" class="sr-only">Historial de rondas</h2>
          <ExportHistory :group-id="group.id" />
          <RoundCard v-for="r in rounds" :key="r.id" :round="r" :currency="group.currency">
            <details class="mt-3">
              <summary class="min-h-11 font-medium text-primary">Ver aportes de la ronda {{ r.number }}</summary>
              <ul class="divide-y divide-base-300">
                <li v-for="c in r.contributions" :key="c.id" class="flex flex-wrap items-center justify-between gap-2 py-2">
                  <span>{{ c.membership.user.display_name }}<span v-if="c.paid_at" class="text-sm text-base-content/70"> · {{ formatDateTime(c.paid_at) }}</span></span>
                  <span class="flex flex-wrap items-center gap-2">
                    <span v-if="c.fee_status !== 'sin_multa'" class="text-sm text-base-content/80">{{ FEE_STATUS_LABEL[c.fee_status] }}: <span class="num">{{ formatAmount(c.late_fee, group.currency) }}</span></span>
                    <StatusBadge kind="contribution" :status="c.status" />
                  </span>
                </li>
              </ul>
            </details>
          </RoundCard>
        </section>

        <section v-show="tab === 'people'" aria-labelledby="h-people" class="mt-4 rounded-[20px] border border-base-300 bg-base-100 p-5">
          <h2 id="h-people" class="sr-only">Participantes</h2>
          <ParticipantList :members="sortedMembers" :admin-id="group.admin.id" :my-membership-id="group.my_membership_id" :current-beneficiary-id="round?.beneficiary.id ?? null" :collected-ids="collectedIds" />
        </section>

        <section v-show="tab === 'activity'" aria-labelledby="h-activity" class="mt-4 rounded-[20px] border border-base-300 bg-base-100 p-5">
          <h2 id="h-activity" class="sr-only">Actividad</h2>
          <ol v-if="store.activity.length" class="divide-y divide-base-300">
            <li v-for="a in store.activity" :key="a.id" class="py-3">
              <p>
                <strong>{{ a.user?.display_name ?? 'Alguien' }}</strong> {{ activityLabel(a.action) }}
                <span v-if="a.detail" class="text-base-content/70"> · {{ a.detail }}</span>
              </p>
              <p class="text-sm text-base-content/70">{{ formatDateTime(a.created_at) }}</p>
            </li>
          </ol>
          <p v-else class="text-base-content/70">Todavía no hay actividad registrada.</p>
        </section>
      </template>

      <ConfirmDialog
        :open="!!confirmKind"
        :title="CONFIRM[confirmKind ?? 'start'].title"
        :text="CONFIRM[confirmKind ?? 'start'].text"
        :confirm-label="CONFIRM[confirmKind ?? 'start'].label"
        :danger="CONFIRM[confirmKind ?? 'start'].danger"
        :busy="busy"
        @confirm="confirmAction"
        @cancel="confirmKind = null"
      />
    </template>
  </div>
</template>
