<script setup lang="ts">
import { useUiStore } from '@/stores/ui'
import Icon from './Icon.vue'

const ui = useUiStore()
</script>

<template>
  <div style="margin-top: var(--demo-bar, 0px)" class="toast toast-top toast-center z-[60] w-full max-w-md px-4 sm:toast-end sm:w-auto" role="region" aria-label="Avisos" aria-live="polite">
    <div
      v-for="t in ui.toasts"
      :key="t.id"
      class="alert items-start gap-3 py-2 text-sm shadow-lg"
      :class="{ 'alert-success': t.kind === 'success', 'alert-error': t.kind === 'error', 'alert-info': t.kind === 'info' }"
      :role="t.kind === 'error' ? 'alert' : 'status'"
    >
      <Icon :name="t.kind === 'error' ? 'alert' : t.kind === 'success' ? 'check' : 'info'" />
      <span class="flex-1 text-left">{{ t.text }}</span>
      <button type="button" class="btn btn-ghost btn-xs min-h-8 min-w-8" aria-label="Cerrar aviso" @click="ui.dismiss(t.id)">
        <Icon name="x" :size="16" />
      </button>
    </div>
  </div>
</template>
