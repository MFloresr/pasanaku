<script setup lang="ts">
import { reactive, ref } from 'vue'
import { authApi } from '@/api/endpoints'
import { fieldErrors, forgotSchema } from '@/api/schemas'
import AuthLayout from '@/components/AuthLayout.vue'
import FormField from '@/components/FormField.vue'
import { errorMessage } from '@/utils/errors'
import { focusFirstError } from '@/utils/focus'

const form = reactive({ email: '' })
const errors = ref<Record<string, string>>({})
const formError = ref('')
const busy = ref(false)
const sent = ref(false)

async function submit() {
  formError.value = ''
  const parsed = forgotSchema.safeParse(form)
  errors.value = parsed.success ? {} : fieldErrors(parsed.error)
  if (!parsed.success) return focusFirstError(errors.value)
  busy.value = true
  try {
    await authApi.requestPasswordReset(parsed.data.email)
    sent.value = true
  } catch (e) {
    formError.value = errorMessage(e, 'No se pudo enviar el correo. Inténtalo de nuevo en unos minutos.')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthLayout title="Recuperar contraseña" subtitle="Te enviaremos un enlace al correo de tu cuenta para elegir una contraseña nueva.">
    <div v-if="sent" class="alert alert-success" role="status">
      <span>Si hay una cuenta con ese correo, te hemos enviado un enlace. Revisa también la carpeta de spam. El enlace funciona durante una hora.</span>
    </div>
    <form v-else novalidate @submit.prevent="submit">
      <div v-if="formError" class="alert alert-error mb-4" role="alert">{{ formError }}</div>
      <FormField id="email" label="Correo de tu cuenta" :error="errors.email" v-slot="{ describedBy, invalid }">
        <input id="email" v-model="form.email" name="email" type="email" spellcheck="false" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="email" autocapitalize="none" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>
      <button type="submit" class="btn btn-primary mt-2 w-full min-h-12" :disabled="busy">
        <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        {{ busy ? 'Enviando…' : 'Enviarme el enlace' }}
      </button>
    </form>
    <template #footer>
      <RouterLink to="/login" class="link link-primary font-semibold">Volver a entrar</RouterLink>
    </template>
  </AuthLayout>
</template>
