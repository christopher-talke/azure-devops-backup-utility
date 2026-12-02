<script setup lang="ts">
import { computed, ref } from 'vue'

type Node = { name: string; note: string; children?: Node[] }
const props = defineProps<{ node: Node; depth: number; open: boolean | null; picked: Node | null }>()
const emit = defineEmits<{ pick: [node: Node] }>()
// The first levels start open, so people see the main folders at once.
const shown = ref(props.open ?? (props.depth < 4 || ['projects/', '{project}/'].includes(props.node.name) || props.node.name === '_indexes/'))
const isOpen = computed(() => !!props.node.children && shown.value)
function click() {
  if (props.node.children) shown.value = !shown.value
  emit('pick', props.node)
}
</script>

<template>
  <li>
    <button type="button" class="row" :class="{ dir: node.children, picked: picked === node }"
      :aria-expanded="node.children ? isOpen : undefined" @click="click">
      <span class="arrow" aria-hidden="true">{{ node.children ? (isOpen ? '▾' : '▸') : '' }}</span>
      <span class="name">{{ node.name }}</span>
      <span class="note">{{ node.note }}</span>
    </button>
    <ul v-if="isOpen">
      <FolderNode v-for="n in node.children" :key="n.name" :node="n" :depth="depth + 1" :open="open" :picked="picked" @pick="emit('pick', $event)" />
    </ul>
  </li>
</template>
