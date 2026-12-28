<script setup lang="ts">
import AppDialogHost from './components/AppDialogHost.vue'
import { BookMarked, BookOpenText, FileUp, House, LibraryBig, Moon, MoreHorizontal, Newspaper, NotebookPen, Settings2, Sparkles, Sun } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useThemeState } from './composables/useThemeState'
import { useActivity } from './services/activity'
import { useUiLanguage } from './services/uiLanguage'

const route = useRoute()
const dark = useThemeState()
const { t } = useUiLanguage()
const { checkIn: checkInActivity } = useActivity()
let activityTimer: number | null = null
const moreOpen = ref(false)
const morePanel = ref<HTMLElement | null>(null)
const moreActive = computed(() =>
  route.path.startsWith('/imports') || route.path.startsWith('/assistant')
  || route.path.startsWith('/reading') || route.path.startsWith('/settings'),
)
async function toggleMore() {
  moreOpen.value = !moreOpen.value
  if (moreOpen.value) {
    await nextTick()
    morePanel.value?.querySelector<HTMLElement>('a, button')?.focus()
  }
}
watch(() => route.fullPath, () => { moreOpen.value = false })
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
  void checkInActivity()
  // A visit that crosses local midnight lights the new day without a reload.
  activityTimer = window.setInterval(() => { void checkInActivity() }, 60000)
})

onBeforeUnmount(() => {
  if (activityTimer !== null) window.clearInterval(activityTimer)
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
        <span class="brand-copy"><strong>{{ t('English One-Stop', '英语一站式') }}</strong><small>{{ t('One-stop English learning', '一站式英语学习') }}</small></span>
      </RouterLink>
      <nav class="desktop-nav" aria-label="Main navigation">
        <RouterLink to="/"><House :size="21" :stroke-width="1.7" /><span>{{ t('Home', '首页') }}</span></RouterLink>
        <RouterLink to="/library" :class="{ 'router-link-active': route.path.startsWith('/library') || route.path.startsWith('/subjective') }"><LibraryBig :size="21" :stroke-width="1.7" /><span>{{ t('Library', '题库与练习') }}</span></RouterLink>
        <RouterLink to="/wrong"><NotebookPen :size="21" :stroke-width="1.7" /><span>{{ t('Mistakes', '错题本') }}</span></RouterLink>
        <RouterLink to="/vocabulary"><BookMarked :size="21" :stroke-width="1.7" /><span>{{ t('Vocabulary', '单词本') }}</span></RouterLink>
        <RouterLink to="/reading" class="nav-more-item"><Newspaper :size="21" :stroke-width="1.7" /><span>{{ t('Reading', '外刊阅读') }}</span></RouterLink>
        <RouterLink to="/assistant" class="nav-more-item"><Sparkles :size="21" :stroke-width="1.7" /><span>{{ t('AI Tutor', 'AI 学习助手') }}</span></RouterLink>
        <RouterLink to="/imports" class="nav-more-item"><FileUp :size="21" :stroke-width="1.7" /><span>{{ t('Import', '导入题库') }}</span></RouterLink>
        <RouterLink to="/settings" class="nav-more-item"><Settings2 :size="20" /><span>{{ t('Settings', '设置') }}</span></RouterLink>
        <button
          class="mobile-more-toggle"
          :class="{ 'is-active': moreActive }"
          type="button"
          aria-haspopup="dialog"
          :aria-expanded="moreOpen"
          @click="toggleMore"
        >
          <MoreHorizontal :size="21" :stroke-width="1.7" /><span>{{ t('More', '更多') }}</span>
        </button>
      </nav>
      <div class="sidebar-note">
        <p><strong>{{ t('Your desk, your pace.', '你的书桌，你的节奏。') }}</strong><span>{{ t('Progress stays on this device.', '学习记录仅保存在本机。') }}</span></p>
      </div>
      <button class="theme-button" type="button" @click="toggleTheme" :aria-label="dark ? t('Switch to light mode', '切换到浅色模式') : t('Switch to dark mode', '切换到深色模式')">
        <Sun v-if="dark" :size="18" /><Moon v-else :size="18" />
        {{ dark ? t('Light mode', '浅色模式') : t('Dark mode', '深色模式') }}
      </button>
    </aside>
    <Teleport to="body">
      <div v-if="moreOpen" class="mobile-more-backdrop" aria-hidden="true" @click="moreOpen = false"></div>
      <div
        v-if="moreOpen"
        ref="morePanel"
        class="mobile-more"
        role="dialog"
        aria-label="More navigation"
        @keydown.esc="moreOpen = false"
      >
        <span class="mobile-more-title">{{ t('More', '更多') }}</span>
        <RouterLink to="/reading" class="mobile-more-link" @click="moreOpen = false"><Newspaper :size="19" /><span>{{ t('Reading', '外刊阅读') }}</span></RouterLink>
        <RouterLink to="/assistant" class="mobile-more-link" @click="moreOpen = false"><Sparkles :size="19" /><span>{{ t('AI Tutor', 'AI 学习助手') }}</span></RouterLink>
        <RouterLink to="/imports" class="mobile-more-link" @click="moreOpen = false"><FileUp :size="19" /><span>{{ t('Import', '导入题库') }}</span></RouterLink>
        <RouterLink to="/settings" class="mobile-more-link" @click="moreOpen = false"><Settings2 :size="19" /><span>{{ t('Settings', '设置') }}</span></RouterLink>
        <button type="button" class="mobile-more-link mobile-more-theme" @click="toggleTheme(); moreOpen = false">
          <Sun v-if="dark" :size="19" /><Moon v-else :size="19" /><span>{{ dark ? t('Light mode', '浅色模式') : t('Dark mode', '深色模式') }}</span>
        </button>
      </div>
    </Teleport>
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
.mobile-more-backdrop {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: color-mix(in srgb, var(--ink) 24%, transparent);
}
.mobile-more {
  position: fixed;
  right: 12px;
  bottom: calc(78px + env(safe-area-inset-bottom, 0px));
  left: 12px;
  z-index: 61;
  display: grid;
  gap: 4px;
  padding: 10px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--surface-raised);
  box-shadow: var(--shadow);
  color: var(--ink);
}
.mobile-more-title {
  padding: 4px 10px 6px;
  color: var(--muted);
  font-size: .74rem;
  font-weight: 600;
  letter-spacing: .04em;
}
.mobile-more-link {
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  min-height: 48px;
  padding: 10px 12px;
  border: 0;
  border-radius: 11px;
  background: transparent;
  color: var(--ink);
  font-family: var(--font-ui);
  font-size: .9rem;
  font-weight: 550;
  text-align: left;
  text-decoration: none;
}
.mobile-more-link > svg { color: var(--muted); flex: none; }
.mobile-more-link:hover,
.mobile-more-link:focus-visible {
  background: var(--primary-faint);
  color: var(--ink);
  outline: none;
}
.mobile-more-link:hover > svg,
.mobile-more-link:focus-visible > svg { color: var(--primary); }
.mobile-more-theme { border-top: 1px solid var(--line); border-radius: 0 0 11px 11px; margin-top: 2px; }
@media (min-width: 981px) {
  .mobile-more, .mobile-more-backdrop { display: none; }
}
</style>
