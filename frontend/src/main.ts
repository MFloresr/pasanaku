import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import { useAuthStore } from './stores/auth'
import './style.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)

// When the session expires anywhere, go back to the login screen.
const auth = useAuthStore()
auth.$subscribe(() => {
  if (auth.loaded && !auth.isLoggedIn && !router.currentRoute.value.meta.public) {
    router.push({ name: 'login', query: { next: router.currentRoute.value.fullPath } })
  }
})

app.mount('#app')
