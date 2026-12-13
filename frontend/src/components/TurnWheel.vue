<script setup lang="ts">
import { computed } from 'vue'

export interface WheelSegment {
  id: number
  name: string
  status: 'closed' | 'current' | 'pending'
}

/** The wheel of turns: one segment per participant, in collection order. */
const props = defineProps<{ segments: WheelSegment[] }>()

const R = 80
const CIRCUMFERENCE = 2 * Math.PI * R
const GAP = 7
const SHOW_NUMBERS_UP_TO = 12

const arcs = computed(() => {
  const n = Math.max(props.segments.length, 1)
  const slot = CIRCUMFERENCE / n
  const length = Math.max(slot - (n > 1 ? GAP : 0), 4)
  return props.segments.map((segment, i) => {
    const startDeg = -90 + (i * 360) / n + (n > 1 ? (GAP / 2 / CIRCUMFERENCE) * 360 : 0)
    const midRad = ((-90 + ((i + 0.5) * 360) / n) * Math.PI) / 180
    return {
      ...segment,
      index: i + 1,
      length,
      rotate: startDeg,
      tx: 100 + R * Math.cos(midRad),
      ty: 100 + R * Math.sin(midRad),
    }
  })
})

const STATUS_TEXT = { closed: 'ya cobró', current: 'cobra ahora', pending: 'pendiente de cobrar' } as const
</script>

<template>
  <div class="relative mx-auto aspect-square w-full max-w-[19rem]">
    <svg viewBox="0 0 200 200" class="h-full w-full -rotate-0" aria-hidden="true" focusable="false">
      <circle cx="100" cy="100" :r="R" fill="none" stroke="var(--color-base-200)" stroke-width="20" />
      <template v-for="(arc, i) in arcs" :key="arc.id">
        <circle
          class="wheel-segment transition-all duration-500 ease-out"
          cx="100"
          cy="100"
          :r="R"
          fill="none"
          stroke-width="20"
          :stroke="arc.status === 'current' ? 'var(--color-accent)' : arc.status === 'closed' ? 'var(--color-primary)' : 'var(--color-base-300)'"
          :style="{ '--len': arc.length, '--i': i }"
          :transform="`rotate(${arc.rotate} 100 100)`"
        />
        <text
          v-if="arcs.length <= SHOW_NUMBERS_UP_TO"
          :x="arc.tx"
          :y="arc.ty"
          class="transition-all duration-500 ease-out"
          text-anchor="middle"
          dominant-baseline="central"
          font-size="9"
          font-weight="700"
          :fill="arc.status === 'pending' ? 'var(--color-base-content)' : arc.status === 'current' ? 'var(--color-accent-content)' : 'var(--color-primary-content)'"
        >
          {{ arc.index }}
        </text>
      </template>
    </svg>
    <div class="absolute inset-0 flex flex-col items-center justify-center px-12 text-center">
      <slot />
    </div>
    <!-- The same information as text, in order, for screen readers -->
    <ol class="sr-only" aria-label="Orden de cobro">
      <li v-for="arc in arcs" :key="arc.id">Turno {{ arc.index }}: {{ arc.name }}, {{ STATUS_TEXT[arc.status] }}</li>
    </ol>
  </div>
</template>
