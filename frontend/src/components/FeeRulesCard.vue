<script setup lang="ts">
import type { Group } from '@/api/types'
import { describeLateFee, describeReminders, formatAmount } from '@/utils/format'
import Icon from './Icon.vue'

/** The group's rules about late fees and reminders, written in plain words for every participant. */
defineProps<{ group: Group }>()
</script>

<template>
  <section class="mt-4 rounded-[14px] border border-base-300 bg-base-100 p-4" aria-labelledby="rules-title">
    <h2 id="rules-title" class="text-lg font-bold">Reglas de multas y avisos</h2>
    <ul class="mt-2 space-y-2">
      <li class="flex gap-2"><Icon name="alert" :size="20" /><span>{{ describeLateFee(group) }}</span></li>
      <li class="flex gap-2"><Icon name="clock" :size="20" /><span>{{ describeReminders(group) }}</span></li>
    </ul>
    <p v-if="group.late_fee_mode !== 'ninguna' && (Number(group.fees_pending_total) > 0 || Number(group.fees_collected_total) > 0)" class="mt-3 border-t border-base-300 pt-3 text-sm">
      Multas pendientes de cobrar: <strong class="num">{{ formatAmount(group.fees_pending_total, group.currency) }}</strong>
      · cobradas: <strong class="num">{{ formatAmount(group.fees_collected_total, group.currency) }}</strong>
    </p>
  </section>
</template>
