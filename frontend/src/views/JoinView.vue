<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fieldErrors, joinSchema } from '@/api/schemas'
import FormField from '@/components/FormField.vue'
import { isDemo } from '@/demo/session'
import { useGroupsStore } from '@/stores/groups'
import { useUiStore } from '@/stores/ui'
import { errorMessage } from '@/utils/errors'
import { focusFirstError } from '@/utils/focus'

const route = useRoute()
const router = useRouter()
const groups = useGroupsStore()
const ui = useUiStore()

const form = reactive({ code: typeof route.query.code === 'string' ? route.query.code : '' })
const errors = ref<Record<string, string>>({})
const formError = ref('')
const busy = ref(false)

async function submit() {
  formError.value = ''
  const parsed = joinSchema.safeParse(form)
  errors.value = parsed.success ? {} : fieldErrors(parsed.error)
  if (!parsed.success) return focusFirstError(errors.value)
  busy.value = true
  try {
    const group = await groups.join(parsed.data.code)
    ui.success(`Te has unido a «${group.name}».`)
    await router.push({ name: 'group', params: { id: group.id } })
  } catch (e) {
    formError.value = errorMessage(e, 'No se pudo usar ese código.')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="mx-auto max-w-md">
    <h1 class="text-3xl font-bold">Unirme a un pasanaku</h1>
    <p class="mt-1 text-base-content/70">Escribe el código que te ha pasado el administrador del grupo.</p>

    <p v-if="isDemo" class="mt-3 rounded-[10px] border border-base-300 bg-base-100 p-3 text-sm">En la demo, prueba con el código <code translate="no" class="select-all font-bold tracking-widest">DEMO2026</code>.</p>

    <form class="mt-6 rounded-[20px] border border-base-300 bg-base-100 p-6" novalidate @submit.prevent="submit">
      <div v-if="formError" class="alert alert-error mb-4" role="alert">{{ formError }}</div>
      <FormField id="code" label="Código de invitación" hint="Tiene 8 letras o números, por ejemplo 7KQ4M2XA." :error="errors.code" v-slot="{ describedBy, invalid }">
        <input
          id="code"
          v-model="form.code"
          name="invite-code"
          class="input input-bordered w-full min-h-12 text-lg font-bold uppercase tracking-widest"
          :class="{ 'input-error': invalid }"
          autocomplete="off"
          autocapitalize="characters"
          spellcheck="false"
          maxlength="12"
          :aria-invalid="invalid"
          :aria-describedby="describedBy"
        />
      </FormField>
      <button type="submit" class="btn btn-primary w-full min-h-12" :disabled="busy">
        <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        {{ busy ? 'Comprobando el código…' : 'Unirme al grupo' }}
      </button>
    </form>
  </div>
</template>
