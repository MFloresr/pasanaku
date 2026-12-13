<script setup lang="ts">
/** Turning the second factor on and off, from "Mi cuenta". */
import { nextTick, onMounted, ref, useTemplateRef } from 'vue'
import { twoFactorApi } from '@/api/endpoints'
import { saveTokens } from '@/api/http'
import FormField from '@/components/FormField.vue'
import Icon from '@/components/Icon.vue'
import { isDemo } from '@/demo/session'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { saveBlob } from '@/utils/download'
import { errorMessage } from '@/utils/errors'

const auth = useAuthStore()
const ui = useUiStore()

const enabled = ref<boolean | null>(null) // null while asking the server
const codesLeft = ref(0)
const loadFailed = ref(false)
const password = ref('')
const code = ref('')
const setup = ref<{ secret: string; qr: string } | null>(null)
const newCodes = ref<string[]>([])
const error = ref('')
const busy = ref(false)
const panel = useTemplateRef<HTMLElement>('panel')

/** Each step replaces the previous one: take the keyboard and the screen reader to it. */
async function focusStep() {
  await nextTick()
  panel.value?.querySelector<HTMLElement>('[data-focus]')?.focus()
}

async function load() {
  loadFailed.value = false
  try {
    const status = await twoFactorApi.status()
    enabled.value = status.enabled
    codesLeft.value = status.recovery_codes_left
  } catch {
    loadFailed.value = true
  }
}
onMounted(() => {
  if (!isDemo.value && auth.user?.has_password !== false) load()
})

