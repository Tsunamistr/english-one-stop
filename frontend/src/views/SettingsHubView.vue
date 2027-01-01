<script setup lang="ts">
import {
  BookOpen,
  ChevronRight,
  Database,
  DatabaseBackup,
  Download,
  ExternalLink,
  Eye,
  FileWarning,
  Import,
  Languages,
  Moon,
  NotebookText,
  Settings2,
  Trash2,
} from 'lucide-vue-next'
import { computed } from 'vue'
import { useThemeState } from '../composables/useThemeState'
import { VOCAB_DISPLAY_OPTIONS, loadVocabDisplayConfig } from '../services/vocabularyDisplayConfig'
import { uiLanguage, setUiLanguage, useUiLanguage } from '../services/uiLanguage'
import { COMMUNITY_LINKS } from '../services/communityLinks'
import { writeLocal } from '../services/storageKeys'
import '../settings-hub.css'

const dark = useThemeState()
const { t } = useUiLanguage()
const guideUrl = computed(() => `${COMMUNITY_LINKS.github}/blob/main/docs/user-guide${uiLanguage.value === 'zh' ? '' : '.en'}.md`)

const vocabularySummary = computed(() => {
  const config = loadVocabDisplayConfig()
  const enabled = VOCAB_DISPLAY_OPTIONS.filter(option => config[option.key]).length
  return t(`${enabled} of ${VOCAB_DISPLAY_OPTIONS.length} helpers on`, `已开启 ${enabled} / ${VOCAB_DISPLAY_OPTIONS.length} 项`)
})

function toggleTheme() {
  dark.value = !document.documentElement.classList.contains('dark')
  writeLocal('theme', dark.value ? 'dark' : 'light')
  document.documentElement.classList.toggle('dark', dark.value)
}

const groups = computed(() => [
  {
    id: 'library',
    title: t('Library & data', '题库与数据'),
    items: [
      { label: t('Import', '导入题库'), description: t('Bring in papers and bank packages', '导入试卷和题库包'), to: '/imports', icon: Import },
      { label: t('Backup & restore', '备份与恢复'), description: t('Automatic snapshots, export and restore', '自动快照、导出与恢复学习数据'), to: '/settings/backup', icon: DatabaseBackup },
      { label: t('Trash', '回收站'), description: t('Restore deleted items within seven days', '恢复七天内删除的内容'), to: '/trash', icon: Trash2 },
    ],
  },
  {
    id: 'ai',
    title: t('AI & models', 'AI 与模型'),
    items: [
      { label: t('Models & API', '模型与 API'), description: t('Connect providers and choose visible models', '连接模型服务商并选择可见模型'), to: '/settings/model', icon: Settings2 },
    ],
  },
  {
    id: 'device',
    title: t('Device & maintenance', '设备与维护'),
    items: [
      { label: t('Updates', '程序更新'), description: t('Check app updates and verify packages', '检查程序更新并校验安装包'), to: '/settings/updates', icon: Download },
      { label: t('Diagnostics', '诊断日志'), description: t('Local redacted logs for troubleshooting', '查看本机脱敏日志，用于排查问题'), to: '/settings/diagnostics', icon: FileWarning },
    ],
  },
])
</script>

