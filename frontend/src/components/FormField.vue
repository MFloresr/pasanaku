<script setup lang="ts">
/** Visible label, optional hint, and the error right under the field (never only at the top of the form). */
defineProps<{ id: string; label: string; error?: string; hint?: string }>()
</script>

<template>
  <div class="mb-4">
    <label :for="id" class="mb-1 block font-medium">{{ label }}</label>
    <slot :described-by="`${id}-msg`" :invalid="!!error" />
    <p v-if="error" :id="`${id}-msg`" class="mt-1 text-sm font-medium text-error" role="alert">{{ error }}</p>
    <p v-else-if="hint" :id="`${id}-msg`" class="mt-1 text-sm text-base-content/70">{{ hint }}</p>
  </div>
</template>
