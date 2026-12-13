<script setup lang="ts">
/** Second step of signing in: the password (or Google, or GitHub) was right, now the code. */
import { nextTick, onMounted, ref, useTemplateRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthLayout from '@/components/AuthLayout.vue'
import FormField from '@/components/FormField.vue'
import { useAuthStore } from '@/stores/auth'
import { errorMessage } from '@/utils/errors'
import { safeNext } from '@/utils/oauth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const code = ref('')
const recovery = ref(false)
const error = ref('')
const busy = ref(false)
const input = useTemplateRef<HTMLInputElement>('input')

onMounted(() => {
  // The pending sign-in only lives in memory: after a reload it starts again
  if (!auth.pendingChallenge) router.replace({ name: 'login', query: { next: route.query.next } })
  else input.value?.focus()
})

async function submit() {
  if (!code.value.trim()) {
    error.value = recovery.value ? 'Escribe un código de recuperación.' : 'Escribe el código de 6 cifras.'
    return input.value?.focus()
  }
  error.value = ''
  busy.value = true
  try {
    await auth.verifyCode(code.value.trim())
    await router.replace(safeNext(route.query.next))
  } catch (e) {
    error.value = errorMessage(e)
    code.value = ''
    busy.value = false
    await nextTick()
    input.value?.focus()
  }
}

async function switchKind() {
  recovery.value = !recovery.value
  code.value = ''
  error.value = ''
  await nextTick()
  input.value?.focus()
}
</script>

<template>
  <AuthLayout title="Verificación en dos pasos" :subtitle="recovery ? 'Usa uno de los códigos que guardaste.' : 'Abre tu app de autenticación y copia el código de Pasanaku.'">
    <form novalidate @submit.prevent="submit">
      <div v-if="error" class="alert alert-error mb-4" role="alert">{{ error }}</div>
      <FormField id="code" :label="recovery ? 'Código de recuperación' : 'Código de 6 cifras'">
        <input
          id="code"
          ref="input"
          v-model="code"
          class="input input-bordered w-full min-h-11 text-lg tracking-widest"
          :inputmode="recovery ? 'text' : 'numeric'"
          :autocomplete="recovery ? 'off' : 'one-time-code'"
          autocapitalize="none"
          spellcheck="false"
          :maxlength="recovery ? 20 : 7"
        />
      </FormField>
      <button type="submit" class="btn btn-primary w-full min-h-12" :disabled="busy">
        <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        {{ busy ? 'Comprobando…' : 'Entrar' }}
      </button>
    </form>
    <button type="button" class="btn btn-ghost mt-2 w-full min-h-11" @click="switchKind">
      {{ recovery ? 'Usar el código de la app' : 'No tengo el móvil: usar un código de recuperación' }}
    </button>
    <template #footer>
      <RouterLink to="/login" class="link link-primary font-semibold">Volver a «Entrar»</RouterLink>
    </template>
  </AuthLayout>
</template>
