<script setup lang="ts">
import { computed } from 'vue'
import type { Round } from '@/api/types'
import { formatAmount, formatDate } from '@/utils/format'
import Icon from './Icon.vue'
import StatusBadge from './StatusBadge.vue'

const props = defineProps<{ round: Round; currency: string; featured?: boolean }>()
const progress = computed(() => (props.round.total_count ? Math.round((props.round.paid_count / props.round.total_count) * 100) : 0))
</script>

<template>
  <component
    :is="featured ? 'section' : 'article'"
    class="border bg-base-100"
    :class="featured ? 'rounded-[20px] border-accent border-2 p-5 sm:p-6' : 'rounded-[14px] border-base-300 p-4'"
    :aria-labelledby="`round-${round.id}`"
  >
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <component :is="featured ? 'h2' : 'h3'" :id="`round-${round.id}`" :class="featured ? 'text-2xl font-bold' : 'text-lg font-semibold'">Ronda {{ round.number }}</component>
        <p class="mt-1 flex items-center gap-2 text-base-content/80">
          <Icon name="star" :size="16" />
          Cobra <strong>{{ round.beneficiary.user.display_name }}</strong>
          · <span class="num">{{ formatAmount(round.total_amount, currency) }}</span>
        </p>
        <p class="mt-0.5 flex items-center gap-2 text-sm text-base-content/70">
          <Icon name="calendar" :size="16" />
          Fecha prevista: {{ formatDate(round.scheduled_date) }}
          <template v-if="round.closed_at"> · cerrada el {{ formatDate(round.closed_at) }}</template>
        </p>
      </div>
      <StatusBadge kind="round" :status="round.status" />
    </header>

    <div class="mt-4">
      <div class="mb-1 flex justify-between text-sm">
        <span>{{ round.paid_count }}/{{ round.total_count }} aportes pagados</span>
        <span class="text-base-content/70">{{ progress }}%</span>
      </div>
      <!-- Not <progress>: browsers do not animate its value -->
      <div class="h-2 w-full overflow-hidden rounded-full bg-base-300" role="progressbar" aria-valuemin="0" :aria-valuemax="round.total_count" :aria-valuenow="round.paid_count" :aria-label="`${round.paid_count} de ${round.total_count} aportes pagados`">
        <div class="h-full rounded-full bg-success transition-all duration-500 ease-out" :style="{ width: `${progress}%` }"></div>
      </div>
    </div>

    <slot />
  </component>
</template>
