<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { exitDemo, formatRemaining, remainingMs, resetDemoData, tick } from '@/demo/session'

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
    <div class="mx-auto flex max-w-5xl flex-wrap items-center justify-center gap-x-4 gap-y-1 px-4 py-2 sm:justify-between">
      <p class="text-center text-sm font-bold sm:text-left">MODO DEMO · Datos ficticios <span class="font-medium">(los cambios no se guardan en el servidor)</span></p>
      <div class="flex flex-wrap items-center justify-center gap-2">
        <span role="timer" class="num min-w-14 font-display text-lg font-extrabold" :aria-label="`Tiempo restante de la demo: ${clock}`">{{ clock }}</span>
        <button type="button" class="btn btn-sm min-h-9 border-[#1b2040] bg-transparent text-[#1b2040] shadow-none hover:bg-[#1b2040]/10" @click="resetDemoData">Reiniciar datos</button>
        <button type="button" class="btn btn-sm min-h-9 border-[#1b2040] bg-[#1b2040] text-white shadow-none" @click="exitDemo()">Salir de la demo</button>
      </div>
    </div>
    <p class="sr-only" role="status">{{ lastMinute ? 'Queda menos de un minuto de demo.' : '' }}</p>
  </section>
</template>
