<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{ open: boolean; title: string; text: string; confirmLabel: string; danger?: boolean; busy?: boolean }>(),
  { danger: false, busy: false },
)
const emit = defineEmits<{ confirm: []; cancel: [] }>()

const dialog = ref<HTMLDialogElement | null>(null)
const cancelBtn = ref<HTMLButtonElement | null>(null)

watch(
  () => props.open,
  async (open) => {
    const el = dialog.value
    if (!el) return
    if (open && !el.open) {
      el.showModal()
      await nextTick()
      cancelBtn.value?.focus() // the safe choice gets the focus
    } else if (!open && el.open) {
      el.close()
    }
  },
)
</script>

<template>
  <dialog ref="dialog" class="modal modal-bottom sm:modal-middle" aria-labelledby="confirm-title" @cancel.prevent="emit('cancel')">
    <div class="modal-box rounded-t-[20px] sm:rounded-[20px]">
      <h3 id="confirm-title" class="text-xl font-bold">{{ title }}</h3>
      <p class="mt-2 text-base-content/80">{{ text }}</p>
      <div class="modal-action">
        <button ref="cancelBtn" type="button" class="btn min-h-11" :disabled="busy" @click="emit('cancel')">Cancelar</button>
        <button type="button" class="btn min-h-11" :class="danger ? 'btn-error' : 'btn-primary'" :disabled="busy" @click="emit('confirm')">
          <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
          {{ confirmLabel }}
        </button>
      </div>
    </div>
    <form method="dialog" class="modal-backdrop">
      <button type="button" tabindex="-1" aria-label="Cerrar" @click="emit('cancel')">cerrar</button>
    </form>
  </dialog>
</template>
