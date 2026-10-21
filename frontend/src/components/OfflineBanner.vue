<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import Icon from './Icon.vue'

const online = ref(true)
const sync = () => (online.value = navigator.onLine)

onMounted(() => {
  sync()
  window.addEventListener('online', sync)
  window.addEventListener('offline', sync)
})
onUnmounted(() => {
  window.removeEventListener('online', sync)
  window.removeEventListener('offline', sync)
})
</script>

<template>
  <div v-if="!online" class="bg-warning px-4 py-2 text-center text-sm font-medium text-warning-content" role="status">
    <Icon name="alert" :size="16" class="mr-1 inline align-text-bottom" /> Sin conexión. Lo que ves puede no estar al día y los cambios no se guardarán hasta que vuelvas a conectarte.
  </div>
</template>
