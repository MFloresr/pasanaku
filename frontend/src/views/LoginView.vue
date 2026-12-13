<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fieldErrors, loginSchema } from '@/api/schemas'
import AuthLayout from '@/components/AuthLayout.vue'
import FormField from '@/components/FormField.vue'
import Icon from '@/components/Icon.vue'
import SocialLogin from '@/components/SocialLogin.vue'
import { DEMO_URL } from '@/demo/session'
import { useAuthStore } from '@/stores/auth'
import { errorMessage } from '@/utils/errors'
import { focusFirstError } from '@/utils/focus'
import { safeNext } from '@/utils/oauth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const form = reactive({ login: '', password: '' })
const errors = ref<Record<string, string>>({})
const formError = ref('')
const busy = ref(false)

async function submit() {
  formError.value = ''
  const parsed = loginSchema.safeParse(form)
  errors.value = parsed.success ? {} : fieldErrors(parsed.error)
  if (!parsed.success) return focusFirstError(errors.value)
  busy.value = true
  try {
    const signedIn = await auth.login(parsed.data.login, parsed.data.password)
    const next = safeNext(route.query.next)
    await router.push(signedIn ? next : { name: 'two-factor', query: { next } })
  } catch (e) {
    formError.value = errorMessage(e, 'No se pudo entrar. Revisa tus datos.')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthLayout title="Entrar" subtitle="Accede a tus pasanakus con tu correo o tu usuario.">
    <form novalidate @submit.prevent="submit">
      <div v-if="formError" class="alert alert-error mb-4" role="alert">{{ formError }}</div>
      <FormField id="login" label="Correo o usuario" :error="errors.login" v-slot="{ describedBy, invalid }">
        <input id="login" v-model="form.login" name="login" spellcheck="false" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="username" autocapitalize="none" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>
      <FormField id="password" label="Contraseña" :error="errors.password" v-slot="{ describedBy, invalid }">
        <input id="password" v-model="form.password" name="password" type="password" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="current-password" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>
      <p class="mb-2 text-sm"><RouterLink to="/forgot-password" class="link link-primary">¿Has olvidado tu contraseña?</RouterLink></p>
      <button type="submit" class="btn btn-primary w-full min-h-12" :disabled="busy">
        <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        {{ busy ? 'Entrando…' : 'Entrar' }}
      </button>
    </form>
    <SocialLogin />
    <!-- A full page load on purpose: the demo starts with clean stores -->
    <a :href="DEMO_URL" class="btn mt-2 w-full min-h-12 border-indigo-300 bg-indigo-50/80 text-primary shadow-none hover:bg-indigo-100 dark:bg-indigo-950/40 dark:hover:bg-indigo-900/50">
      <Icon name="play" :size="16" /> Probar Demo (15 min)
    </a>
    <p class="mt-1 text-center text-sm text-base-content/70">Sin registro y con datos ficticios.</p>
    <template #footer>
      ¿Todavía no tienes cuenta?
      <RouterLink to="/register" class="link link-primary font-semibold">Crear cuenta</RouterLink>
    </template>
  </AuthLayout>
</template>
