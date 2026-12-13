<script setup lang="ts">
/** Where GitHub sends the browser back with a one-use code. */
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthLayout from '@/components/AuthLayout.vue'
import { isDemo } from '@/demo/session'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { errorMessage } from '@/utils/errors'
import { githubRedirectUri, takeGithubState } from '@/utils/oauth'

const auth = useAuthStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()
const error = ref('')

onMounted(async () => {
  const { code, state, error: refused } = route.query
  await router.replace({ query: {} }) // the code does not stay in the address bar or the history
  if (isDemo.value) return void (error.value = 'El acceso con GitHub no está disponible en la demo.')
  const request = takeGithubState(state)
  if (!request) return void (error.value = 'Esta respuesta de GitHub no corresponde a tu sesión o ya se ha usado. Vuelve a empezar.')
  if (refused || typeof code !== 'string') return void (error.value = 'No se ha dado permiso en GitHub, así que no hemos entrado.')
  try {
    const { signedIn, passwordRemoved } = await auth.socialLogin({ provider: 'github', code, redirectUri: githubRedirectUri() })
    if (passwordRemoved) ui.info('Por seguridad hemos quitado la contraseña anterior de esta cuenta. Puedes crear otra desde Mi cuenta.')
    await router.replace(signedIn ? request.next : { path: '/two-factor', query: { next: request.next } })
  } catch (e) {
    error.value = errorMessage(e, 'No se pudo entrar con GitHub.')
  }
})
</script>

<template>
  <AuthLayout title="Entrar con GitHub" subtitle="Comprobamos tu cuenta.">
    <template v-if="error">
      <div class="alert alert-error mb-4" role="alert">{{ error }}</div>
      <RouterLink to="/login" class="btn btn-primary w-full min-h-12">Volver a «Entrar»</RouterLink>
    </template>
    <p v-else class="flex items-center gap-3" role="status">
      <span class="loading loading-spinner loading-md" aria-hidden="true"></span> Entrando…
    </p>
  </AuthLayout>
</template>
