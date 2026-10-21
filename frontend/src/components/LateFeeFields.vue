<script setup lang="ts">
import { computed } from 'vue'
import { LATE_FEE_MODES } from '@/api/schemas'
import type { LateFeeMode } from '@/api/types'
import { formatAmount } from '@/utils/format'
import FormField from './FormField.vue'

/** Late-fee and reminder rules of a group. Edits the object it receives (the form that owns it validates and sends it). */
export interface RulesForm {
  late_fee_mode: LateFeeMode
  late_fee_value: string
  late_fee_grace_days: number
  late_fee_cap: string
  reminders_enabled: boolean
  reminder_days_before: number
}

const props = withDefaults(defineProps<{ form: RulesForm; errors: Record<string, string>; amount?: string; currency?: string; showFees?: boolean; showReminders?: boolean }>(), {
  amount: '',
  currency: 'EUR',
  showFees: true,
  showReminders: true,
})

const unit = computed(() => (props.form.late_fee_mode === 'porcentaje' ? '%' : props.currency))
const valueHint = computed(() => {
  if (props.form.late_fee_mode === 'porcentaje') return 'Por ejemplo 10 = el 10 % del aporte.'
  if (props.form.late_fee_mode === 'por_dia') return 'Lo que se suma por cada día de retraso.'
  return 'Lo que se paga una sola vez por llegar tarde.'
})

/** A concrete example so nobody has to do the maths in their head. */
const example = computed(() => {
  const f = props.form
  const value = Number(f.late_fee_value.replace(',', '.'))
  const amount = Number(props.amount.replace(',', '.'))
  if (f.late_fee_mode === 'ninguna' || !value) return ''
  const grace = Number(f.late_fee_grace_days) || 0
  const cap = f.late_fee_cap ? Number(f.late_fee_cap.replace(',', '.')) : null
  const days = 3 + grace
  let fee = f.late_fee_mode === 'fija' ? value : f.late_fee_mode === 'porcentaje' ? (amount ? (amount * value) / 100 : 0) : value * 3
  if (cap !== null && fee > cap) fee = cap
  if (!fee) return ''
  const when = grace ? `Si alguien paga ${days} días tarde (${grace} de gracia + 3 de retraso)` : 'Si alguien paga 3 días tarde'
  return `${when}, la multa sería de ${formatAmount(fee, props.currency)}.`
})
</script>

<template>
  <div>
    <fieldset v-if="showFees" class="mb-6 rounded-[14px] border border-base-300 p-4">
      <legend class="px-2 text-lg font-bold">Multa por retraso</legend>
      <p class="mb-3 text-sm text-base-content/70">Cada grupo decide si hay multa y cómo se calcula. No se puede cambiar una vez iniciado el pasanaku, para que todos conozcan las reglas.</p>

      <FormField id="late_fee_mode" label="Tipo de multa" :error="errors.late_fee_mode" v-slot="{ describedBy }">
        <select id="late_fee_mode" v-model="form.late_fee_mode" name="late-fee-mode" autocomplete="off" class="select select-bordered w-full min-h-11" :aria-describedby="describedBy">
          <option v-for="m in LATE_FEE_MODES" :key="m.value" :value="m.value">{{ m.label }}</option>
        </select>
      </FormField>

      <template v-if="form.late_fee_mode !== 'ninguna'">
        <div class="grid gap-x-4 sm:grid-cols-2">
          <FormField id="late_fee_value" :label="`Valor de la multa (${unit})`" :hint="valueHint" :error="errors.late_fee_value" v-slot="{ describedBy, invalid }">
            <input id="late_fee_value" v-model="form.late_fee_value" name="late-fee-value" inputmode="decimal" autocomplete="off" class="input input-bordered w-full min-h-11" :class="{ 'input-error': invalid }" placeholder="p. ej. 5…" :aria-invalid="invalid" :aria-describedby="describedBy" />
          </FormField>
          <FormField id="late_fee_grace_days" label="Días de gracia" hint="Días después de la fecha antes de que cuente el retraso." :error="errors.late_fee_grace_days" v-slot="{ describedBy, invalid }">
            <input id="late_fee_grace_days" v-model.number="form.late_fee_grace_days" name="late-fee-grace-days" type="number" min="0" max="30" inputmode="numeric" autocomplete="off" class="input input-bordered w-full min-h-11 sm:w-32" :class="{ 'input-error': invalid }" :aria-invalid="invalid" :aria-describedby="describedBy" />
          </FormField>
        </div>
        <FormField id="late_fee_cap" :label="`Máximo de la multa (${currency}, opcional)`" hint="La multa nunca pasará de esta cantidad. Déjalo vacío si no hay tope." :error="errors.late_fee_cap" v-slot="{ describedBy, invalid }">
          <input id="late_fee_cap" v-model="form.late_fee_cap" name="late-fee-cap" inputmode="decimal" autocomplete="off" class="input input-bordered w-full min-h-11 sm:w-48" :class="{ 'input-error': invalid }" :aria-invalid="invalid" :aria-describedby="describedBy" />
        </FormField>
        <p v-if="example" class="rounded-[10px] bg-base-200 p-3 text-sm" role="note">{{ example }}</p>
      </template>
    </fieldset>

    <fieldset v-if="showReminders" class="mb-6 rounded-[14px] border border-base-300 p-4">
      <legend class="px-2 text-lg font-bold">Recordatorios en el móvil</legend>
      <p class="mb-3 text-sm text-base-content/70">Cada participante recibe un aviso en su móvil si lo ha activado en «Mi cuenta». Puedes cambiarlo cuando quieras.</p>
      <label class="mb-4 flex cursor-pointer items-start gap-3">
        <input v-model="form.reminders_enabled" name="reminders-enabled" type="checkbox" class="checkbox checkbox-primary mt-0.5 size-6" />
        <span><span class="font-medium">Avisar de los aportes</span><span class="block text-sm text-base-content/70">Antes de la fecha, el día de la fecha y cada día de retraso (hasta 7 días).</span></span>
      </label>
      <FormField v-if="form.reminders_enabled" id="reminder_days_before" label="Avisar con antelación" :error="errors.reminder_days_before" v-slot="{ describedBy }">
        <select id="reminder_days_before" v-model.number="form.reminder_days_before" name="reminder-days-before" autocomplete="off" class="select select-bordered w-full min-h-11 sm:w-72" :aria-describedby="describedBy">
          <option :value="0">Solo el día y si hay retraso</option>
          <option :value="1">1 día antes</option>
          <option :value="2">2 días antes</option>
          <option :value="3">3 días antes</option>
          <option :value="5">5 días antes</option>
          <option :value="7">7 días antes</option>
        </select>
      </FormField>
    </fieldset>
  </div>
</template>
