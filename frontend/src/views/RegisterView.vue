<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { fieldErrors, registerSchema } from '@/api/schemas'
import AuthLayout from '@/components/AuthLayout.vue'
import FormField from '@/components/FormField.vue'
import SocialLogin from '@/components/SocialLogin.vue'
import { useAuthStore } from '@/stores/auth'
import { apiFieldErrors, errorMessage } from '@/utils/errors'
import { focusFirstError } from '@/utils/focus'

const auth = useAuthStore()
const router = useRouter()

const form = reactive({ first_name: '', username: '', email: '', password: '', accept_privacy: false })
const errors = ref<Record<string, string>>({})
const formError = ref('')
const busy = ref(false)

async function submit() {
  formError.value = ''
  const parsed = registerSchema.safeParse(form)
  errors.value = parsed.success ? {} : fieldErrors(parsed.error)
  if (!parsed.success) return focusFirstError(errors.value)
  busy.value = true
  try {
    await auth.register({ ...parsed.data, first_name: parsed.data.first_name || undefined })
    await router.push('/dashboard')
  } catch (e) {
    errors.value = apiFieldErrors(e)
    if (Object.keys(errors.value).length) focusFirstError(errors.value)
    else formError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthLayout title="Crear cuenta" subtitle="Es gratis y no necesitas datos bancarios." wide>
    <form novalidate @submit.prevent="submit">
      <div v-if="formError" class="alert alert-error mb-4" role="alert">{{ formError }}</div>
      <div class="grid grid-cols-1 gap-x-4 sm:grid-cols-2">
        <FormField id="first_name" label="Nombre (opcional)" hint="Es el que verán los demás participantes." :error="errors.first_name" v-slot="{ describedBy, invalid }">
          <input id="first_name" v-model="form.first_name" name="first_name" class="input input-bordered w-full min-h-11" autocomplete="given-name" :aria-invalid="invalid" :aria-describedby="describedBy" />
        </FormField>
        <FormField id="username" label="Usuario" :error="errors.username" v-slot="{ describedBy, invalid }">
          <input id="username" v-model="form.username" name="username" spellcheck="false" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="username" autocapitalize="none" :aria-invalid="invalid" :aria-describedby="describedBy" />
        </FormField>
        <FormField id="email" label="Correo" :error="errors.email" v-slot="{ describedBy, invalid }">
          <input id="email" v-model="form.email" name="email" type="email" spellcheck="false" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="email" :aria-invalid="invalid" :aria-describedby="describedBy" />
        </FormField>
        <FormField id="password" label="Contraseña" hint="Al menos 8 caracteres." :error="errors.password" v-slot="{ describedBy, invalid }">
          <input id="password" v-model="form.password" name="password" type="password" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="new-password" :aria-invalid="invalid" :aria-describedby="describedBy" />
        </FormField>
      </div>
      <div class="mb-3">
        <label class="flex cursor-pointer items-start gap-3">
          <input id="accept_privacy" v-model="form.accept_privacy" name="accept-privacy" type="checkbox" class="checkbox checkbox-primary mt-0.5 size-6" :aria-invalid="!!errors.accept_privacy" aria-describedby="accept_privacy-msg" />
          <span>He leído y acepto la <RouterLink to="/privacy" target="_blank" class="link link-primary font-medium">política de privacidad</RouterLink>.</span>
        </label>
        <p v-if="errors.accept_privacy" id="accept_privacy-msg" class="mt-1 text-sm font-medium text-error" role="alert">{{ errors.accept_privacy }}</p>
      </div>
      <button type="submit" class="btn btn-primary w-full min-h-12" :disabled="busy">
        <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        {{ busy ? 'Creando la cuenta…' : 'Crear cuenta' }}
      </button>
    </form>
    <SocialLogin columns />
    <template #footer>
      ¿Ya tienes cuenta?
      <RouterLink to="/login" class="link link-primary font-semibold">Entrar</RouterLink>
    </template>
  </AuthLayout>
</template>
