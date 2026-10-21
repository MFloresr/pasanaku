<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { CURRENCIES, FREQUENCIES, fieldErrors, groupSchema } from '@/api/schemas'
import FormField from '@/components/FormField.vue'
import Icon from '@/components/Icon.vue'
import LateFeeFields from '@/components/LateFeeFields.vue'
import { useGroupsStore } from '@/stores/groups'
import { useUiStore } from '@/stores/ui'
import { apiFieldErrors, errorMessage } from '@/utils/errors'
import { focusFirstError } from '@/utils/focus'

const router = useRouter()
const groups = useGroupsStore()
const ui = useUiStore()

function isoToday() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const form = reactive({
  name: '',
  description: '',
  amount: '',
  currency: 'EUR',
  frequency: 'mensual',
  start_date: isoToday(),
  max_participants: 6,
  allows_self_payment: false,
  late_fee_mode: 'ninguna' as const,
  late_fee_value: '',
  late_fee_grace_days: 0,
  late_fee_cap: '',
  reminders_enabled: true,
  reminder_days_before: 2,
})
const errors = ref<Record<string, string>>({})
const formError = ref('')
const busy = ref(false)

async function submit() {
  formError.value = ''
  const parsed = groupSchema.safeParse(form)
  errors.value = parsed.success ? {} : fieldErrors(parsed.error)
  if (!parsed.success) return focusFirstError(errors.value)
  busy.value = true
  try {
    const d = parsed.data
    const sinFee = d.late_fee_mode === 'ninguna'
    const group = await groups.create({
      ...d,
      amount: d.amount.replace(',', '.'),
      late_fee_value: sinFee ? '0' : d.late_fee_value.replace(',', '.'),
      late_fee_cap: sinFee || !d.late_fee_cap ? null : d.late_fee_cap.replace(',', '.'),
    })
    ui.success('Pasanaku creado. Ahora invita a los participantes con el código.')
    await router.push({ name: 'group', params: { id: group.id } })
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
  <div class="mx-auto max-w-xl">
    <RouterLink to="/groups" class="btn btn-ghost -ml-3 min-h-11"><Icon name="back" /> Mis pasanakus</RouterLink>
    <h1 class="mt-2 text-3xl font-bold">Nuevo pasanaku</h1>
    <p class="mt-1 text-base-content/70">Defines las reglas del grupo; después invitas a los participantes con un código. Serás el administrador.</p>

    <form class="mt-6 rounded-[20px] border border-base-300 bg-base-100 p-6" novalidate @submit.prevent="submit">
      <div v-if="formError" class="alert alert-error mb-4" role="alert">{{ formError }}</div>

      <FormField id="name" label="Nombre del grupo" :error="errors.name" v-slot="{ describedBy, invalid }">
        <input id="name" v-model="form.name" name="group-name" autocomplete="off" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" maxlength="80" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>

      <FormField id="description" label="Descripción (opcional)" :error="errors.description" v-slot="{ describedBy }">
        <input id="description" v-model="form.description" name="group-description" autocomplete="off" class="input input-bordered w-full min-h-11" maxlength="300" :aria-describedby="describedBy" />
      </FormField>

      <div class="grid gap-x-4 sm:grid-cols-2">
        <FormField id="amount" label="Importe que aporta cada participante" hint="Por ronda, por persona." :error="errors.amount" v-slot="{ describedBy, invalid }">
          <input id="amount" v-model="form.amount" name="amount" autocomplete="off" inputmode="decimal" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" placeholder="p. ej. 50…" :aria-invalid="invalid" :aria-describedby="describedBy" />
        </FormField>
        <FormField id="currency" label="Moneda" hint="Código de 3 letras." :error="errors.currency" v-slot="{ describedBy, invalid }">
          <input id="currency" v-model="form.currency" name="currency" spellcheck="false" list="currencies" class="input input-bordered w-full min-h-11 uppercase" :class="{ 'input-error': invalid }" maxlength="3" autocomplete="off" :aria-invalid="invalid" :aria-describedby="describedBy" />
          <datalist id="currencies"><option v-for="c in CURRENCIES" :key="c" :value="c" /></datalist>
        </FormField>
      </div>

      <div class="grid gap-x-4 sm:grid-cols-2">
        <FormField id="frequency" label="Frecuencia" :error="errors.frequency" v-slot="{ describedBy }">
          <select id="frequency" v-model="form.frequency" name="frequency" autocomplete="off" class="select select-bordered w-full min-h-11" :aria-describedby="describedBy">
            <option v-for="f in FREQUENCIES" :key="f.value" :value="f.value">{{ f.label }}</option>
          </select>
        </FormField>
        <FormField id="start_date" label="Fecha de inicio de la primera ronda" :error="errors.start_date" v-slot="{ describedBy, invalid }">
          <input id="start_date" v-model="form.start_date" name="start-date" autocomplete="off" type="date" :min="isoToday()" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" :aria-invalid="invalid" :aria-describedby="describedBy" />
        </FormField>
      </div>

      <FormField id="max_participants" label="Número máximo de participantes" hint="Entre 2 y 50. Habrá una ronda por participante." :error="errors.max_participants" v-slot="{ describedBy, invalid }">
        <input id="max_participants" v-model.number="form.max_participants" name="max-participants" autocomplete="off" type="number" min="2" max="50" inputmode="numeric" class="input input-bordered w-full min-h-11 sm:w-40" :class="{ 'input-error': invalid }" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>

      <label class="mb-6 flex cursor-pointer items-start gap-3">
        <input v-model="form.allows_self_payment" name="allows-self-payment" type="checkbox" class="checkbox checkbox-primary mt-1 size-6" />
        <span>
          <span class="font-medium">Cada participante marca su propio aporte</span>
          <span class="block text-sm text-base-content/70">Si no lo activas, solo el administrador marca los aportes como pagados.</span>
        </span>
      </label>

      <LateFeeFields :form="form" :errors="errors" :amount="form.amount" :currency="form.currency" />

      <p class="mb-4 flex gap-2 rounded-[10px] bg-base-200 p-3 text-sm"><Icon name="info" :size="18" /> Pasanaku no mueve dinero: el dinero se entrega fuera de la app y aquí solo se marca como pagado.</p>

      <button type="submit" class="btn btn-primary w-full min-h-12" :disabled="busy">
        <span v-if="busy" class="loading loading-spinner loading-sm" aria-hidden="true"></span>
        {{ busy ? 'Creando el pasanaku…' : 'Crear pasanaku' }}
      </button>
    </form>
  </div>
</template>
