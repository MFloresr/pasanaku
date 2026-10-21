<script setup lang="ts">
import { applyUpdate, dismissUpdate, needRefresh } from '@/pwa/register'
import Icon from './Icon.vue'
</script>

<template>
  <div v-if="needRefresh" class="fixed inset-x-0 bottom-20 z-[65] flex justify-center px-4 md:bottom-6" role="status">
    <div class="flex w-full max-w-md flex-wrap items-center gap-3 rounded-[16px] border border-base-300 bg-base-100 p-4 shadow-xl">
      <Icon name="info" class="text-primary" />
      <p class="min-w-0 flex-1 text-sm font-medium">Hay una versión nueva de Pasanaku.</p>
      <button type="button" class="btn btn-ghost min-h-11" @click="dismissUpdate">Más tarde</button>
      <button type="button" class="btn btn-primary min-h-11" @click="applyUpdate">Actualizar</button>
    </div>
  </div>
</template>
