<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { DEMO_URL, exitDemo } from '@/demo/session'

const dialog = ref<HTMLDialogElement | null>(null)
/** `showModal` puts it above any other dialog and blocks everything behind it. */
const open = () => {
  if (!dialog.value?.open) dialog.value?.showModal?.()
}
const again = () => window.location.assign(DEMO_URL)

onMounted(open)
</script>

<template>
  <!-- Escape cannot dismiss it: the demo is over and there is nothing to go back to -->
  <dialog ref="dialog" class="modal modal-bottom sm:modal-middle" aria-labelledby="demo-over-title" aria-describedby="demo-over-text" @cancel.prevent @close="open">
    <div class="modal-box rounded-t-[20px] sm:max-w-xl sm:rounded-[20px]">
      <h2 id="demo-over-title" class="text-xl font-bold">Se acabaron los 15 minutos de prueba</h2>
      <p id="demo-over-text" class="mt-2 text-base-content/80">Los datos ficticios se han borrado. Puedes empezar otra demo o usar Pasanaku con tu propia cuenta.</p>
      <!-- Written in the order they are seen on a wide screen, so Tab follows it; on a phone the main one goes on top -->
      <div class="mt-5 flex flex-col-reverse gap-2 sm:flex-row">
        <button type="button" class="btn btn-outline min-h-12 sm:flex-1" @click="exitDemo()">Crear cuenta / Iniciar sesión real</button>
        <button type="button" class="btn btn-primary min-h-12 sm:flex-1" autofocus @click="again">Volver a probar (15 min)</button>
      </div>
    </div>
  </dialog>
</template>
