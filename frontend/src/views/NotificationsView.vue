<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { notificationsApi } from '@/api/endpoints'
import type { AppNotification } from '@/api/types'
import EmptyState from '@/components/EmptyState.vue'
import NotificationItem from '@/components/NotificationItem.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import { useNotificationsStore } from '@/stores/notifications'
import { useUiStore } from '@/stores/ui'
import { errorMessage } from '@/utils/errors'

const PAGE_SIZE = 20
const router = useRouter()
const store = useNotificationsStore()
const ui = useUiStore()

const items = ref<AppNotification[]>([])
const count = ref(0)
const page = ref(1)
const unreadOnly = ref(false)
const loading = ref(true)
const failed = ref('')

const pages = computed(() => Math.max(1, Math.ceil(count.value / PAGE_SIZE)))

async function load() {
  loading.value = true
  failed.value = ''
  try {
    const data = await notificationsApi.list(page.value, unreadOnly.value)
    items.value = data.results
    count.value = data.count
    if (page.value > pages.value) page.value = pages.value // the list got shorter (marked as read in "sin leer")
  } catch (e) {
    failed.value = errorMessage(e, 'No se pudieron cargar las notificaciones.')
  } finally {
    loading.value = false
  }
}

async function open(item: AppNotification) {
  await store.markRead(item)
  if (item.group) await router.push({ name: 'group', params: { id: item.group } })
}

async function markAll() {
  try {
    await store.markAllRead()
    ui.success('Todas las notificaciones están leídas.')
    await load()
  } catch (e) {
    ui.error(errorMessage(e))
  }
}

watch(unreadOnly, () => {
  page.value = 1
  void load()
})
onMounted(() => {
  void load()
  void store.refreshCount()
})

function go(delta: number) {
  page.value += delta
  void load()
  window.scrollTo({ top: 0 })
}
</script>

<template>
  <div>
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="font-display text-3xl font-extrabold">Notificaciones</h1>
      <button type="button" class="btn btn-outline min-h-11" :disabled="!store.unread" @click="markAll">Marcar todas como leídas</button>
    </div>

    <div class="mt-4 flex gap-2" role="group" aria-label="Filtro">
      <button type="button" class="btn min-h-11" :class="!unreadOnly ? 'btn-primary' : 'btn-ghost'" :aria-pressed="!unreadOnly" @click="unreadOnly = false">Todas</button>
      <button type="button" class="btn min-h-11" :class="unreadOnly ? 'btn-primary' : 'btn-ghost'" :aria-pressed="unreadOnly" @click="unreadOnly = true">
        Sin leer<span v-if="store.unread"> ({{ store.unread }})</span>
      </button>
    </div>

    <SkeletonCard v-if="loading && !items.length" class="mt-4" />
    <p v-else-if="failed" class="mt-4 rounded-[12px] border border-error/40 bg-error/10 p-4 font-medium text-error" role="alert">
      {{ failed }} <button type="button" class="link" @click="load">Reintentar</button>
    </p>
    <EmptyState v-else-if="!items.length" class="mt-4" :title="unreadOnly ? 'No tienes nada sin leer' : 'Todavía no tienes notificaciones'" :text="unreadOnly ? 'Estás al día.' : 'Aquí verás los avisos de pagos, turnos y rondas de tus pasanakus.'" />
    <template v-else>
      <ul class="mt-4 divide-y divide-base-300 rounded-[20px] border border-base-300 bg-base-100 p-2" :aria-busy="loading">
        <li v-for="n in items" :key="n.id"><NotificationItem :item="n" @open="open" /></li>
      </ul>
      <nav v-if="pages > 1" class="mt-4 flex items-center justify-between gap-3" aria-label="Paginación">
        <button type="button" class="btn btn-outline min-h-11" :disabled="page <= 1 || loading" @click="go(-1)">Anterior</button>
        <p class="text-sm text-base-content/70" aria-live="polite">Página {{ page }} de {{ pages }}</p>
        <button type="button" class="btn btn-outline min-h-11" :disabled="page >= pages || loading" @click="go(1)">Siguiente</button>
      </nav>
    </template>
  </div>
</template>
