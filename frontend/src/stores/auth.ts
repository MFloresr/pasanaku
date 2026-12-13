import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { authApi } from '@/api/endpoints'
import { clearTokens, readTokens, saveTokens, sessionHooks } from '@/api/http'
import type { User } from '@/api/types'
import { exitDemo, isDemoMode } from '@/demo/session'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const loaded = ref(false) // we already tried to restore the session
  const isLoggedIn = computed(() => user.value !== null)

  async function restore() {
    if (loaded.value) return
    try {
      if (isDemoMode() || readTokens()) user.value = await authApi.me() // the demo needs no tokens
    } catch {
      if (!isDemoMode()) clearTokens() // a finished demo must not close the real session
      user.value = null
    } finally {
      loaded.value = true
    }
  }

  async function login(login: string, password: string) {
    saveTokens(await authApi.login(login, password))
    user.value = await authApi.me()
  }

  async function register(data: { username: string; email: string; first_name?: string; password: string; accept_privacy: boolean }) {
    await authApi.register(data)
    await login(data.username, data.password)
  }

  async function updateProfile(data: { first_name?: string; profile?: { phone?: string } }) {
    user.value = await authApi.update(data)
  }

  function logout() {
    if (isDemoMode()) return exitDemo() // the real tokens stay as they were
    clearTokens()
    user.value = null
  }

  sessionHooks.onExpired = () => {
    user.value = null
  }

  return { user, loaded, isLoggedIn, restore, login, register, updateProfile, logout }
})
