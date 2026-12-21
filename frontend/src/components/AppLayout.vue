<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { hayGuia, iniciarGuia } from '@/guia/guia'
import { canInstallNow, install } from '@/pwa/install'
import { useNotificationPolling } from '@/composables/useNotificationPolling'
import { usePush } from '@/composables/usePush'
import { exitDemo, isDemoMode } from '@/demo/session'
import { useAuthStore } from '@/stores/auth'
import { useNotificationsStore } from '@/stores/notifications'
import Icon from './Icon.vue'
import InstallHelp from './InstallHelp.vue'
import InstallPrompt from './InstallPrompt.vue'
import NotificationBell from './NotificationBell.vue'
import OfflineBanner from './OfflineBanner.vue'
import ToastHost from './ToastHost.vue'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const push = usePush()
const notifications = useNotificationsStore()
useNotificationPolling() // only exists while logged in: this layout is not shown otherwise

const NAV = [
  { to: '/dashboard', label: 'Inicio', icon: 'home' },
  { to: '/groups', label: 'Mis pasanakus', icon: 'users' },
  { to: '/join', label: 'Unirse', icon: 'key' },
] as const

const dark = ref(false)

onMounted(() => {
  const saved = (() => {
    try {
      return localStorage.getItem('pasanaku-theme')
    } catch {
      return null
    }
  })()
  dark.value = saved ? saved === 'pasanaku-dark' : window.matchMedia('(prefers-color-scheme: dark)').matches
  document.documentElement.dataset.theme = dark.value ? 'pasanaku-dark' : 'pasanaku'
})

function toggleTheme() {
  dark.value = !dark.value
  const theme = dark.value ? 'pasanaku-dark' : 'pasanaku'
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem('pasanaku-theme', theme)
  } catch {
    /* the choice just won't be remembered */
  }
}

async function logout() {
  if (isDemoMode()) return exitDemo()
  await push.disableQuietly() // a shared phone must not keep showing the reminders of whoever just left
  auth.logout()
  notifications.reset()
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="min-h-dvh bg-base-200">
    <a href="#contenido" class="btn btn-primary absolute left-2 top-2 z-[70] -translate-y-20 focus:translate-y-0">Saltar al contenido</a>

    <OfflineBanner />

    <header class="sticky top-[var(--demo-bar,0px)] z-40 border-b border-base-300 bg-base-100/95 backdrop-blur">
      <div class="mx-auto flex h-16 max-w-5xl items-center gap-2 px-4 sm:gap-4">
        <RouterLink to="/dashboard" translate="no" class="flex shrink-0 items-center gap-2 font-display text-xl font-extrabold text-primary" aria-label="Pasanaku, ir al inicio">
          <img src="/favicon.svg" alt="" width="32" height="32" class="rounded-lg" />
          <span class="hidden min-[400px]:inline">Pasanaku</span>
        </RouterLink>

        <nav class="ml-6 hidden gap-1 md:flex" aria-label="Principal" data-guia="menu">
          <RouterLink
            v-for="item in NAV"
            :key="item.to"
            :to="item.to"
            class="btn btn-ghost min-h-11"
            active-class="bg-base-200 font-bold text-primary"
          >
            <Icon :name="item.icon" />
            {{ item.label }}
          </RouterLink>
        </nav>

        <div class="ml-auto flex items-center sm:gap-1">
          <span data-guia="avisos" class="flex"><NotificationBell /></span>
          <button v-if="hayGuia(route.name)" type="button" class="btn btn-ghost min-h-11 min-w-11 px-3 sm:px-4" aria-label="Guía paso a paso de esta pantalla" title="Guía paso a paso" data-guia="guia" @click="iniciarGuia(route.name)">
            <Icon name="info" />
            <span class="hidden lg:inline">Guía</span>
          </button>
          <button v-if="canInstallNow" type="button" class="btn btn-ghost min-h-11 min-w-11 px-3 sm:px-4" aria-label="Instalar Pasanaku como app" title="Instalar la app" data-guia="instalar" @click="install">
            <Icon name="download" />
            <span class="hidden lg:inline">Instalar</span>
          </button>
          <button type="button" class="btn btn-ghost min-h-11 min-w-11 px-3 sm:px-4" data-guia="tema" :aria-label="dark ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro'" @click="toggleTheme">
            <Icon :name="dark ? 'sun' : 'moon'" />
          </button>
          <RouterLink to="/account" class="btn btn-ghost min-h-11 px-3 sm:px-4" active-class="bg-base-200 font-bold" data-guia="cuenta">
            <Icon name="user" />
            <span class="hidden sm:inline">{{ auth.user?.display_name }}</span>
            <span class="sr-only sm:hidden">Mi cuenta</span>
          </RouterLink>
          <button type="button" class="btn btn-ghost min-h-11 px-3 sm:px-4" @click="logout">
            <Icon name="logout" />
            <span class="hidden sm:inline">Salir</span>
            <span class="sr-only sm:hidden">Salir</span>
          </button>
        </div>
      </div>
    </header>

    <main id="contenido" tabindex="-1" class="mx-auto max-w-5xl px-4 pb-28 pt-6 outline-none md:pb-12">
      <InstallPrompt />
      <slot />
      <p class="mt-10 text-center text-sm text-base-content/70">
        Pasanaku solo organiza turnos y aportes. El dinero se entrega fuera de la app.
        <RouterLink to="/privacy" class="link ml-1">Privacidad</RouterLink>
      </p>
    </main>

    <nav class="fixed inset-x-0 bottom-0 z-40 border-t border-base-300 bg-base-100 pb-[env(safe-area-inset-bottom)] md:hidden" aria-label="Principal" data-guia="menu">
      <ul class="mx-auto grid max-w-md grid-cols-3">
        <li v-for="item in NAV" :key="item.to">
          <RouterLink
            :to="item.to"
            class="flex min-h-16 flex-col items-center justify-center gap-1 text-sm text-base-content/70"
            active-class="font-bold !text-primary"
          >
            <Icon :name="item.icon" :size="24" />
            {{ item.label }}
          </RouterLink>
        </li>
      </ul>
    </nav>

    <InstallHelp />
    <ToastHost />
  </div>
</template>
