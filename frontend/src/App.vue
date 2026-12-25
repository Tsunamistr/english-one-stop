<script setup lang="ts">
import AppDialogHost from './components/AppDialogHost.vue'
import { BookMarked, BookOpenText, FileUp, House, LibraryBig, Moon, NotebookPen, Settings2, Sparkles, Sun } from 'lucide-vue-next'
import { onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useThemeState } from './composables/useThemeState'

const route = useRoute()
const dark = useThemeState()
function applyTheme() {
  document.documentElement.classList.toggle('dark', dark.value)
  localStorage.setItem('linjian-theme', dark.value ? 'dark' : 'light')
}

function toggleTheme() {
  dark.value = !dark.value
  applyTheme()
}

onMounted(() => {
  dark.value = localStorage.getItem('linjian-theme') === 'dark'
    || (!localStorage.getItem('linjian-theme') && matchMedia('(prefers-color-scheme: dark)').matches)
  applyTheme()
})
</script>

<template>
  <AppDialogHost />
  <div
    class="app-shell"
    :class="{ 'practice-shell': route.path.startsWith('/practice') }"
  >
    <aside class="sidebar" v-if="!route.path.startsWith('/practice')">
      <RouterLink class="brand" to="/">
        <span class="brand-mark" aria-hidden="true"><BookOpenText :size="24" :stroke-width="1.7" /></span>
        <span class="brand-copy"><strong>英语刷题机</strong><small>本地题库 · 静心学习</small></span>
      </RouterLink>
      <nav class="desktop-nav" aria-label="主要导航">
        <RouterLink to="/"><House :size="21" :stroke-width="1.7" /><span>首页</span></RouterLink>
        <RouterLink to="/library"><LibraryBig :size="21" :stroke-width="1.7" /><span>题库与练习</span></RouterLink>
        <RouterLink to="/wrong"><NotebookPen :size="21" :stroke-width="1.7" /><span>错题本</span></RouterLink>
        <RouterLink to="/vocabulary"><BookMarked :size="21" :stroke-width="1.7" /><span>单词本</span></RouterLink>
        <RouterLink to="/imports"><FileUp :size="21" :stroke-width="1.7" /><span>导入题库</span></RouterLink>
        <RouterLink to="/assistant"><Sparkles :size="21" :stroke-width="1.7" /><span>AI 学习助手</span></RouterLink>
        <RouterLink to="/settings"><Settings2 :size="20" /><span>设置</span></RouterLink>
      </nav>
      <div class="sidebar-note">
        <BookOpenText :size="17" />
        <p><strong>安静地读，慢慢地懂</strong><span>学习记录仅保存在本机</span></p>
      </div>
      <button class="theme-button" type="button" @click="toggleTheme" :aria-label="dark ? '切换到浅色模式' : '切换到夜间模式'">
        <Sun v-if="dark" :size="18" /><Moon v-else :size="18" />
        {{ dark ? '浅色模式' : '夜间模式' }}
      </button>
    </aside>
    <main class="main-content">
      <RouterView v-slot="{ Component }">
        <KeepAlive :include="['ImportView', 'UpdatesSettingsView']">
          <component :is="Component" />
        </KeepAlive>
      </RouterView>
    </main>
  </div>
</template>

<style scoped>
@media(max-width:980px){
  .sidebar nav{display:flex;overflow-x:auto;overflow-y:hidden;gap:4px;scroll-padding-inline:8px;scrollbar-width:thin}
  .sidebar nav a{flex:0 0 auto;min-width:104px;padding:4px 10px;white-space:nowrap;font-size:0.9375rem;line-height:1.25}
}
</style>
