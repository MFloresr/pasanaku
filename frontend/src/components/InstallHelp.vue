<script setup lang="ts">
import { ref, watch } from 'vue'
import { isAndroidDevice, isIosDevice, showIosHelp } from '@/pwa/install'
import Icon from './Icon.vue'

// Shown when the browser gives no install prompt: steps for iPhone/iPad, Android or computer
const dialog = ref<HTMLDialogElement | null>(null)
watch(showIosHelp, (open) => {
  if (open && !dialog.value?.open) dialog.value?.showModal()
})
</script>

<template>
  <dialog ref="dialog" class="modal" aria-labelledby="ios-install-title" @close="showIosHelp = false">
    <div class="modal-box rounded-[20px]">
      <h2 id="ios-install-title" class="font-display text-xl font-extrabold">Instala Pasanaku como app</h2>
      <ol v-if="isIosDevice" class="mt-3 list-decimal space-y-2 pl-5">
        <li>Abre esta página en <strong>Safari</strong>.</li>
        <li>Pulsa <strong>Compartir</strong> <Icon name="share" :size="16" class="inline align-text-bottom" /> (abajo en el centro).</li>
        <li>Elige <strong>«Añadir a pantalla de inicio»</strong> y confirma.</li>
      </ol>
      <ol v-else-if="isAndroidDevice" class="mt-3 list-decimal space-y-2 pl-5">
        <li>Abre esta página en <strong>Chrome</strong> (no desde dentro de WhatsApp, Instagram u otra app).</li>
        <li>Pulsa el menú <strong>⋮</strong> de arriba a la derecha.</li>
        <li>Elige <strong>«Instalar aplicación»</strong> o <strong>«Añadir a la pantalla de inicio»</strong>.</li>
      </ol>
      <ol v-else class="mt-3 list-decimal space-y-2 pl-5">
        <li>Usa <strong>Chrome</strong> o <strong>Edge</strong>.</li>
        <li>Pulsa el icono de instalar que sale a la derecha de la barra de direcciones, o el menú <strong>⋮</strong> y <strong>«Instalar…»</strong>.</li>
      </ol>
      <p class="mt-3 text-sm text-base-content/70">Se abrirá como una app, a pantalla completa, y podrás recibir los recordatorios.</p>
      <form method="dialog" class="modal-action">
        <button class="btn btn-primary min-h-11">Entendido</button>
      </form>
    </div>
    <form method="dialog" class="modal-backdrop"><button aria-label="Cerrar">cerrar</button></form>
  </dialog>
</template>
