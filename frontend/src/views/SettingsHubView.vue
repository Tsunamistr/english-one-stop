<script setup lang="ts">
import {
  BookOpen,
  Database,
  Download,
  Eye,
  ExternalLink,
  FileWarning,
  Import,
  Languages,
  MonitorSmartphone,
  Moon,
  NotebookText,
  Settings2,
  Trash2,
} from 'lucide-vue-next'
import { computed } from 'vue'
import { useThemeState } from '../composables/useThemeState'
import { VOCAB_DISPLAY_OPTIONS, loadVocabDisplayConfig } from '../services/vocabularyDisplayConfig'
import { uiLanguage, setUiLanguage, useUiLanguage } from '../services/uiLanguage'
import '../settings-hub.css'

const dark = useThemeState()
const { t } = useUiLanguage()

const vocabularySummary = computed(() => {
  const config = loadVocabDisplayConfig()
  const enabled = VOCAB_DISPLAY_OPTIONS.filter(option => config[option.key]).length
  return t(`${enabled} of ${VOCAB_DISPLAY_OPTIONS.length} helpers on`, `已开启 ${enabled} / ${VOCAB_DISPLAY_OPTIONS.length} 项`)
})

function toggleTheme() {
  dark.value = !document.documentElement.classList.contains('dark')
  localStorage.setItem('linjian-theme', dark.value ? 'dark' : 'light')
  document.documentElement.classList.toggle('dark', dark.value)
}

const groups = computed(() => [
  {
    title: t('Library & data', '题库与数据'),
    items: [
      { label: t('Import', '导入题库'), to: '/imports', icon: Import },
      { label: t('Trash', '回收站'), to: '/trash', icon: Trash2 },
    ],
  },
  {
    title: t('AI & models', 'AI 与模型'),
    items: [
      { label: t('Models & API', '模型与 API'), to: '/settings/model', icon: Settings2 },
    ],
  },
  {
    title: t('Device & maintenance', '设备与维护'),
    items: [
      { label: t('Device sync', '设备同步'), to: '/settings/sync', icon: MonitorSmartphone },
      { label: t('Updates & remote banks', '更新与远程题库'), to: '/settings/updates', icon: Download },
      { label: t('Diagnostics', '诊断日志'), to: '/settings/diagnostics', icon: FileWarning },
    ],
  },
])
</script>

<template>
  <div class="page settings-hub">
    <div class="page-head compact-page-head">
      <div><h1>{{ t('Settings', '设置') }}</h1></div>
    </div>

    <div class="settings-hub-groups">
      <section class="settings-hub-group" aria-labelledby="hub-appearance-title">
      <h2 id="hub-appearance-title" class="settings-hub-group-title">{{ t('Appearance', '外观与显示') }}</h2>
      <div class="settings-hub-rows">
        <div class="settings-hub-row"><span class="settings-hub-row-icon"><Moon :size="19" /></span><strong>{{ t('Dark mode', '深色模式') }}</strong><button class="settings-theme-switch" type="button" role="switch" :aria-checked="dark" :aria-label="t('Dark mode', '深色模式')" @click="toggleTheme"><span /></button></div>
        <div class="settings-hub-row settings-language-row">
          <span class="settings-hub-row-icon"><Languages :size="19" /></span>
          <span class="settings-hub-row-copy"><strong>{{ t('Interface language', '界面语言') }}</strong><small>{{ t('Switch between English and Chinese interface copy', '在英文与中文界面文案之间切换') }}</small></span>
          <div class="settings-language-switch" role="group" :aria-label="t('Interface language', '界面语言')">
            <button class="button compact" :class="{ secondary: uiLanguage !== 'en' }" type="button" :aria-pressed="uiLanguage === 'en'" @click="setUiLanguage('en')">English</button>
            <button class="button compact" :class="{ secondary: uiLanguage !== 'zh' }" type="button" :aria-pressed="uiLanguage === 'zh'" @click="setUiLanguage('zh')">中文</button>
          </div>
        </div>
        <RouterLink class="settings-hub-row link" to="/settings/vocabulary">
          <span class="settings-hub-row-icon"><Eye :size="19" /></span>
          <span class="settings-hub-row-copy"><strong>{{ t('Vocabulary display', '单词本设置') }}</strong><small>{{ vocabularySummary }}</small></span>
          <b class="settings-hub-chevron" aria-hidden="true">›</b>
        </RouterLink>
      </div>
      </section>

      <section v-for="group in groups" :key="group.title" class="settings-hub-group" :aria-labelledby="`hub-${group.title}`">
        <h2 :id="`hub-${group.title}`" class="settings-hub-group-title">{{ group.title }}</h2>
        <div class="settings-hub-rows">
          <RouterLink v-for="item in group.items" :key="item.label" class="settings-hub-row link" :to="item.to">
            <span class="settings-hub-row-icon"><component :is="item.icon" :size="19" /></span>
            <span><strong>{{ item.label }}</strong></span>
            <b class="settings-hub-chevron" aria-hidden="true">›</b>
          </RouterLink>
        </div>
      </section>

      <section class="settings-hub-group" aria-labelledby="hub-help">
        <h2 id="hub-help" class="settings-hub-group-title">{{ t('Help', '帮助') }}</h2>
        <div class="settings-hub-rows">
          <RouterLink class="settings-hub-row link" to="/help">
            <span class="settings-hub-row-icon"><BookOpen :size="19" /></span>
            <span><strong>{{ t('How to use English One-Stop', '使用帮助') }}</strong></span>
            <b class="settings-hub-chevron" aria-hidden="true">›</b>
          </RouterLink>
          <a class="settings-hub-row link" href="https://api.xiaoheihe.cn/v3/bbs/app/api/web/share?h_camp=link&amp;h_src=YXBwX3NoYXJl&amp;link_id=0ad4723fda0b" target="_blank" rel="noopener noreferrer">
            <span class="settings-hub-row-icon"><NotebookText :size="19" /></span>
            <span><strong>{{ t('Send feedback', '问题反馈') }}</strong></span>
            <ExternalLink class="settings-hub-chevron" :size="17" />
          </a>
        </div>
      </section>
    </div>

    <div class="settings-hub-brand" aria-hidden="true"><Database :size="15" />{{ t('Study data stays on this device. Back it up any time in Device sync.', '学习数据保存在本机，可随时在设备同步中备份') }}</div>
  </div>
</template>

<style scoped>
.settings-language-row {
  grid-template-columns: 32px minmax(0, 1fr) auto;
}
.settings-language-switch {
  display: flex;
  gap: 6px;
  margin-left: auto;
  flex: none;
}
.settings-language-switch .button {
  min-height: 34px;
  padding: 5px 12px;
  font-size: .8rem;
}
</style>
