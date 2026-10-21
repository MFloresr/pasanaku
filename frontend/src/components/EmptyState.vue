<script setup lang="ts">
defineProps<{ title: string; text?: string }>()
</script>

<template>
  <div class="rounded-[20px] border border-dashed border-base-300 bg-base-100 px-6 py-10 text-center">
    <h3 class="text-lg font-semibold">{{ title }}</h3>
    <p v-if="text" class="mx-auto mt-1 max-w-sm text-base-content/70">{{ text }}</p>
    <div class="mt-5 flex flex-wrap justify-center gap-3"><slot /></div>
  </div>
</template>
