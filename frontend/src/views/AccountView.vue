<script setup lang="ts">
import { isAxiosError } from 'axios'
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { authApi } from '@/api/endpoints'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import FormField from '@/components/FormField.vue'
import Icon from '@/components/Icon.vue'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { errorMessage } from '@/utils/errors'
import { focusFirstError } from '@/utils/focus'

const auth = useAuthStore()
const ui = useUiStore()
const router = useRouter()

// --- Profile ---------------------------------------------------------------------------------
const form = reactive({ first_name: auth.user?.first_name ?? '', phone: auth.user?.profile.phone ?? '' })
const errors = ref<Record<string, string>>({})
const saving = ref(false)

async function save() {
  saving.value = true
  errors.value = {}
  try {
    await auth.updateProfile({ first_name: form.first_name.trim(), profile: { phone: form.phone.trim() } })
    ui.success('Datos guardados.')
  } catch (e) {
    // The profile errors arrive nested: { profile: { phone: ['...'] } }
    const data = isAxiosError(e) ? (e.response?.data as { profile?: { phone?: string[] } } | undefined) : undefined
    const phone = data?.profile?.phone?.[0]
    if (phone) {
      errors.value = { phone }
      focusFirstError(errors.value)
    } else ui.error(errorMessage(e))
  } finally {
    saving.value = false
  }
}

// --- Download my data ------------------------------------------------------------------------
const exporting = ref(false)

async function download() {
  exporting.value = true
  try {
    const blob = await authApi.exportData()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'pasanaku-mis-datos.json'
    link.click()
    URL.revokeObjectURL(url)
    ui.success('Descarga lista.')
  } catch (e) {
    ui.error(errorMessage(e))
  } finally {
    exporting.value = false
  }
}

// --- Delete account --------------------------------------------------------------------------
const password = ref('')
const deleteError = ref('')
const confirming = ref(false)
const deleting = ref(false)

function askToDelete() {
  deleteError.value = ''
  if (!password.value) {
    deleteError.value = 'Escribe tu contraseña para confirmar que eres tú.'
    document.getElementById('delete-password')?.focus()
    return
  }
  confirming.value = true
}

async function deleteAccount() {
  deleting.value = true
  try {
    await authApi.deleteAccount(password.value)
    confirming.value = false
    auth.logout()
    ui.success('Tu cuenta se ha borrado.')
    await router.push({ name: 'login' })
  } catch (e) {
    confirming.value = false
    deleteError.value = errorMessage(e)
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <div class="mx-auto max-w-xl">
    <h1 class="text-3xl font-bold">Mi cuenta</h1>
    <p class="mt-1 text-base-content/70">{{ auth.user?.username }} · {{ auth.user?.email }}</p>

    <section class="mt-6 rounded-[20px] border border-base-300 bg-base-100 p-6" aria-labelledby="a-datos">
      <h2 id="a-datos" class="text-xl font-bold">Tus datos</h2>
      <form class="mt-4" novalidate @submit.prevent="save">
        <FormField id="first_name" label="Nombre visible" hint="Es el que ven los demás participantes de tus grupos." :error="errors.first_name" v-slot="{ describedBy }">
          <input id="first_name" v-model="form.first_name" name="first_name" class="input input-bordered w-full min-h-11" maxlength="60" autocomplete="given-name" :aria-describedby="describedBy" />
        </FormField>
        <FormField id="phone" label="Teléfono (opcional)" hint="Solo lo ves tú. No se muestra a otros participantes." :error="errors.phone" v-slot="{ describedBy, invalid }">
          <input id="phone" v-model="form.phone" name="phone" type="tel" inputmode="tel" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" autocomplete="tel" :aria-invalid="invalid" :aria-describedby="describedBy" />
        </FormField>
        <button type="submit" class="btn btn-primary min-h-11" :disabled="saving">
          <span v-if="saving" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
          {{ saving ? 'Guardando…' : 'Guardar cambios' }}
        </button>
      </form>
    </section>

    <section class="mt-6 rounded-[20px] border border-base-300 bg-base-100 p-6" aria-labelledby="a-descargar">
      <h2 id="a-descargar" class="text-xl font-bold">Descargar mis datos</h2>
      <p class="mt-1 text-base-content/70">Un archivo con todo lo que guardamos de ti: tu cuenta, tus grupos, tus aportes y tu actividad.</p>
      <button type="button" class="btn btn-outline mt-4 min-h-11" :disabled="exporting" @click="download">
        <span v-if="exporting" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        <Icon v-else name="list" />
        {{ exporting ? 'Preparando…' : 'Descargar mis datos' }}
      </button>
    </section>

    <section class="mt-6 rounded-[20px] border-2 border-error bg-base-100 p-6" aria-labelledby="a-borrar">
      <h2 id="a-borrar" class="text-xl font-bold">Borrar mi cuenta</h2>
      <p class="mt-1 text-base-content/80">
        Se eliminan tu usuario, tu correo, tu nombre y tu teléfono, y tu cuenta pasa a ser «Usuario eliminado». Las rondas y los aportes de tus grupos se conservan sin tu identidad. No se puede deshacer.
      </p>
      <p class="mt-2 text-sm text-base-content/70">No podrás borrarla mientras participes en un pasanaku sin terminar.</p>
      <div v-if="deleteError" class="alert alert-error mt-4" role="alert">{{ deleteError }}</div>
      <FormField id="delete-password" label="Tu contraseña" class="mt-4" v-slot="{ describedBy }">
        <input id="delete-password" v-model="password" name="password" type="password" class="input input-bordered w-full min-h-11 sm:w-72" autocomplete="current-password" :aria-describedby="describedBy" />
      </FormField>
      <button type="button" class="btn btn-error min-h-11" :disabled="deleting" @click="askToDelete">Borrar mi cuenta</button>
    </section>

    <ConfirmDialog
      :open="confirming"
      title="Borrar mi cuenta"
      text="Tu cuenta se anonimizará y no podrás volver a entrar con ella. Esta acción no se puede deshacer."
      confirm-label="Sí, borrar mi cuenta"
      danger
      :busy="deleting"
      @confirm="deleteAccount"
      @cancel="confirming = false"
    />
  </div>
</template>
