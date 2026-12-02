<script setup lang="ts">
import { computed, ref } from 'vue'
import data from '../../../structure.json'
import links from '../../../parts/generated/links.json'
import FolderNode from './FolderNode.vue'

type Node = { name: string; note: string; code?: string; sample?: unknown; repo?: boolean; children?: Node[] }
const modes = [
  ['', 'No zip'],
  ['repos', '--compress repos'],
  ['project', '--compress project'],
  ['all', '--compress all'],
]
const mode = ref('')
const picked = ref<Node | null>(null)
const open = ref<boolean | null>(null)
const round = ref(0) // goes up to redraw the tree

const zip = (n: Node, note: string): Node => ({ name: n.name.replace('/', '.tar.gz'), note, children: [n] })

// The same changes src/compress.py makes.
function change(n: Node): Node {
  if (mode.value === 'repos' && n.repo) return zip(n, 'A zipped Git copy. ado-restore can use it as it is')
  if (mode.value === 'project' && n.name === '{project}/') return zip(n, 'One zipped project. Unzip it to see inside')
  return n.children ? { ...n, children: n.children.map(change) } : n
}
const roots = computed<Node[]>(() => {
  const root = data as Node
  const inside = mode.value === 'all'
    ? [{ ...root, note: 'Stays outside the zip so the dashboard can read it', children: [root.children![0]] },
       zip(root, 'The whole backup, with a copy of _indexes. Its log stops when zipping starts')]
    : [change(root)]
  return [{ name: 'ado-backup/', note: 'The output folder', children: [
    { name: '{host}/', note: 'Such as dev.azure.com', children: [
      { name: '{org}/', note: 'Your organisation', children: inside }] }] }]
})
const code = computed(() => picked.value?.code && (links as Record<string, string>)[picked.value.code])
function setMode(m: string) { mode.value = m; picked.value = null; open.value = null; round.value++ }
function setOpen(v: boolean) { open.value = v; round.value++ }
</script>

<template>
  <div class="folder-tree">
    <div class="bar" role="group" aria-label="Zip setting">
      <button v-for="m in modes" :key="m[0]" type="button" :aria-pressed="mode === m[0]" @click="setMode(m[0])">{{ m[1] }}</button>
      <span />
      <button type="button" @click="setOpen(true)">Open all</button>
      <button type="button" @click="setOpen(false)">Close all</button>
    </div>
    <ul :key="round" class="root">
      <FolderNode v-for="n in roots" :key="n.name" :node="n" :depth="0" :open="open" :picked="picked" @pick="picked = $event" />
    </ul>
    <div class="info" aria-live="polite">
      <template v-if="picked">
        <strong>{{ picked.name }}</strong>
        <p>{{ picked.note }}. <a v-if="code" :href="code">See the code</a></p>
        <pre v-if="picked.sample">{{ JSON.stringify(picked.sample, null, picked.name.endsWith('l') ? 0 : 2) }}</pre>
      </template>
      <p v-else>Click a folder or file to see what it is. Names in {braces} change for each backup.</p>
    </div>
  </div>
</template>

<style>
.folder-tree { border: 1px solid var(--vp-c-divider); border-radius: 4px; margin: 16px 0; font-size: 14px; }
.folder-tree .bar { display: flex; flex-wrap: wrap; gap: 4px; padding: 8px; border-bottom: 1px solid var(--vp-c-divider); }
.folder-tree .bar span { flex: 1; }
.folder-tree .bar button { padding: 2px 10px; border-radius: 2px; font-size: 13px; }
.folder-tree .bar button:hover { background: var(--vp-c-bg-soft); }
.folder-tree .bar button[aria-pressed='true'] { background: var(--vp-c-brand-soft); font-weight: 600; }
.folder-tree ul { list-style: none; margin: 0; padding: 0 0 0 18px; }
.folder-tree ul.root { max-height: 480px; overflow: auto; padding: 8px; }
.folder-tree li { margin: 0; }
.folder-tree .row { display: flex; gap: 8px; align-items: baseline; width: 100%; padding: 1px 6px; border-radius: 2px; text-align: left; line-height: 24px; }
.folder-tree .row:hover { background: var(--vp-c-bg-soft); }
.folder-tree .row.picked { background: var(--vp-c-brand-soft); }
.folder-tree .arrow { width: 10px; flex: none; color: var(--vp-c-text-3); }
.folder-tree .name { font-family: var(--vp-font-family-mono); font-size: 13px; white-space: nowrap; }
.folder-tree .dir .name { font-weight: 600; }
.folder-tree .note { color: var(--vp-c-text-3); font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.folder-tree .info { min-height: 72px; padding: 10px 14px; border-top: 1px solid var(--vp-c-divider); background: var(--vp-c-bg-soft); }
.folder-tree .info p { margin: 4px 0; line-height: 22px; }
.folder-tree .info pre { margin: 8px 0 0; overflow-x: auto; font-size: 12px; line-height: 18px; }
@media (max-width: 640px) { .folder-tree .note { display: none; } }
</style>
