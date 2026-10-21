<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { GroupStatus } from '@/api/types'
import EmptyState from '@/components/EmptyState.vue'
import GroupCard from '@/components/GroupCard.vue'
import Icon from '@/components/Icon.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import { useGroupsStore } from '@/stores/groups'
import { useUiStore } from '@/stores/ui'
import { errorMessage } from '@/utils/errors'

const route = useRoute()
const router = useRouter()
const groups = useGroupsStore()
const ui = useUiStore()
const loading = ref(!groups.listLoaded)
type Filter = 'all' | GroupStatus
/** The status filter lives in the URL (?estado=), so it survives a reload and can be shared. */
const filter = computed<Filter>({
  get: () => (['activo', 'borrador', 'finalizado', 'cancelado'].includes(route.query.estado as string) ? (route.query.estado as GroupStatus) : 'all'),
  set: (value) => void router.replace({ query: value === 'all' ? {} : { estado: value } }),
})

const FILTERS: { value: Filter; label: string }[] = [
  { value: 'all', label: 'Todos' },
  { value: 'activo', label: 'En marcha' },
  { value: 'borrador', label: 'Sin iniciar' },
  { value: 'finalizado', label: 'Finalizados' },
  { value: 'cancelado', label: 'Cancelados' },
]

const visible = computed(() => (filter.value === 'all' ? groups.list : groups.list.filter((g) => g.status === filter.value)))

onMounted(async () => {
  try {
    await groups.loadList()
  } catch (e) {
    ui.error(errorMessage(e, 'No se pudieron cargar tus pasanakus.'))
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="text-3xl font-bold">Mis pasanakus</h1>
        <p class="mt-1 text-base-content/70">Los grupos que administras y en los que participas.</p>
      </div>
      <div class="flex flex-wrap gap-2">
        <RouterLink to="/join" class="btn btn-outline min-h-11"><Icon name="key" /> Unirme con un código</RouterLink>
        <RouterLink to="/groups/new" class="btn btn-primary min-h-11"><Icon name="plus" /> Nuevo pasanaku</RouterLink>
      </div>
    </div>

    <div class="mt-6 flex flex-wrap gap-2" role="group" aria-label="Filtrar por estado">
      <button
        v-for="f in FILTERS"
        :key="f.value"
        type="button"
        class="btn btn-sm min-h-11 rounded-full"
        :class="filter === f.value ? 'btn-primary' : 'btn-ghost border-base-300'"
        :aria-pressed="filter === f.value"
        @click="filter = f.value"
      >
        {{ f.label }}
      </button>
    </div>

    <div v-if="loading" class="mt-6 grid gap-4 sm:grid-cols-2">
      <p class="sr-only" role="status">Cargando tus pasanakus…</p>
      <SkeletonCard v-for="n in 4" :key="n" />
    </div>
    <section v-else-if="visible.length" class="mt-6" aria-labelledby="list-title">
      <h2 id="list-title" class="sr-only">Tus pasanakus</h2>
      <div class="grid gap-4 sm:grid-cols-2"><GroupCard v-for="g in visible" :key="g.id" :group="g" /></div>
    </section>
    <div v-else class="mt-6">
      <EmptyState
        :title="groups.list.length ? 'No hay grupos con ese estado' : 'Aquí aparecerán tus pasanakus'"
        :text="groups.list.length ? 'Prueba con otro filtro.' : 'Crea uno nuevo o únete con un código de invitación.'"
      >
        <RouterLink v-if="!groups.list.length" to="/groups/new" class="btn btn-primary min-h-11"><Icon name="plus" /> Crear un pasanaku</RouterLink>
        <button v-else type="button" class="btn btn-outline min-h-11" @click="filter = 'all'">Ver todos</button>
      </EmptyState>
    </div>
  </div>
</template>
