<script setup lang="ts">
import { computed } from 'vue'
import type { Group } from '@/api/types'
import { FREQUENCY_LABEL, formatAmount, formatDate } from '@/utils/format'
import Icon from './Icon.vue'
import StatusBadge from './StatusBadge.vue'

const props = defineProps<{ group: Group }>()

const summary = computed(() => {
  const g = props.group
  if (g.status === 'activo' && g.current_round) {
    return `Ronda ${g.current_round.number} de ${g.rounds_total}: ${g.current_round.paid_count}/${g.current_round.total_count} aportes pagados`
  }
  if (g.status === 'borrador') return `Empieza el ${formatDate(g.start_date)}`
  if (g.status === 'finalizado') return `${g.rounds_total} rondas completadas`
  return 'Grupo cancelado'
})
</script>

<template>
  <RouterLink
    :to="{ name: 'group', params: { id: group.id } }"
    class="block rounded-[20px] border border-base-300 bg-base-100 p-5 transition-colors hover:border-primary focus-visible:border-primary"
  >
    <div class="flex items-start justify-between gap-3">
      <h3 class="min-w-0 break-words text-xl font-bold leading-tight">{{ group.name }}</h3>
      <StatusBadge kind="group" :status="group.status" />
    </div>
    <p class="num mt-2 text-lg font-semibold text-primary">
      {{ formatAmount(group.amount, group.currency) }}
      <span class="text-base font-normal text-base-content/70">{{ FREQUENCY_LABEL[group.frequency] }}</span>
    </p>
    <p class="mt-3 flex items-center gap-2 text-sm text-base-content/80">
      <Icon name="users" :size="16" />
      {{ group.members_count }}/{{ group.max_participants }} participantes
      <span v-if="group.is_admin" class="badge badge-sm badge-outline">Administras</span>
    </p>
    <p class="mt-1 flex items-center gap-2 text-sm text-base-content/80">
      <Icon name="repeat" :size="16" />
      {{ summary }}
    </p>
  </RouterLink>
</template>
