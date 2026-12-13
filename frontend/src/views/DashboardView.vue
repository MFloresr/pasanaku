<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { dashboardApi } from '@/api/endpoints'
import type { Dashboard } from '@/api/types'
import EmptyState from '@/components/EmptyState.vue'
import GroupCard from '@/components/GroupCard.vue'
import Icon from '@/components/Icon.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import { usePush } from '@/composables/usePush'
import { useAuthStore } from '@/stores/auth'
import { useGroupsStore } from '@/stores/groups'
import { useUiStore } from '@/stores/ui'
import { errorMessage } from '@/utils/errors'
import { formatAmount, formatDate } from '@/utils/format'

const auth = useAuthStore()
const groups = useGroupsStore()
const ui = useUiStore()

const data = ref<Dashboard | null>(null)
const loading = ref(true)

// An invitation (not an obligation) to turn the reminders on in this phone; it can be dismissed for good
const push = usePush()
const NUDGE_KEY = 'pasanaku-push-nudge'
const nudgeHidden = ref(false)
try {
  nudgeHidden.value = localStorage.getItem(NUDGE_KEY) === 'no'
} catch {
  /* shown, nothing to remember */
}
function hideNudge() {
  nudgeHidden.value = true
  try {
    localStorage.setItem(NUDGE_KEY, 'no')
  } catch {
    /* only for this visit */
  }
}

const activeGroups = computed(() => groups.list.filter((g) => g.status === 'activo' || g.status === 'borrador').slice(0, 4))

