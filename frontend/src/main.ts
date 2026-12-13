import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import { sessionHooks } from './api/http'
import { bootDemo } from './demo/session'
import { router } from './router'
import { useAuthStore } from './stores/auth'
import { listenForInstall } from './pwa/install'
import { startServiceWorker } from './pwa/register'
import './style.css'

bootDemo() // before the router's first navigation, which already needs to know who is logged in

const app = createApp(App)
app.use(createPinia())
app.use(router)

// When the session expires while using the app, go back to the login screen (and come back to the same page after).
useAuthStore() // creating the store registers its session hook
const clearSession = sessionHooks.onExpired
sessionHooks.onExpired = () => {
  clearSession()
  const current = router.currentRoute.value
  if (!current.meta.public && !current.meta.open) router.push({ name: 'login', query: { next: current.fullPath } })
}

app.mount('#app')

listenForInstall()
startServiceWorker()
