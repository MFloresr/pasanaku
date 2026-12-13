import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    public?: boolean // only for people who are not logged in (login, register)
    open?: boolean // reachable logged in or not (privacy policy)
    title: string
  }
}

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', redirect: '/dashboard' },
    { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { public: true, title: 'Entrar' } },
    { path: '/register', name: 'register', component: () => import('@/views/RegisterView.vue'), meta: { public: true, title: 'Crear cuenta' } },
    // `public` also keeps the app layout from re-creating the view when the session appears halfway
    { path: '/auth/github/callback', name: 'github-callback', component: () => import('@/views/OAuthCallbackView.vue'), meta: { public: true, title: 'Entrando con GitHub' } },
    { path: '/two-factor', name: 'two-factor', component: () => import('@/views/TwoFactorView.vue'), meta: { public: true, title: 'Verificación en dos pasos' } },
    { path: '/forgot-password', name: 'forgot-password', component: () => import('@/views/ForgotPasswordView.vue'), meta: { public: true, title: 'Recuperar contraseña' } },
    { path: '/reset-password', name: 'reset-password', component: () => import('@/views/ResetPasswordView.vue'), meta: { open: true, title: 'Nueva contraseña' } },
    { path: '/dashboard', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { title: 'Inicio' } },
    { path: '/groups', name: 'groups', component: () => import('@/views/GroupsView.vue'), meta: { title: 'Mis pasanakus' } },
    { path: '/groups/new', name: 'group-new', component: () => import('@/views/NewGroupView.vue'), meta: { title: 'Nuevo pasanaku' } },
    { path: '/groups/:id', name: 'group', component: () => import('@/views/GroupDetailView.vue'), props: true, meta: { title: 'Pasanaku' } },
    { path: '/notifications', name: 'notifications', component: () => import('@/views/NotificationsView.vue'), meta: { title: 'Notificaciones' } },
    { path: '/privacy', name: 'privacy', component: () => import('@/views/PrivacyView.vue'), meta: { open: true, title: 'Política de privacidad' } },
    { path: '/account', name: 'account', component: () => import('@/views/AccountView.vue'), meta: { title: 'Mi cuenta' } },
    { path: '/join', name: 'join', component: () => import('@/views/JoinView.vue'), meta: { title: 'Unirse a un pasanaku' } },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
})

router.beforeEach(async (to) => {
  if ('demo' in to.query) {
    // `?demo=1` has already done its job: without it, a reload or a shared link does not start anything
    const { demo: _demo, ...query } = to.query
    return { path: to.path, query, hash: to.hash, replace: true }
  }
  const auth = useAuthStore()
  await auth.restore()
  if (to.meta.open) return
  if (!to.meta.public && !auth.isLoggedIn) return { name: 'login', query: { next: to.fullPath } }
  if (to.meta.public && auth.isLoggedIn) return { name: 'dashboard' }
})

router.afterEach((to) => {
  document.title = `${to.meta.title} · Pasanaku`
})
