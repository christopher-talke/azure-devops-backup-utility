<script setup lang="ts">
import { ref } from 'vue'
import { withBase } from 'vitepress'

defineProps<{ page: string; alt: string }>()
const modes = ['light', 'dark'] as const
const picked = ref('') // empty: the same as the website theme
</script>

<template>
  <figure class="dashboard-screenshot" :data-mode="picked">
    <div class="shot-modes" role="group" aria-label="Picture theme">
      <button v-for="m in modes" :key="m" type="button" :class="`shot-${m}`" :aria-label="`Show ${m} mode`" @click="picked = m">
        {{ m === 'light' ? 'Light' : 'Dark' }}
      </button>
    </div>
    <img v-for="m in modes" :key="m" :class="`shot-${m}`" :src="withBase(`/images/dashboard-${page}-${m}.png`)" :alt="`${alt} (${m} mode)`">
  </figure>
</template>
