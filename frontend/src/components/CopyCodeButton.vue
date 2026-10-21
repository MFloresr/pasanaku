<script setup lang="ts">
import { ref } from 'vue'
import { useUiStore } from '@/stores/ui'
import Icon from './Icon.vue'

const props = defineProps<{ code: string }>()
const ui = useUiStore()
const copied = ref(false)

async function copy() {
  try {
    await navigator.clipboard.writeText(props.code)
    copied.value = true
    ui.success('Código copiado. Compártelo con quien quieras invitar.')
    setTimeout(() => (copied.value = false), 2500)
  } catch {
    ui.error('No se pudo copiar. Selecciona el código y cópialo a mano.')
  }
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-2">
    <code translate="no" class="select-all rounded-[10px] bg-base-200 px-3 py-2 text-lg font-bold tracking-widest" aria-label="Código de invitación">{{ code }}</code>
    <button type="button" class="btn btn-outline min-h-11" @click="copy">
      <Icon :name="copied ? 'check' : 'copy'" />
      {{ copied ? 'Copiado' : 'Copiar' }}
    </button>
  </div>
</template>