onMounted(async () => {
  try {
    const [d] = await Promise.all([dashboardApi.get(), groups.loadList()])
    data.value = d
    void push.refresh()
  } catch (e) {
    ui.error(errorMessage(e, 'No se pudo cargar tu resumen.'))
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <h1 class="text-3xl font-bold">Hola, {{ auth.user?.display_name }}</h1>
    <p class="mt-1 text-base-content/70">Esto es lo que tienes en tus pasanakus.</p>

    <aside v-if="push.state.value === 'off' && !nudgeHidden && !loading" class="mt-5 flex flex-wrap items-center gap-3 rounded-[14px] border border-primary bg-base-100 p-4" aria-label="Recordatorios">
      <Icon name="clock" :size="24" />
      <p class="min-w-0 flex-1 basis-60"><strong>¿Quieres que te avisemos?</strong> Activa los recordatorios en este móvil y te diremos cuándo vence cada aporte.</p>
      <RouterLink to="/account" class="btn btn-primary min-h-11">Activar</RouterLink>
      <button type="button" class="btn btn-ghost min-h-11" @click="hideNudge">Ahora no</button>
    </aside>

    <div v-if="loading" class="mt-6 grid gap-4 sm:grid-cols-2">
      <p class="sr-only" role="status">Cargando tu resumen…</p>
      <SkeletonCard v-for="n in 4" :key="n" />
    </div>

    <template v-else-if="data">
      <div class="mt-6 grid gap-4 sm:grid-cols-2">
        <section class="rounded-[20px] border border-base-300 bg-base-100 p-5" aria-labelledby="next-pay">
          <h2 id="next-pay" class="flex items-center gap-2 text-lg font-bold"><Icon name="clock" /> Tu próximo aporte</h2>
          <template v-if="data.next_payment">
            <p class="num mt-3 font-display text-3xl font-extrabold text-primary">{{ formatAmount(data.next_payment.amount, data.next_payment.group.currency) }}</p>
            <p class="mt-1">{{ data.next_payment.group.name }} · ronda {{ data.next_payment.round_number }}</p>
            <p class="text-sm" :class="data.next_payment.status === 'retrasado' ? 'font-semibold text-error' : 'text-base-content/70'">
              {{ data.next_payment.status === 'retrasado' ? 'Retrasado: debía registrarse el ' : 'Fecha prevista: ' }}{{ formatDate(data.next_payment.due_date) }}
            </p>
            <RouterLink :to="{ name: 'group', params: { id: data.next_payment.group.id } }" class="btn btn-primary mt-4 min-h-11">Ver el grupo</RouterLink>
          </template>
          <p v-else class="mt-3 text-base-content/70">No tienes aportes pendientes ahora mismo.</p>
        </section>

        <section class="rounded-[20px] border border-base-300 bg-base-100 p-5" aria-labelledby="next-collect">
          <h2 id="next-collect" class="flex items-center gap-2 text-lg font-bold"><Icon name="star" /> Tu próximo cobro</h2>
          <template v-if="data.next_collection">
            <p class="num mt-3 font-display text-3xl font-extrabold text-accent">{{ formatAmount(data.next_collection.amount, data.next_collection.group.currency) }}</p>
            <p class="mt-1">{{ data.next_collection.group.name }} · ronda {{ data.next_collection.round_number }}</p>
            <p class="text-sm text-base-content/70">Fecha prevista: {{ formatDate(data.next_collection.date) }}</p>
            <RouterLink :to="{ name: 'group', params: { id: data.next_collection.group.id } }" class="btn btn-outline mt-4 min-h-11">Ver el grupo</RouterLink>
          </template>
          <p v-else class="mt-3 text-base-content/70">Todavía no tienes un cobro programado.</p>
        </section>

        <section v-if="data.fees_pending.length" class="rounded-[20px] border-2 border-error bg-base-100 p-5 sm:col-span-2" aria-labelledby="fees-pend">
          <h2 id="fees-pend" class="flex items-center gap-2 text-lg font-bold"><Icon name="alert" /> Multas pendientes</h2>
          <ul class="mt-2 divide-y divide-base-300">
            <li v-for="f in data.fees_pending" :key="f.group.id" class="flex flex-wrap items-center justify-between gap-2 py-2">
              <RouterLink :to="{ name: 'group', params: { id: f.group.id } }" class="link font-medium">{{ f.group.name }}</RouterLink>
              <span class="flex flex-wrap items-center gap-2"><span class="rounded-full bg-rose-100 px-2.5 py-0.5 font-bold tabular-nums text-rose-800 dark:bg-rose-950/60 dark:text-rose-300">{{ formatAmount(f.total, f.group.currency) }}</span> <span class="text-sm text-base-content/70">({{ f.count }} {{ f.count === 1 ? 'aporte' : 'aportes' }} con retraso)</span></span>
            </li>
          </ul>
          <p class="mt-2 text-sm text-base-content/70">Se pagan al administrador del grupo, fuera de la app, y él las marca como cobradas.</p>
        </section>

        <section class="rounded-[14px] border border-base-300 bg-base-100 p-5">
          <h2 class="text-base font-semibold text-base-content/70">Pasanakus en marcha</h2>
          <p class="mt-1 font-display text-4xl font-extrabold">{{ data.active_groups }}</p>
        </section>

        <section class="rounded-[14px] border border-base-300 bg-base-100 p-5">
          <h2 class="text-base font-semibold text-base-content/70">Aportado y recibido hasta hoy</h2>
          <dl class="mt-1 grid grid-cols-2 gap-3">
            <div>
              <dt class="text-sm text-base-content/70">Aportado</dt>
              <dd class="num font-display text-2xl font-bold">{{ formatAmount(data.total_contributed) }}</dd>
            </div>
            <div>
              <dt class="text-sm text-base-content/70">Recibido</dt>
              <dd class="num font-display text-2xl font-bold">{{ formatAmount(data.total_received) }}</dd>
            </div>
          </dl>
          <p class="mt-2 text-xs text-base-content/70">Son los aportes marcados como pagados en la app, en la moneda de cada grupo.</p>
        </section>
      </div>

      <section class="mt-10" aria-labelledby="my-groups">
        <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 id="my-groups" class="text-2xl font-bold">Acceso rápido</h2>
          <RouterLink to="/groups" class="link link-primary font-medium">Ver todos mis pasanakus</RouterLink>
        </div>
        <div v-if="activeGroups.length" class="grid gap-4 sm:grid-cols-2"><GroupCard v-for="g in activeGroups" :key="g.id" :group="g" /></div>
        <EmptyState v-else title="Todavía no participas en ningún pasanaku" text="Crea uno nuevo o únete con el código que te haya pasado el administrador.">
          <RouterLink to="/groups/new" class="btn btn-primary min-h-11"><Icon name="plus" /> Crear un pasanaku</RouterLink>
          <RouterLink to="/join" class="btn btn-outline min-h-11"><Icon name="key" /> Unirme con un código</RouterLink>
        </EmptyState>
      </section>
    </template>
  </div>
</template>
