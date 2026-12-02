import type { Theme } from 'vitepress'
import DefaultTheme from 'vitepress/theme'
import FolderTree from './components/FolderTree.vue'
import './style.css'

export default {
  extends: DefaultTheme,
  enhanceApp({ app }) {
    app.component('FolderTree', FolderTree)
  },
} satisfies Theme
