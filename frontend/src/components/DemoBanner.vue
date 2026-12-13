<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { exitDemo, formatRemaining, remainingMs, resetDemoData, tick } from '@/demo/session'
import Icon from './Icon.vue'

const bar = ref<HTMLElement | null>(null)
const clock = computed(() => formatRemaining(remainingMs.value))
const lastMinute = computed(() => remainingMs.value > 0 && remainingMs.value <= 60_000)

let timer: ReturnType<typeof setInterval> | undefined
let observer: ResizeObserver | undefined
const sync = () => tick()

onMounted(() => {
  timer = setInterval(sync, 1000)
  document.addEventListener('visibilitychange', sync)
  // The sticky header, the toasts and the bell panel move down by the height of this bar
  if (typeof ResizeObserver === 'function' && bar.value) {
    observer = new ResizeObserver(() => document.documentElement.style.setProperty('--demo-bar', `${bar.value?.offsetHeight ?? 0}px`))
    observer.observe(bar.value)
  }
})
onUnmounted(() => {
  clearInterval(timer)
  document.removeEventListener('visibilitychange', sync)
  observer?.disconnect()
  document.documentElement.style.removeProperty('--demo-bar')
})
</script>

<template>
  <section ref="bar" class="sticky top-0 z-50 bg-[#f5b700] text-[#1b2040]" aria-label="Modo demo">
    <!-- One 40px row on a phone; the full sentence from 640px. The short and long names share one accessible name -->
    <div class="mx-auto flex h-10 max-w-5xl items-center gap-2 px-3 sm:h-auto sm:flex-wrap sm:gap-x-4 sm:gap-y-1 sm:px-4 sm:py-2">
      <p class="text-sm font-bold">
        <span class="sm:hidden" aria-hidden="true">Demo ·</span>
        <span class="sr-only sm:not-sr-only">MODO DEMO · Datos ficticios <span class="font-medium">(los cambios no se guardan en el servidor)</span></span>
      </p>
      <span role="timer" class="font-display text-base font-extrabold tabular-nums sm:ml-auto sm:min-w-14 sm:text-lg" :aria-label="`Tiempo restante de la demo: ${clock}`">{{ clock }}</span>
      <div class="ml-auto flex items-center gap-2 sm:ml-0">
        <button type="button" class="btn btn-sm h-8 min-h-8 w-9 border-[#1b2040] bg-transparent px-0 text-[#1b2040] shadow-none hover:bg-[#1b2040]/10 sm:h-9 sm:min-h-9 sm:w-auto sm:px-3" @click="resetDemoData">
          <Icon name="repeat" :size="16" class="sm:hidden" />
          <span class="sr-only sm:not-sr-only">Reiniciar datos</span>
        </button>
        <button type="button" class="btn btn-sm h-8 min-h-8 border-[#1b2040] bg-[#1b2040] text-white shadow-none sm:h-9 sm:min-h-9" @click="exitDemo()">
          <span>Salir<span class="sr-only sm:not-sr-only"> de la demo</span></span>
        </button>
      </div>
    </div>
    <p class="sr-only" role="status">{{ lastMinute ? 'Queda menos de un minuto de demo.' : '' }}</p>
  </section>
</template>