async function run(action: () => Promise<void>) {
  error.value = ''
  busy.value = true
  try {
    await action()
    code.value = ''
    await focusStep()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}

function needs(value: string, message: string): boolean {
  error.value = value.trim() ? '' : message
  return !!value.trim()
}

function start() {
  if (!needs(password.value, 'Escribe tu contraseña para confirmar que eres tú.')) return
  run(async () => {
    setup.value = await twoFactorApi.setup(password.value)
    password.value = ''
  })
}

function confirm() {
  if (!needs(code.value, 'Escribe el código de 6 cifras de tu app.')) return
  run(async () => {
    const { recovery_codes, access, refresh } = await twoFactorApi.enable(code.value)
    saveTokens({ access, refresh }) // the old session is closed together with the others
    setup.value = null
    newCodes.value = recovery_codes
    enabled.value = true
    codesLeft.value = recovery_codes.length
  })
}

function renew() {
  if (!needs(code.value, 'Escribe un código de tu app para confirmarlo.')) return
  run(async () => {
    newCodes.value = await twoFactorApi.renewRecoveryCodes(code.value)
    codesLeft.value = newCodes.value.length
  })
}

function disable() {
  if (!needs(code.value, 'Escribe un código de tu app para confirmarlo.')) return
  run(async () => {
    await twoFactorApi.disable(code.value)
    enabled.value = false
    ui.success('Verificación en dos pasos desactivada.')
  })
}

function cancel() {
  setup.value = null
  error.value = ''
  code.value = ''
}

async function copyCodes() {
  try {
    await navigator.clipboard.writeText(newCodes.value.join('\n'))
    ui.success('Códigos copiados.')
  } catch {
    ui.error('No se pudo copiar. Selecciónalos y cópialos a mano.')
  }
}

const downloadCodes = () =>
  saveBlob(new Blob([`Códigos de recuperación de Pasanaku (cada uno sirve una vez)\n\n${newCodes.value.join('\n')}\n`], { type: 'text/plain' }), 'pasanaku-codigos.txt')

function codesSaved() {
  newCodes.value = []
  focusStep()
}

const groups = (secret: string) => secret.match(/.{1,4}/g)?.join(' ') ?? secret
</script>

<template>
  <section class="mt-6 rounded-[20px] border border-base-300 bg-base-100 p-6" aria-labelledby="a-tfa">
    <h2 id="a-tfa" class="text-xl font-bold">Verificación en dos pasos</h2>
    <p class="mt-1 text-base-content/70">Además de tu contraseña, te pediremos un código de una app como Google Authenticator o Microsoft Authenticator.</p>

    <p v-if="isDemo" class="mt-4 rounded-[10px] bg-base-200 p-3 text-sm" role="note">En la demo no se puede activar.</p>
    <p v-else-if="auth.user?.has_password === false" class="mt-4 text-sm font-medium">Para activarla, crea antes una contraseña en el apartado de arriba.</p>
    <div v-else-if="loadFailed" class="mt-4 text-sm" role="alert">
      No se ha podido comprobar el estado.
      <button type="button" class="btn btn-ghost btn-sm" @click="load">Reintentar</button>
    </div>
    <p v-else-if="enabled === null" class="mt-4 text-base-content/70" role="status">Comprobando…</p>

    <div v-else ref="panel" class="mt-4">
      <div v-if="error" id="tfa-error" class="alert alert-error mb-4" role="alert">{{ error }}</div>

      <template v-if="newCodes.length">
        <h3 class="font-bold" tabindex="-1" data-focus>Guarda tus códigos de recuperación</h3>
        <p class="mt-1 text-sm">Si pierdes el móvil, son la forma de entrar. Cada uno sirve una vez y <strong>no los volveremos a mostrar</strong>.</p>
        <ul class="mt-3 grid grid-cols-1 gap-1 rounded-[10px] bg-base-200 p-3 font-mono text-sm min-[420px]:grid-cols-2" translate="no">
          <li v-for="item in newCodes" :key="item" class="select-all">{{ item }}</li>
        </ul>
        <div class="mt-3 flex flex-wrap gap-2">
          <button type="button" class="btn btn-outline min-h-11" @click="copyCodes"><Icon name="copy" /> Copiar</button>
          <button type="button" class="btn btn-outline min-h-11" @click="downloadCodes"><Icon name="download" /> Descargar</button>
          <button type="button" class="btn btn-primary min-h-11" @click="codesSaved">Ya los he guardado</button>
        </div>
      </template>

      <form v-else-if="setup" novalidate @submit.prevent="confirm">
        <h3 class="font-bold" tabindex="-1" data-focus>1. Añade Pasanaku a tu app</h3>
        <p class="mt-1 text-sm">Escanea este código QR con la app de autenticación.</p>
        <img :src="setup.qr" alt="Código QR para añadir Pasanaku a tu app de autenticación" class="mt-3 size-52 rounded-[10px]" />
        <p class="mt-2 text-sm">¿No puedes escanearlo? Escribe esta clave en la app:</p>
        <code class="mt-1 block select-all break-words rounded-[10px] bg-base-200 px-3 py-2 text-sm font-semibold" translate="no">{{ groups(setup.secret) }}</code>
        <h3 class="mt-5 mb-2 font-bold">2. Comprueba que funciona</h3>
        <FormField id="tfa-code" label="Código de 6 cifras">
          <input id="tfa-code" v-model="code" class="input input-bordered w-full min-h-11 sm:w-56" inputmode="numeric" autocomplete="one-time-code" maxlength="7" />
        </FormField>
        <div class="flex flex-wrap gap-2">
          <button type="submit" class="btn btn-primary min-h-11" :disabled="busy">Activar</button>
          <button type="button" class="btn btn-ghost min-h-11" @click="cancel">Cancelar</button>
        </div>
      </form>

      <form v-else-if="enabled" novalidate @submit.prevent="renew">
        <p class="flex items-center gap-2 font-medium text-success" tabindex="-1" data-focus role="status"><Icon name="check" /> Activada.</p>
        <p class="mt-1 mb-4 text-sm">Te quedan {{ codesLeft }} códigos de recuperación.</p>
        <FormField id="tfa-manage" label="Código de tu app" hint="O uno de recuperación. Hace falta para cambiar cualquier cosa.">
          <input id="tfa-manage" v-model="code" class="input input-bordered w-full min-h-11 sm:w-56" autocomplete="one-time-code" autocapitalize="none" spellcheck="false" maxlength="20" />
        </FormField>
        <div class="flex flex-wrap gap-2">
          <button type="submit" class="btn btn-outline min-h-11" :disabled="busy">Nuevos códigos de recuperación</button>
          <button type="button" class="btn btn-outline btn-error min-h-11" :disabled="busy" @click="disable">Desactivar</button>
        </div>
      </form>

      <form v-else novalidate @submit.prevent="start">
        <FormField id="tfa-password" label="Tu contraseña">
          <input id="tfa-password" v-model="password" data-focus type="password" class="input input-bordered w-full min-h-11 sm:w-72" autocomplete="current-password" />
        </FormField>
        <button type="submit" class="btn btn-primary min-h-11" :disabled="busy">Activar verificación en dos pasos</button>
      </form>
    </div>
  </section>
</template>