<template>
  <div class="page settings-hub">
    <div class="page-head compact-page-head settings-hub-head">
      <div>
        <h1>{{ t('Settings', '设置') }}</h1>
        <p class="lead">{{ t('Appearance, library data, models and device tools — all in one place.', '外观、题库数据、模型与设备维护，都在这里。') }}</p>
      </div>
    </div>

    <div class="settings-hub-columns">
      <div class="settings-hub-column">
        <section class="settings-hub-group" aria-labelledby="hub-appearance-title">
          <h2 id="hub-appearance-title" class="settings-hub-group-title">{{ t('Appearance', '外观与显示') }}</h2>
          <div class="settings-hub-rows">
            <div class="settings-hub-row">
              <span class="settings-hub-row-icon"><Moon :size="18" /></span>
              <span class="settings-hub-row-copy"><strong>{{ t('Dark mode', '深色模式') }}</strong><small>{{ t('Use the low-light colour scheme', '使用更柔和的深色界面') }}</small></span>
              <button class="settings-theme-switch" type="button" role="switch" :aria-checked="dark" :aria-label="t('Dark mode', '深色模式')" @click="toggleTheme"><span /></button>
            </div>
            <div class="settings-hub-row settings-language-row">
              <span class="settings-hub-row-icon"><Languages :size="18" /></span>
              <span class="settings-hub-row-copy"><strong>{{ t('Interface language', '界面语言') }}</strong><small>{{ t('English or Chinese interface copy', '在英文与中文界面文案之间切换') }}</small></span>
              <div class="settings-language-switch" role="group" :aria-label="t('Interface language', '界面语言')">
                <button class="button compact" :class="{ secondary: uiLanguage !== 'en' }" type="button" :aria-pressed="uiLanguage === 'en'" @click="setUiLanguage('en')">English</button>
                <button class="button compact" :class="{ secondary: uiLanguage !== 'zh' }" type="button" :aria-pressed="uiLanguage === 'zh'" @click="setUiLanguage('zh')">中文</button>
              </div>
            </div>
            <RouterLink class="settings-hub-row link" to="/settings/vocabulary">
              <span class="settings-hub-row-icon"><Eye :size="18" /></span>
              <span class="settings-hub-row-copy"><strong>{{ t('Vocabulary display', '单词本设置') }}</strong><small>{{ vocabularySummary }}</small></span>
              <ChevronRight class="settings-hub-chevron" :size="18" aria-hidden="true" />
            </RouterLink>
          </div>
        </section>

        <section v-for="group in groups.slice(0, 1)" :key="group.id" class="settings-hub-group" :aria-labelledby="`hub-${group.id}`">
          <h2 :id="`hub-${group.id}`" class="settings-hub-group-title">{{ group.title }}</h2>
          <div class="settings-hub-rows">
            <RouterLink v-for="item in group.items" :key="item.to" class="settings-hub-row link" :to="item.to">
              <span class="settings-hub-row-icon"><component :is="item.icon" :size="18" /></span>
              <span class="settings-hub-row-copy"><strong>{{ item.label }}</strong><small>{{ item.description }}</small></span>
              <ChevronRight class="settings-hub-chevron" :size="18" aria-hidden="true" />
            </RouterLink>
          </div>
        </section>
      </div>

      <div class="settings-hub-column">
        <section v-for="group in groups.slice(1)" :key="group.id" class="settings-hub-group" :aria-labelledby="`hub-${group.id}`">
          <h2 :id="`hub-${group.id}`" class="settings-hub-group-title">{{ group.title }}</h2>
          <div class="settings-hub-rows">
            <RouterLink v-for="item in group.items" :key="item.to" class="settings-hub-row link" :to="item.to">
              <span class="settings-hub-row-icon"><component :is="item.icon" :size="18" /></span>
              <span class="settings-hub-row-copy"><strong>{{ item.label }}</strong><small>{{ item.description }}</small></span>
              <ChevronRight class="settings-hub-chevron" :size="18" aria-hidden="true" />
            </RouterLink>
          </div>
        </section>

        <section class="settings-hub-group" aria-labelledby="hub-help">
          <h2 id="hub-help" class="settings-hub-group-title">{{ t('Help', '帮助') }}</h2>
          <div class="settings-hub-rows">
            <RouterLink class="settings-hub-row link" to="/help">
              <span class="settings-hub-row-icon"><BookOpen :size="18" /></span>
              <span class="settings-hub-row-copy"><strong>{{ t('How to use English One-Stop', '使用帮助') }}</strong><small>{{ t('Troubleshooting, reporting and privacy notes', '快速排查、问题反馈与隐私说明') }}</small></span>
              <ChevronRight class="settings-hub-chevron" :size="18" aria-hidden="true" />
            </RouterLink>
            <a class="settings-hub-row link" :href="guideUrl" target="_blank" rel="noopener noreferrer">
              <span class="settings-hub-row-icon"><BookOpen :size="18" /></span>
              <span class="settings-hub-row-copy"><strong>{{ t('Configuration guide', '配置手册') }}</strong><small>{{ t('Models, speech, importing, backups and troubleshooting', '模型、语音、导入、备份与常见问题') }}</small></span>
              <ExternalLink class="settings-hub-chevron" :size="16" aria-hidden="true" />
            </a>
            <a class="settings-hub-row link" :href="COMMUNITY_LINKS.issues" target="_blank" rel="noopener noreferrer">
              <span class="settings-hub-row-icon"><NotebookText :size="18" /></span>
              <span class="settings-hub-row-copy"><strong>{{ t('Send feedback', '问题反馈') }}</strong><small>{{ t('Report issues on GitHub', '在 GitHub 提交问题反馈') }}</small></span>
              <ExternalLink class="settings-hub-chevron" :size="16" aria-hidden="true" />
            </a>
          </div>
        </section>
      </div>
    </div>

    <div class="settings-hub-brand" aria-hidden="true"><Database :size="15" />{{ t('Study data stays on this device. Back it up any time in Backup & restore.', '学习数据保存在本机，可随时在「备份与恢复」中备份') }}</div>
  </div>
</template>
