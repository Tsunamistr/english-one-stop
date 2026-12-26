<script setup lang="ts">
import AppDialogHost from './components/AppDialogHost.vue'
import { BookMarked, BookOpenText, FileUp, House, LibraryBig, Moon, MoreHorizontal, NotebookPen, PenLine, Settings2, Sparkles, Sun } from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useThemeState } from './composables/useThemeState'

const route = useRoute()
const dark = useThemeState()
const moreOpen = ref(false)
const morePanel = ref<HTMLElement | null>(null)
const moreActive = computed(() =>
  route.path.startsWith('/imports') || route.path.startsWith('/assistant')
  || route.path.startsWith('/settings') || route.path.startsWith('/subjective'),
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
        <span class="brand-copy"><strong>Quiet Desk</strong><small>English exam practice</small></span>
      </RouterLink>
      <nav class="desktop-nav" aria-label="Main navigation">
        <RouterLink to="/"><House :size="21" :stroke-width="1.7" /><span>Home</span></RouterLink>
        <RouterLink to="/library"><LibraryBig :size="21" :stroke-width="1.7" /><span>Library</span></RouterLink>
        <RouterLink to="/subjective" class="nav-more-item"><PenLine :size="21" :stroke-width="1.7" /><span>Writing</span></RouterLink>
        <RouterLink to="/wrong"><NotebookPen :size="21" :stroke-width="1.7" /><span>Mistakes</span></RouterLink>
        <RouterLink to="/vocabulary"><BookMarked :size="21" :stroke-width="1.7" /><span>Vocabulary</span></RouterLink>
        <RouterLink to="/imports" class="nav-more-item"><FileUp :size="21" :stroke-width="1.7" /><span>Import</span></RouterLink>
        <RouterLink to="/assistant" class="nav-more-item"><Sparkles :size="21" :stroke-width="1.7" /><span>AI Tutor</span></RouterLink>
        <RouterLink to="/settings" class="nav-more-item"><Settings2 :size="20" /><span>Settings</span></RouterLink>
        <button
          class="mobile-more-toggle"
          :class="{ 'is-active': moreActive }"
          type="button"
          aria-haspopup="dialog"
          :aria-expanded="moreOpen"
          @click="toggleMore"
        >
          <MoreHorizontal :size="21" :stroke-width="1.7" /><span>More</span>
        </button>
      </nav>
      <div class="sidebar-note">
        <BookOpenText :size="17" />
        <p><strong>Read closely. Learn calmly.</strong><span>Everything stays on this device.</span></p>
      </div>
      <button class="theme-button" type="button" @click="toggleTheme" :aria-label="dark ? 'Switch to light mode' : 'Switch to dark mode'">
        <Sun v-if="dark" :size="18" /><Moon v-else :size="18" />
        {{ dark ? 'Light mode' : 'Dark mode' }}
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
        <span class="mobile-more-title">More</span>
        <RouterLink to="/subjective" class="mobile-more-link" @click="moreOpen = false"><PenLine :size="19" /><span>Writing</span></RouterLink>
        <RouterLink to="/imports" class="mobile-more-link" @click="moreOpen = false"><FileUp :size="19" /><span>Import</span></RouterLink>
        <RouterLink to="/assistant" class="mobile-more-link" @click="moreOpen = false"><Sparkles :size="19" /><span>AI Tutor</span></RouterLink>
        <RouterLink to="/settings" class="mobile-more-link" @click="moreOpen = false"><Settings2 :size="19" /><span>Settings</span></RouterLink>
        <button type="button" class="mobile-more-link mobile-more-theme" @click="toggleTheme(); moreOpen = false">
          <Sun v-if="dark" :size="19" /><Moon v-else :size="19" /><span>{{ dark ? 'Light mode' : 'Dark mode' }}</span>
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
