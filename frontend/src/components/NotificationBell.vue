<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { AppNotification } from '@/api/types'
import { useNotificationsStore } from '@/stores/notifications'
import Icon from './Icon.vue'
import NotificationItem from './NotificationItem.vue'

const store = useNotificationsStore()
const router = useRouter()
const route = useRoute()

const open = ref(false)
const root = ref<HTMLElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)
const badge = computed(() => (store.unread > 9 ? '9+' : String(store.unread)))
const label = computed(() => (store.unread ? `Notificaciones, ${store.unread} sin leer` : 'Notificaciones, ninguna sin leer'))

async function toggle() {
  open.value = !open.value
  if (open.value) await store.loadLatest()
}

function close(returnFocus = false) {
  open.value = false
  if (returnFocus) trigger.value?.focus()
}

async function openItem(item: AppNotification) {
  close()
  await store.markRead(item)
  if (item.group) await router.push({ name: 'group', params: { id: item.group } })
}

async function markAll() {
  await store.markAllRead()
}

function onOutside(event: MouseEvent) {
  if (open.value && root.value && !root.value.contains(event.target as Node)) close()
}
function onKey(event: KeyboardEvent) {
  if (open.value && event.key === 'Escape') close(true)
}

onMounted(() => {
  document.addEventListener('click', onOutside)
  document.addEventListener('keydown', onKey)
})
onUnmounted(() => {
  document.removeEventListener('click', onOutside)
  document.removeEventListener('keydown', onKey)
})
watch(() => route.fullPath, () => close())
</script>

<template>
  <div ref="root" class="relative">
    <button ref="trigger" type="button" class="btn btn-ghost relative min-h-11 min-w-11 px-3 sm:px-4" :aria-label="label" :aria-expanded="open" aria-controls="bell-panel" @click="toggle">
      <Icon name="bell" />
      <span v-if="store.unread" class="absolute right-0.5 top-0.5 grid min-w-5 place-items-center rounded-full bg-secondary px-1 text-xs font-bold leading-5 text-secondary-content" aria-hidden="true">{{ badge }}</span>
    </button>

    <div v-if="open" id="bell-panel" class="fixed inset-x-3 top-[calc(4.25rem+var(--demo-bar,0px))] z-50 rounded-[16px] border border-base-300 bg-base-100 p-2 shadow-xl sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2 sm:w-96" role="region" aria-label="Últimas notificaciones">
      <div class="flex items-center justify-between gap-2 px-3 py-2">
        <h2 class="font-display text-lg font-bold">Notificaciones</h2>
        <button type="button" class="btn btn-ghost btn-sm min-h-11" :disabled="!store.unread" @click="markAll">Marcar todas como leídas</button>
      </div>
      <p v-if="store.loadingLatest && !store.latest.length" class="px-3 py-6 text-center text-base-content/70" role="status">Cargando…</p>
      <p v-else-if="!store.latest.length" class="px-3 py-6 text-center text-base-content/70">Todavía no tienes notificaciones. Aquí verás los avisos de pagos, turnos y rondas.</p>
      <ul v-else class="max-h-[60vh] overflow-y-auto">
        <li v-for="n in store.latest" :key="n.id"><NotificationItem :item="n" @open="openItem" /></li>
      </ul>
      <div class="border-t border-base-300 p-2 text-center">
        <RouterLink to="/notifications" class="link min-h-11 inline-flex items-center font-medium" @click="close()">Ver todas</RouterLink>
      </div>
    </div>
  </div>
</template>
