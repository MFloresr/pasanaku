import { defineStore } from 'pinia'
import { ref } from 'vue'
import { notificationsApi } from '@/api/endpoints'
import type { AppNotification } from '@/api/types'

export const LATEST = 6 // how many the bell panel shows

export const useNotificationsStore = defineStore('notifications', () => {
  const unread = ref(0)
  const latest = ref<AppNotification[]>([])
  const loadingLatest = ref(false)

  async function refreshCount() {
    try {
      unread.value = await notificationsApi.unreadCount()
    } catch {
      /* offline or the session ended: the counter keeps its last value */
    }
  }

  async function loadLatest() {
    loadingLatest.value = true
    try {
      const page = await notificationsApi.list(1)
      latest.value = page.results.slice(0, LATEST)
    } catch {
      /* the panel keeps what it had */
    } finally {
      loadingLatest.value = false
    }
  }

  /** Marks one as read right away in the UI; if the server refuses, the counter is read again. */
  async function markRead(item: AppNotification) {
    if (item.is_read) return
    item.is_read = true
    unread.value = Math.max(0, unread.value - 1)
    const inLatest = latest.value.find((n) => n.id === item.id)
    if (inLatest) inLatest.is_read = true
    try {
      await notificationsApi.markRead(item.id)
    } catch {
      item.is_read = false
      if (inLatest) inLatest.is_read = false
      await refreshCount()
    }
  }

  async function markAllRead() {
    await notificationsApi.markAllRead()
    unread.value = 0
    latest.value.forEach((n) => (n.is_read = true))
  }

  function reset() {
    unread.value = 0
    latest.value = []
  }

  return { unread, latest, loadingLatest, refreshCount, loadLatest, markRead, markAllRead, reset }
})
