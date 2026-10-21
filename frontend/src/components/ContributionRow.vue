<script setup lang="ts">
import type { Contribution, ContributionStatus } from '@/api/types'
import { formatAmount, formatDateTime } from '@/utils/format'
import Icon from './Icon.vue'
import StatusBadge from './StatusBadge.vue'

withDefaults(
  defineProps<{
    contribution: Contribution
    currency: string
    isMine: boolean
    /** The admin can set any state; a member with self-payment allowed can only toggle their own. */
    mode: 'admin' | 'self' | 'readonly'
    busy?: boolean
  }>(),
  { busy: false },
)
const emit = defineEmits<{ set: [status: ContributionStatus] }>()

const OPTIONS: { value: ContributionStatus; label: string }[] = [
  { value: 'pendiente', label: 'Pendiente' },
  { value: 'pagado', label: 'Pagado' },
  { value: 'retrasado', label: 'Retrasado' },
]
</script>

<template>
  <li class="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
    <div class="flex min-w-0 basis-full items-center gap-3 sm:basis-0 sm:flex-1">
      <span class="grid size-10 shrink-0 place-items-center rounded-full bg-base-200 font-display text-lg font-bold" aria-hidden="true">
        {{ contribution.membership.user.display_name.charAt(0).toUpperCase() }}
      </span>
      <div class="min-w-0">
        <p class="truncate font-semibold">
          {{ contribution.membership.user.display_name }}
          <span v-if="isMine" class="badge badge-sm badge-outline ml-1 align-middle">Tú</span>
        </p>
        <p class="text-sm text-base-content/70">
          {{ formatAmount(contribution.amount, currency) }}
          <template v-if="contribution.paid_at"> · pagado el {{ formatDateTime(contribution.paid_at) }}</template>
        </p>
      </div>
    </div>

    <div v-if="mode === 'admin'" class="join w-full sm:w-auto" role="group" :aria-label="`Estado del aporte de ${contribution.membership.user.display_name}`">
      <button
        v-for="option in OPTIONS"
        :key="option.value"
        type="button"
        class="btn join-item min-h-11 flex-1 px-3 text-sm sm:flex-none"
        :class="contribution.status === option.value ? { 'btn-warning': option.value === 'pendiente', 'btn-success': option.value === 'pagado', 'btn-error': option.value === 'retrasado' } : 'btn-ghost border-base-300'"
        :aria-pressed="contribution.status === option.value"
        :disabled="busy"
        @click="contribution.status !== option.value && emit('set', option.value)"
      >
        <Icon v-if="contribution.status === option.value" :name="option.value === 'pagado' ? 'check' : option.value === 'retrasado' ? 'alert' : 'clock'" :size="14" />
        {{ option.label }}
      </button>
    </div>

    <template v-else-if="mode === 'self'">
      <StatusBadge kind="contribution" :status="contribution.status" />
      <button
        v-if="contribution.status !== 'pagado'"
        type="button"
        class="btn btn-success min-h-11"
        :disabled="busy"
        @click="emit('set', 'pagado')"
      >
        <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        <Icon v-else name="check" />
        Marcar mi aporte como pagado
      </button>
      <button v-else type="button" class="btn btn-ghost min-h-11" :disabled="busy" @click="emit('set', 'pendiente')">Deshacer</button>
    </template>

    <StatusBadge v-else kind="contribution" :status="contribution.status" />
  </li>
</template>
