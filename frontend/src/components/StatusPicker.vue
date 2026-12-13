<script setup lang="ts">
import { nextTick, onUnmounted, ref, useId, watch } from 'vue'
import type { ContributionStatus } from '@/api/types'
import { CONTRIBUTION_STATUS_LABEL } from '@/utils/format'
import Icon from './Icon.vue'
import StatusBadge from './StatusBadge.vue'

/**
 * The state of a contribution as one badge that opens the three choices. A plain disclosure (buttons, Tab
 * and Escape) instead of a <select>: arrow keys on a closed select would save every state they pass through.
 */
const props = defineProps<{ status: ContributionStatus; name: string; busy?: boolean }>()
const emit = defineEmits<{ set: [status: ContributionStatus] }>()

const OPTIONS: { value: ContributionStatus; dot: string }[] = [
  { value: 'pendiente', dot: 'bg-warning' },
  { value: 'pagado', dot: 'bg-success' },
  { value: 'retrasado', dot: 'bg-error' },
]

const open = ref(false)
const root = ref<HTMLElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)
const panelId = useId()

async function toggle() {
  if (props.busy) return
  open.value = !open.value
  if (!open.value) return
  await nextTick()
  root.value?.querySelector<HTMLButtonElement>('[aria-pressed="true"]')?.focus()
}

function close() {
  open.value = false
  trigger.value?.focus()
}

function choose(status: ContributionStatus) {
  close()
  if (status !== props.status) emit('set', status)
}

const outside = (target: EventTarget | null) => target instanceof Node && !root.value?.contains(target)
const onPointerDown = (event: Event) => outside(event.target) && (open.value = false)
// Safari does not focus clicked buttons: a focusout with no destination must not close the panel
const onFocusOut = (event: FocusEvent) => event.relatedTarget && outside(event.relatedTarget) && (open.value = false)

watch(open, (value) => (value ? document.addEventListener('pointerdown', onPointerDown) : document.removeEventListener('pointerdown', onPointerDown)))
onUnmounted(() => document.removeEventListener('pointerdown', onPointerDown))
</script>

<template>
  <div ref="root" class="relative" @keydown.esc="open && close()" @focusout="onFocusOut">
    <button
      ref="trigger"
      type="button"
      class="btn btn-ghost min-h-11 gap-1 px-1.5"
      :aria-expanded="open"
      :aria-controls="open ? panelId : undefined"
      :aria-disabled="busy || undefined"
      :aria-label="`Aporte de ${name}: ${CONTRIBUTION_STATUS_LABEL[status]}. Cambiar estado`"
      @click="toggle"
    >
      <StatusBadge kind="contribution" :status="status" />
      <span v-if="busy" class="loading loading-spinner loading-xs" aria-hidden="true"></span>
      <Icon v-else name="down" :size="16" />
    </button>
    <div v-if="open" :id="panelId" role="group" :aria-label="`Estado del aporte de ${name}`" class="absolute right-0 top-full z-30 mt-1 w-44 rounded-[12px] border border-base-300 bg-base-100 p-1 shadow-xl">
      <button
        v-for="option in OPTIONS"
        :key="option.value"
        type="button"
        class="flex min-h-11 w-full items-center gap-2 rounded-[8px] px-3 text-left hover:bg-base-200"
        :class="{ 'font-bold': option.value === status }"
        :aria-pressed="option.value === status"
        @click="choose(option.value)"
      >
        <span class="size-2.5 shrink-0 rounded-full" :class="option.dot" aria-hidden="true"></span>
        <span class="flex-1">{{ CONTRIBUTION_STATUS_LABEL[option.value] }}</span>
        <Icon v-if="option.value === status" name="check" :size="16" />
      </button>
    </div>
  </div>
</template>
