import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface Toast {
  id: number
  kind: 'success' | 'error' | 'info'
  text: string
}

export const useUiStore = defineStore('ui', () => {
  const toasts = ref<Toast[]>([])
  let next = 1

  function show(kind: Toast['kind'], text: string, ms = 4500) {
    const id = next++
    // no repeated messages and at most two on screen, so they never cover the content
    toasts.value = [...toasts.value.filter((t) => t.text !== text), { id, kind, text }].slice(-2)
    setTimeout(() => dismiss(id), ms)
  }
  function dismiss(id: number) {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }

  return {
    toasts,
    dismiss,
    success: (text: string) => show('success', text),
    error: (text: string) => show('error', text, 7000),
    info: (text: string) => show('info', text),
  }
})
