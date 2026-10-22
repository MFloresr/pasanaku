<script setup lang="ts">
import { computed, ref } from 'vue'
import { useUiStore } from '@/stores/ui'
import Icon from './Icon.vue'

const props = defineProps<{ code: string; groupName?: string }>()
const ui = useUiStore()
const copied = ref<'code' | 'link' | null>(null)

/** The whole address, so nobody has to find where to type the code: opening it already fills it in. */
const link = computed(() => `${window.location.origin}/join?code=${encodeURIComponent(props.code)}`)
const message = computed(() => `Únete a mi pasanaku${props.groupName ? ` «${props.groupName}»` : ''}: ${link.value} (código ${props.code})`)
const canShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function'

async function copy(text: string, what: 'code' | 'link') {
  try {
    await navigator.clipboard.writeText(text)
    copied.value = what
    ui.success(what === 'link' ? 'Enlace copiado. Pégalo en el chat y quien lo abra podrá unirse.' : 'Código copiado.')
    setTimeout(() => (copied.value = null), 2500)
  } catch {
    ui.error('No se pudo copiar. Selecciona el texto y cópialo a mano.')
  }
}

async function share() {
  try {
    await navigator.share({ title: 'Invitación a un pasanaku', text: message.value })
  } catch {
    // The person closed the share sheet: nothing to report
  }
}
</script>

<template>
  <div>
    <p class="text-sm text-base-content/70">Enlace de invitación</p>
    <code translate="no" class="mt-1 block select-all break-all rounded-[10px] bg-base-200 px-3 py-2 text-sm font-semibold" aria-label="Enlace de invitación">{{ link }}</code>
    <div class="mt-3 flex flex-wrap items-center gap-2">
      <button type="button" class="btn btn-primary min-h-11" @click="copy(link, 'link')">
        <Icon :name="copied === 'link' ? 'check' : 'copy'" />
        {{ copied === 'link' ? 'Enlace copiado' : 'Copiar enlace' }}
      </button>
      <button v-if="canShare" type="button" class="btn btn-outline min-h-11" @click="share"><Icon name="share" /> Compartir</button>
    </div>
    <div class="mt-4 flex flex-wrap items-center gap-2">
      <span class="text-sm text-base-content/70">Código:</span>
      <code translate="no" class="select-all rounded-[10px] bg-base-200 px-3 py-2 text-lg font-bold tracking-widest" aria-label="Código de invitación">{{ code }}</code>
      <button type="button" class="btn btn-ghost min-h-11" @click="copy(code, 'code')">
        <Icon :name="copied === 'code' ? 'check' : 'copy'" />
        {{ copied === 'code' ? 'Copiado' : 'Copiar código' }}
      </button>
    </div>
  </div>
</template>
