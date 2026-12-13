<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppLayout from '@/components/AppLayout.vue'
import DemoBanner from '@/components/DemoBanner.vue'
import DemoExpired from '@/components/DemoExpired.vue'
import UpdatePrompt from '@/components/UpdatePrompt.vue'
import { demoPhase } from '@/demo/session'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const auth = useAuthStore()
const withLayout = computed(() => !route.meta.public && auth.isLoggedIn)
</script>

<template>
  <DemoBanner v-if="demoPhase === 'active'" />
  <DemoExpired v-if="demoPhase === 'expired'" />
  <AppLayout v-if="withLayout"><RouterView /></AppLayout>
  <RouterView v-else />
  <UpdatePrompt />
</template>
