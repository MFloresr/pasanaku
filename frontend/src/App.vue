<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppLayout from '@/components/AppLayout.vue'
import UpdatePrompt from '@/components/UpdatePrompt.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const auth = useAuthStore()
const withLayout = computed(() => !route.meta.public && auth.isLoggedIn)
</script>

<template>
  <AppLayout v-if="withLayout"><RouterView /></AppLayout>
  <RouterView v-else />
  <UpdatePrompt />
</template>
