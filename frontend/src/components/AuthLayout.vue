<script setup lang="ts">
import ToastHost from './ToastHost.vue'

defineProps<{ title: string; subtitle: string }>()
</script>

<template>
  <div class="grid min-h-dvh place-items-center bg-base-200 px-4 py-10">
    <main class="w-full max-w-md">
      <div class="mb-6 flex items-center gap-3">
        <img src="/favicon.svg" alt="" width="44" height="44" class="rounded-xl" />
        <span translate="no" class="font-display text-3xl font-extrabold text-primary">Pasanaku</span>
      </div>
      <div class="rounded-[20px] border border-base-300 bg-base-100 p-6 sm:p-8">
        <h1 class="text-2xl font-bold">{{ title }}</h1>
        <p class="mt-1 text-base-content/70">{{ subtitle }}</p>
        <div class="mt-6"><slot /></div>
      </div>
      <p class="mt-5 text-center text-sm text-base-content/70"><slot name="footer" /></p>
      <p class="mt-8 text-center text-sm text-base-content/70">
        Pasanaku solo organiza turnos y aportes. El dinero se entrega fuera de la app.
        <RouterLink to="/privacy" class="link ml-1">Privacidad</RouterLink>
      </p>
    </main>
    <ToastHost />
  </div>
</template>
