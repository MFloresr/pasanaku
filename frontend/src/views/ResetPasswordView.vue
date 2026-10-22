<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { authApi } from '@/api/endpoints'
import { fieldErrors, resetSchema } from '@/api/schemas'
import AuthLayout from '@/components/AuthLayout.vue'
import FormField from '@/components/FormField.vue'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { errorMessage } from '@/utils/errors'
import { focusFirstError } from '@/utils/focus'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const uid = computed(() => (typeof route.query.uid === 'string' ? route.query.uid : ''))
const token = computed(() => (typeof route.query.token === 'string' ? route.query.token : ''))
const linkOk = computed(() => !!uid.value && !!token.value)

const form = reactive({ password: '', confirm: '' })
const errors = ref<Record<string, string>>({})
const formError = ref('')
const busy = ref(false)

async function submit() {
  formError.value = ''
  const parsed = resetSchema.safeParse(form)
  errors.value = parsed.success ? {} : fieldErrors(parsed.error)
  if (!parsed.success) return focusFirstError(errors.value)
  busy.value = true
  try {
    await authApi.resetPassword(uid.value, token.value, parsed.data.password)
    auth.logout() // a session opened with the old password must not stay
    ui.success('Contraseña cambiada. Ya puedes entrar con la nueva.')
    await router.push({ name: 'login' })
  } catch (e) {
    formError.value = errorMessage(e, 'No se pudo cambiar la contraseña.')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthLayout title="Elige una contraseña nueva" subtitle="Escríbela dos veces para evitar errores.">
    <div v-if="!linkOk" class="alert alert-error" role="alert">
      <span>Este enlace no es válido. <RouterLink to="/forgot-password" class="link font-semibold">Pide uno nuevo</RouterLink>.</span>
    </div>
    <form v-else novalidate @submit.prevent="submit">
      <div v-if="formError" class="alert alert-error mb-4" role="alert">
        {{ formError }} <RouterLink to="/forgot-password" class="link font-semibold">Pedir un enlace nuevo</RouterLink>
      </div>
      <FormField id="password" label="Contraseña nueva" hint="Al menos 8 caracteres." :error="errors.password" v-slot="{ describedBy, invalid }">
        <input id="password" v-model="form.password" name="password" type="password" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="new-password" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>
      <FormField id="confirm" label="Repite la contraseña" :error="errors.confirm" v-slot="{ describedBy, invalid }">
        <input id="confirm" v-model="form.confirm" name="confirm" type="password" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="new-password" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>
      <button type="submit" class="btn btn-primary mt-2 w-full min-h-12" :disabled="busy">
        <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        {{ busy ? 'Guardando…' : 'Cambiar contraseña' }}
      </button>
    </form>
    <template #footer>
      <RouterLink to="/login" class="link link-primary font-semibold">Volver a entrar</RouterLink>
    </template>
  </AuthLayout>
</template>
