import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { authApi, twoFactorApi, type SignInResult, type SocialProof } from '@/api/endpoints'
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

  /** Set while a sign-in waits for the second factor. Only in memory. */
  const pendingChallenge = ref<string | null>(null)

  /** Opens the session, or keeps the challenge and returns false. */
  async function finishSignIn(result: SignInResult): Promise<boolean> {
    if ('requires_2fa' in result) {
      pendingChallenge.value = result.temp_token
      return false
    }
    saveTokens({ access: result.access, refresh: result.refresh })
    user.value = await authApi.me()
    loaded.value = true
    pendingChallenge.value = null
    return true
  }

  /** False when a code is still needed. */
  async function login(login: string, password: string) {
    return finishSignIn(await authApi.login(login, password))
  }

  async function verifyCode(code: string) {
    await finishSignIn(await twoFactorApi.verify(pendingChallenge.value ?? '', code))
  }

  async function register(data: { username: string; email: string; first_name?: string; password: string; accept_privacy: boolean }) {
    await authApi.register(data)
    await login(data.username, data.password)
  }

  /** `passwordRemoved`: the server removed an old password while linking the account. */
  async function socialLogin(proof: SocialProof) {
    const result = await authApi.social(proof)
    return { signedIn: await finishSignIn(result), passwordRemoved: result.password_removed }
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

  return { user, loaded, isLoggedIn, pendingChallenge, restore, login, register, socialLogin, verifyCode, updateProfile, logout }
})
