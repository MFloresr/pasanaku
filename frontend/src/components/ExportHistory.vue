<script setup lang="ts">
import { computed, ref } from 'vue'
import { groupsApi } from '@/api/endpoints'
import Icon from '@/components/Icon.vue'
import { useUiStore } from '@/stores/ui'
import { blobErrorMessage, filenameFromDisposition, saveBlob } from '@/utils/download'
import { CONTRIBUTION_STATUS_LABEL, ROUND_STATUS_LABEL } from '@/utils/format'

const props = defineProps<{ groupId: number }>()
const ui = useUiStore()

const open = ref(false)
const from = ref('')
const to = ref('')
const roundStatus = ref('')
const contributionStatus = ref('')
const busy = ref<'csv' | 'pdf' | null>(null)
const error = ref('')

const rangeError = computed(() => (from.value && to.value && from.value > to.value ? 'La fecha final no puede ser anterior a la inicial.' : ''))

async function run(format: 'csv' | 'pdf') {
  if (busy.value || rangeError.value) return
  busy.value = format
  error.value = ''
  try {
    const { blob, disposition } = await groupsApi.exportHistory(props.groupId, format, {
      from: from.value,
      to: to.value,
      round_status: roundStatus.value,
      contribution_status: contributionStatus.value,
    })
    saveBlob(blob, filenameFromDisposition(disposition, `pasanaku-historial.${format}`))
    ui.success(`Descarga del ${format.toUpperCase()} iniciada.`)
  } catch (e) {
    error.value = await blobErrorMessage(e)
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <section class="rounded-[20px] border border-base-300 bg-base-100" aria-labelledby="export-title">
    <h3 id="export-title" class="m-0">
      <button type="button" class="flex min-h-12 w-full items-center justify-between gap-3 rounded-[20px] px-5 py-3 text-left font-bold" :aria-expanded="open" aria-controls="export-panel" @click="open = !open">
        <span class="flex items-center gap-2"><Icon name="download" :size="18" /> Exportar historial</span>
        <Icon :name="open ? 'up' : 'down'" :size="18" />
      </button>
    </h3>
    <div v-show="open" id="export-panel" class="border-t border-base-300 p-5">
      <p class="mb-4 text-sm text-base-content/70">Descarga el historial del grupo para guardarlo o abrirlo en una hoja de cálculo. Sin filtros, se exporta todo.</p>
      <div class="grid gap-x-4 sm:grid-cols-2">
        <div class="mb-4">
          <label for="export-from" class="mb-1 block font-medium">Desde</label>
          <input id="export-from" v-model="from" type="date" class="input input-bordered w-full" :disabled="!!busy" />
        </div>
        <div class="mb-4">
          <label for="export-to" class="mb-1 block font-medium">Hasta</label>
          <input id="export-to" v-model="to" type="date" class="input input-bordered w-full" :aria-invalid="!!rangeError" :aria-describedby="rangeError ? 'export-range-msg' : undefined" :disabled="!!busy" />
          <p v-if="rangeError" id="export-range-msg" class="mt-1 text-sm font-medium text-error" role="alert">{{ rangeError }}</p>
        </div>
        <div class="mb-4">
          <label for="export-round" class="mb-1 block font-medium">Estado de la ronda</label>
          <select id="export-round" v-model="roundStatus" class="select select-bordered w-full" :disabled="!!busy">
            <option value="">Todas</option>
            <option v-for="(label, value) in ROUND_STATUS_LABEL" :key="value" :value="value">{{ label }}</option>
          </select>
        </div>
        <div class="mb-4">
          <label for="export-contribution" class="mb-1 block font-medium">Estado del aporte</label>
          <select id="export-contribution" v-model="contributionStatus" class="select select-bordered w-full" :disabled="!!busy">
            <option value="">Todos</option>
            <option v-for="(label, value) in CONTRIBUTION_STATUS_LABEL" :key="value" :value="value">{{ label }}</option>
          </select>
        </div>
      </div>
      <p v-if="error" class="mb-3 rounded-[12px] border border-error/40 bg-error/10 p-3 font-medium text-error" role="alert">{{ error }}</p>
      <div class="flex flex-wrap gap-3">
        <button type="button" class="btn btn-primary min-h-12" :disabled="!!busy || !!rangeError" :aria-busy="busy === 'csv'" @click="run('csv')">
          <span v-if="busy === 'csv'" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
          {{ busy === 'csv' ? 'Preparando CSV…' : 'Exportar CSV' }}
        </button>
        <button type="button" class="btn btn-outline min-h-12" :disabled="!!busy || !!rangeError" :aria-busy="busy === 'pdf'" @click="run('pdf')">
          <span v-if="busy === 'pdf'" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
          {{ busy === 'pdf' ? 'Preparando PDF…' : 'Exportar PDF' }}
        </button>
      </div>
    </div>
  </section>
</template>
