<script setup lang="ts">
import { canInstall, install, snooze } from '@/pwa/install'
import Icon from './Icon.vue'
</script>

<template>
  <section v-if="canInstall" class="mb-4 flex flex-wrap items-center gap-3 rounded-[16px] border border-base-300 bg-base-100 p-4" aria-label="Instalar la aplicación">
    <Icon name="download" class="text-primary" />
    <p class="min-w-0 flex-1 basis-60 text-sm">Instala Pasanaku en este dispositivo para abrirla como una app, sin barra del navegador.</p>
    <button type="button" class="btn btn-ghost min-h-11" @click="snooze">Ahora no</button>
    <button type="button" class="btn btn-primary min-h-11" @click="install">Instalar</button>
  </section>
</template>
