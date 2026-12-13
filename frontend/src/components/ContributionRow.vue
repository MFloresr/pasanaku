<script setup lang="ts">
import type { Contribution, ContributionStatus } from '@/api/types'
import { FEE_STATUS_LABEL, formatAmount, formatDateTime } from '@/utils/format'
import Icon from './Icon.vue'
import StatusBadge from './StatusBadge.vue'
import StatusPicker from './StatusPicker.vue'

withDefaults(
  defineProps<{
    contribution: Contribution
    currency: string
    isMine: boolean
    /** The admin can set any state; a member with self-payment allowed can only toggle their own. */
    mode: 'admin' | 'self' | 'readonly'
    busy?: boolean
    /** The group admin can mark a late fee as collected, waive it, or put it back as pending */
    canManageFee?: boolean
  }>(),
  { busy: false, canManageFee: false },
)
const emit = defineEmits<{ set: [status: ContributionStatus]; fee: [status: 'pendiente' | 'cobrada' | 'perdonada'] }>()

</script>

<template>
  <li class="flex flex-wrap items-center gap-x-2 gap-y-2 py-3 sm:gap-x-4">
    <div class="flex min-w-0 items-center gap-3" :class="mode === 'self' ? 'basis-full sm:basis-0 sm:flex-1' : 'flex-1'">
      <span class="hidden size-10 shrink-0 place-items-center min-[420px]:grid rounded-full bg-base-200 font-display text-lg font-bold" aria-hidden="true">
        {{ contribution.membership.user.display_name.charAt(0).toUpperCase() }}
      </span>
      <div class="min-w-0">
        <p class="flex items-center gap-2 font-semibold">
          <span class="truncate">{{ contribution.membership.user.display_name }}</span>
          <span v-if="isMine" class="badge badge-sm badge-outline shrink-0">Tú</span>
        </p>
        <p class="text-sm tabular-nums text-base-content/70">
          {{ formatAmount(contribution.amount, currency) }}
          <template v-if="contribution.paid_at"> · pagado el {{ formatDateTime(contribution.paid_at) }}</template>
        </p>
      </div>
    </div>

    <StatusPicker v-if="mode === 'admin'" :status="contribution.status" :name="contribution.membership.user.display_name" :busy="busy" @set="(status) => emit('set', status)" />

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

    <div v-if="contribution.fee_status !== 'sin_multa'" class="flex w-full flex-wrap items-center gap-x-3 gap-y-2 rounded-[10px] bg-base-200 px-3 py-2">
      <span class="flex items-center gap-2 text-sm font-medium" :class="contribution.fee_status === 'pendiente' ? 'text-error' : ''">
        <Icon name="alert" :size="16" />
        {{ FEE_STATUS_LABEL[contribution.fee_status] }}: <span class="num">{{ formatAmount(contribution.late_fee, currency) }}</span>
      </span>
      <div v-if="canManageFee" class="flex flex-wrap gap-2" role="group" :aria-label="`Multa de ${contribution.membership.user.display_name}`">
        <button v-if="contribution.fee_status !== 'cobrada'" type="button" class="btn btn-success btn-sm min-h-11" :disabled="busy" @click="emit('fee', 'cobrada')">Marcar cobrada</button>
        <button v-if="contribution.fee_status !== 'perdonada'" type="button" class="btn btn-ghost btn-sm min-h-11 border-base-300" :disabled="busy" @click="emit('fee', 'perdonada')">Perdonar</button>
        <button v-if="contribution.fee_status !== 'pendiente'" type="button" class="btn btn-ghost btn-sm min-h-11 border-base-300" :disabled="busy" @click="emit('fee', 'pendiente')">Dejar pendiente</button>
      </div>
    </div>
  </li>
</template>
