<script setup lang="ts">
import type { AppNotification, NotificationType } from '@/api/types'
import { timeAgo } from '@/utils/format'
import Icon from './Icon.vue'

defineProps<{ item: AppNotification }>()
defineEmits<{ open: [item: AppNotification] }>()

const ICON: Record<NotificationType, 'clock' | 'alert' | 'check' | 'repeat' | 'star' | 'users'> = {
  payment_due: 'clock',
  payment_late: 'alert',
  payment_received: 'check',
  round_closed: 'repeat',
  turn_assigned: 'star',
  group_started: 'users',
}
</script>

<template>
  <button type="button" class="flex w-full items-start gap-3 rounded-[12px] p-3 text-left hover:bg-base-200 focus-visible:bg-base-200" @click="$emit('open', item)">
    <Icon :name="ICON[item.type] ?? 'info'" :size="20" class="mt-0.5 shrink-0" :class="item.is_read ? 'text-base-content/60' : 'text-primary'" />
    <span class="min-w-0 flex-1">
      <span class="block" :class="item.is_read ? '' : 'font-bold'">
        {{ item.title }}<span v-if="!item.is_read" class="sr-only"> (sin leer)</span>
      </span>
      <span class="block text-sm text-base-content/80">{{ item.message }}</span>
      <time :datetime="item.created_at" class="block text-sm text-base-content/70">{{ timeAgo(item.created_at) }}</time>
    </span>
    <span v-if="!item.is_read" class="mt-2 size-2.5 shrink-0 rounded-full bg-secondary" aria-hidden="true"></span>
  </button>
</template>
