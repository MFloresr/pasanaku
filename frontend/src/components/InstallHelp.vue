<script setup lang="ts">
import { ref, watch } from 'vue'
import { showIosHelp } from '@/pwa/install'
import Icon from './Icon.vue'

// iPhone and iPad cannot install with one tap: this dialog shows the three steps from Safari
const dialog = ref<HTMLDialogElement | null>(null)
watch(showIosHelp, (open) => {
  if (open && !dialog.value?.open) dialog.value?.showModal()
})
</script>

<template>
  <dialog ref="dialog" class="modal" aria-labelledby="ios-install-title" @close="showIosHelp = false">
    <div class="modal-box rounded-[20px]">
      <h2 id="ios-install-title" class="font-display text-xl font-extrabold">Instala Pasanaku en tu iPhone</h2>
      <ol class="mt-3 list-decimal space-y-2 pl-5">
        <li>Abre esta página en <strong>Safari</strong>.</li>
        <li>Pulsa <strong>Compartir</strong> <Icon name="share" :size="16" class="inline align-text-bottom" /> (abajo en el centro).</li>
        <li>Elige <strong>«Añadir a pantalla de inicio»</strong> y confirma.</li>
      </ol>
      <p class="mt-3 text-sm text-base-content/70">Se abrirá como una app, a pantalla completa, y podrás recibir los recordatorios.</p>
      <form method="dialog" class="modal-action">
        <button class="btn btn-primary min-h-11">Entendido</button>
      </form>
    </div>
    <form method="dialog" class="modal-backdrop"><button aria-label="Cerrar">cerrar</button></form>
  </dialog>
</template>
