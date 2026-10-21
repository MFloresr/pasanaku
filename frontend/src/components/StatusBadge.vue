<script setup lang="ts">
import { computed } from 'vue'
import type { ContributionStatus, GroupStatus, RoundStatus } from '@/api/types'
import { CONTRIBUTION_STATUS_LABEL, GROUP_STATUS_LABEL, ROUND_STATUS_LABEL } from '@/utils/format'
import Icon from './Icon.vue'

/** State is never shown with colour alone: every badge carries an icon and a word. */
const props = defineProps<{ kind: 'contribution' | 'round' | 'group'; status: ContributionStatus | RoundStatus | GroupStatus }>()

type IconName = 'check' | 'clock' | 'alert' | 'repeat' | 'star' | 'x' | 'info'
const VIEW: Record<string, { cls: string; icon: IconName }> = {
  pagado: { cls: 'badge-success', icon: 'check' },
  pendiente: { cls: 'badge-warning', icon: 'clock' },
  retrasado: { cls: 'badge-error', icon: 'alert' },
  en_curso: { cls: 'badge-accent', icon: 'repeat' },
  cerrada: { cls: 'badge-neutral', icon: 'check' },
  borrador: { cls: 'badge-ghost border-base-300', icon: 'info' },
  activo: { cls: 'badge-accent', icon: 'repeat' },
  finalizado: { cls: 'badge-neutral', icon: 'star' },
  cancelado: { cls: 'badge-error badge-outline', icon: 'x' },
}

const label = computed(() => {
  const s = props.status as string
  if (props.kind === 'contribution') return CONTRIBUTION_STATUS_LABEL[s as ContributionStatus]
  if (props.kind === 'round') return ROUND_STATUS_LABEL[s as RoundStatus]
  return GROUP_STATUS_LABEL[s as GroupStatus]
})
const view = computed(() => VIEW[props.status] ?? VIEW.pendiente)
</script>

<template>
  <span class="badge badge-lg gap-1.5 font-medium" :class="view.cls">
    <Icon :name="view.icon" :size="14" />
    {{ label }}
  </span>
</template>
