<script setup lang="ts">
import type { Membership } from '@/api/types'
import Icon from './Icon.vue'

withDefaults(
  defineProps<{
    members: Membership[]
    adminId: number
    myMembershipId: number | null
    /** Membership that collects in the round in progress */
    currentBeneficiaryId?: number | null
    /** Memberships that already collected */
    collectedIds?: number[]
    reorderable?: boolean
    /** The admin can take people out (never the admin) */
    removable?: boolean
    busy?: boolean
  }>(),
  { currentBeneficiaryId: null, collectedIds: () => [], reorderable: false, removable: false, busy: false },
)
const emit = defineEmits<{ move: [index: number, delta: -1 | 1]; remove: [member: Membership] }>()
</script>

<template>
  <ol class="divide-y divide-base-300">
    <li v-for="(member, i) in members" :key="member.id" class="flex items-center gap-3 py-3">
      <span
        class="grid size-9 shrink-0 place-items-center rounded-full text-sm font-bold"
        :class="member.id === currentBeneficiaryId ? 'bg-accent text-accent-content' : collectedIds.includes(member.id) ? 'bg-primary text-primary-content' : 'bg-base-200'"
      >
        <span class="sr-only">Turno </span>{{ member.order ?? '–' }}
      </span>
      <div class="min-w-0 flex-1">
        <p class="truncate font-semibold">
          {{ member.user.display_name }}
          <span v-if="member.id === myMembershipId" class="badge badge-sm badge-outline ml-1 align-middle">Tú</span>
          <span v-if="member.user.id === adminId" class="badge badge-sm badge-primary ml-1 align-middle">Administrador</span>
        </p>
        <p class="text-sm text-base-content/70">
          <template v-if="member.id === currentBeneficiaryId">Cobra en la ronda en curso</template>
          <template v-else-if="collectedIds.includes(member.id)">Ya cobró</template>
          <template v-else-if="member.order === null">Sin turno asignado todavía</template>
          <template v-else>Todavía no cobra</template>
        </p>
      </div>
      <div v-if="reorderable" class="join">
        <button type="button" class="btn btn-ghost join-item min-h-11 min-w-11" :disabled="busy || i === 0" :aria-label="`Subir a ${member.user.display_name}`" @click="emit('move', i, -1)">
          <Icon name="up" />
        </button>
        <button type="button" class="btn btn-ghost join-item min-h-11 min-w-11" :disabled="busy || i === members.length - 1" :aria-label="`Bajar a ${member.user.display_name}`" @click="emit('move', i, 1)">
          <Icon name="down" />
        </button>
      </div>
      <button
        v-if="removable && member.user.id !== adminId"
        type="button"
        class="btn btn-ghost btn-error min-h-11"
        :disabled="busy"
        :aria-label="`Quitar a ${member.user.display_name} del grupo`"
        @click="emit('remove', member)"
      >
        <Icon name="x" /> Quitar
      </button>
    </li>
  </ol>
</template>
