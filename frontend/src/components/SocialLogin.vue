<script setup lang="ts">
/**
 * "Continue with Google / GitHub". Google draws its own button (required to get the ID token).
 * A provider without client id shows a disabled button in development and nothing in production.
 */
import { computed, onBeforeUnmount, onMounted, ref, useTemplateRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { isDemo } from '@/demo/session'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { errorMessage } from '@/utils/errors'
import { githubAuthorizeUrl, githubClientId, googleClientId, loadGoogle, safeNext, type GoogleId } from '@/utils/oauth'

defineProps<{ columns?: boolean }>() // the two buttons side by side on wide screens

const auth = useAuthStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()

const showGoogle = !!googleClientId() || import.meta.env.DEV
const showGithub = !!githubClientId() || import.meta.env.DEV
const realGoogle = computed(() => !!googleClientId() && !isDemo.value)

const box = useTemplateRef<HTMLElement>('box')
const busy = ref(false)
const error = ref('')
const demoNotice = ref(false)
const googleFailed = ref(false)

async function withGoogle(idToken: string) {
  busy.value = true
  error.value = ''
  try {
    const { signedIn, passwordRemoved } = await auth.socialLogin({ provider: 'google', idToken })
    if (passwordRemoved) ui.info('Por seguridad hemos quitado la contraseña anterior de esta cuenta. Puedes crear otra desde Mi cuenta.')
    const next = safeNext(route.query.next)
    await router.push(signedIn ? next : { path: '/two-factor', query: { next } })
  } catch (e) {
    error.value = errorMessage(e, 'No se pudo entrar con Google.')
  } finally {
    busy.value = false
  }
}

function withGithub() {
  if (isDemo.value) demoNotice.value = true
  else if (githubClientId()) window.location.assign(githubAuthorizeUrl(safeNext(route.query.next)))
}

// --- Google's button follows the theme ----------------------------------------------------------
let google: GoogleId | null = null
let observer: MutationObserver | null = null
const media = window.matchMedia?.('(prefers-color-scheme: dark)')

function draw() {
  if (!google || !box.value) return
  const theme = document.documentElement.dataset.theme
  const dark = theme ? theme === 'pasanaku-dark' : !!media?.matches
  box.value.replaceChildren()
  google.renderButton(box.value, {
    type: 'standard',
    theme: dark ? 'filled_black' : 'outline',
    size: 'large',
    text: 'continue_with',
    logo_alignment: 'center',
    locale: 'es',
    width: Math.min(400, box.value.clientWidth || 320),
  })
}

onMounted(async () => {
  if (!realGoogle.value) return
  try {
    google = await loadGoogle(withGoogle)
  } catch {
    googleFailed.value = true
    return
  }
  draw()
  observer = new MutationObserver(draw)
  observer.observe(document.documentElement, { attributeFilter: ['data-theme'] })
  media?.addEventListener('change', draw)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  media?.removeEventListener('change', draw)
})

const BUTTON = 'btn btn-outline h-10 min-h-10 w-full border-base-300 font-medium aria-disabled:cursor-not-allowed aria-disabled:opacity-60'
</script>

<template>
  <div v-if="showGoogle || showGithub" role="group" aria-label="Acceso con Google o GitHub">
    <div class="divider my-1 text-sm text-base-content/70">o continúa con</div>
    <div v-if="error" class="alert alert-error mb-2 text-sm" role="alert">{{ error }}</div>
    <p v-if="demoNotice" class="mb-2 rounded-[10px] border border-warning bg-base-200 p-3 text-sm" role="alert">
      El acceso con Google y GitHub no está disponible en la demo: sus datos son ficticios. Sal de la demo para entrar con tu cuenta.
    </p>

    <div class="grid grid-cols-1 gap-2" :class="{ 'sm:grid-cols-2': columns && showGoogle && showGithub }">
      <template v-if="showGoogle">
        <!-- Google's iframe needs the light color scheme, or it gets an opaque background in dark mode -->
        <div v-if="realGoogle && !googleFailed" ref="box" class="flex h-10 min-w-0 justify-center [color-scheme:light]"></div>
        <button v-else type="button" :class="BUTTON" :aria-disabled="!isDemo" :aria-describedby="isDemo ? undefined : 'google-off'" @click="demoNotice = isDemo">
          Continuar con Google
        </button>
      </template>
      <button v-if="showGithub" type="button" :class="BUTTON" :aria-disabled="!isDemo && !githubClientId()" :aria-describedby="isDemo || githubClientId() ? undefined : 'github-off'" @click="withGithub">
        <Icon name="github" :size="18" /> Continuar con GitHub
      </button>
    </div>

    <template v-if="!isDemo">
      <p v-if="googleFailed" id="google-off" class="mt-1 text-center text-xs text-base-content/70" role="status">No se ha podido cargar Google. Revisa la conexión o el bloqueador de anuncios.</p>
      <p v-else-if="showGoogle && !googleClientId()" id="google-off" class="mt-1 text-center text-xs text-base-content/70">Google sin configurar (falta VITE_GOOGLE_CLIENT_ID).</p>
      <p v-if="showGithub && !githubClientId()" id="github-off" class="mt-1 text-center text-xs text-base-content/70">GitHub sin configurar (falta VITE_GITHUB_CLIENT_ID).</p>
    </template>
    <p v-if="busy" class="mt-1 text-center text-sm" role="status">Entrando…</p>
    <p class="mt-1.5 text-center text-xs text-base-content/70">
      Al continuar aceptas la <RouterLink to="/privacy" target="_blank" class="link">política de privacidad</RouterLink>.
    </p>
  </div>
</template>
