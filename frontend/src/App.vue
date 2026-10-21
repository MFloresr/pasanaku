<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppLayout from '@/components/AppLayout.vue'

const route = useRoute()
const withLayout = computed(() => !route.meta.public)
</script>

<template>
  <AppLayout v-if="withLayout"><RouterView /></AppLayout>
  <RouterView v-else />
</template>
