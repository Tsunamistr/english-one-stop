<script setup lang="ts">
import { BookOpen, ClipboardCopy, Download, ExternalLink, FileWarning, ShieldCheck, Trash2 } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import SettingsSubpageHeader from '../components/SettingsSubpageHeader.vue'
import { confirmDialog } from '../platform/dialogs'
import {
  clearDiagnosticEntries,
  copyText,
  downloadDiagnosticEntries,
  issueReportTemplate,
  listDiagnosticEntries,
  serializeDiagnosticPayload,
  type DiagnosticEntry,
} from '../platform/diagnostics'
import { useUiLanguage } from '../services/uiLanguage'
import { COMMUNITY_LINKS } from '../services/communityLinks'

const { t, uiLanguage } = useUiLanguage()
const feedbackUrl = COMMUNITY_LINKS.issues
const guideUrl = computed(() => `${COMMUNITY_LINKS.github}/blob/main/docs/user-guide${uiLanguage.value === 'zh' ? '' : '.en'}.md`)
const entries = ref<DiagnosticEntry[]>(listDiagnosticEntries())
const notice = ref('')
const error = ref('')

const moduleLabels: Record<string, [string, string]> = {
  startup: ['Startup', '启动'],
  library: ['Library', '题库'],
  practice: ['Practice', '练习'],
  import: ['Import', '导入'],
  settings: ['Models & settings', '模型与设置'],
  ai: ['AI features', 'AI 功能'],
  vocabulary: ['Vocabulary', '单词本'],
  update: ['App updates', '程序更新'],
}

function moduleLabel(module: string) {
  const pair = moduleLabels[module]
  return pair ? t(pair[0], pair[1]) : module
}

function countLabel(count: number) {
  return t(`${count} ${count === 1 ? 'entry' : 'entries'}`, `${count} 条`)
}

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString(uiLanguage.value === 'zh' ? 'zh-CN' : 'en-US')
}

async function copyTemplate() {
  try {
    await copyText(issueReportTemplate())
    notice.value = t('Problem report template copied. Add the reproduction steps and submit it yourself.', '问题报告模板已复制，请补充复现步骤后主动提交')
    error.value = ''
  } catch (cause) { error.value = t(`Could not copy the template: ${String(cause)}`, `复制模板失败：${String(cause)}`) }
}

async function copyDiagnostics() {
  try {
    if (!entries.value.length) return
    await copyText(serializeDiagnosticPayload(entries.value))
    notice.value = t(`Copied ${countLabel(entries.value.length)}`, `已复制 ${entries.value.length} 条脱敏诊断`)
    error.value = ''
  } catch (cause) { error.value = t(`Could not copy diagnostics: ${String(cause)}`, `复制诊断失败：${String(cause)}`) }
}

function downloadDiagnostics() {
  const count = downloadDiagnosticEntries()
  notice.value = count ? t(`Exported ${countLabel(count)}`, `已导出 ${count} 条脱敏诊断`) : t('No diagnostics to export yet', '暂无可导出的诊断')
}

async function clearDiagnostics() {
  if (!entries.value.length) return
  if (!await confirmDialog({ title:t('Clear local diagnostics?','清空本地诊断'), message:t('This removes all local diagnostics. It cannot be undone.', '确认清空全部本地诊断吗？清空后不可恢复。'), confirmLabel:t('Clear','清空'), danger:true })) return
  clearDiagnosticEntries()
  entries.value = []
  notice.value = t('Local diagnostics cleared', '本地诊断已清空')
}
</script>

<template>
  <div class="page help-page">
    <SettingsSubpageHeader
      :icon="BookOpen"
      :title="t('Help & feedback', '帮助与反馈')"
      :subtitle="t('Troubleshooting, reporting and local-only diagnostics.', '快速排查、问题反馈与本机诊断。')"
    >
      <template #actions>
        <a class="button secondary" :href="guideUrl" target="_blank" rel="noopener noreferrer"><BookOpen :size="16" />{{ t('User guide', '配置手册') }}</a>
        <a class="button" :href="feedbackUrl" target="_blank" rel="noopener noreferrer"><ExternalLink :size="16" />{{ t('Open feedback', '打开问题反馈') }}</a>
      </template>
    </SettingsSubpageHeader>
    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="notice" class="settings-success" role="status">{{ notice }}</div>

    <section class="help-grid">
      <article class="card help-card">
        <span class="help-card-icon" aria-hidden="true"><FileWarning :size="20" /></span>
        <h2>{{ t('Quick checks', '快速排查') }}</h2>
        <ul class="help-check-list">
          <li><strong>{{ t('Question bank', '题库') }}</strong><span>{{ t('Confirm the file format and that the source is trusted.', '先确认文件格式和内容来源可信。') }}</span></li>
          <li><strong>{{ t('AI features', '模型功能') }}</strong><span>{{ t('Check the API profile, model availability and account status.', '检查接口配置、模型可用性和账户状态。') }}</span></li>
          <li><strong>{{ t('A page issue', '页面异常') }}</strong><span>{{ t('Note the page, steps, expected result and actual result.', '记录所在功能、操作步骤、预期结果和实际结果。') }}</span></li>
        </ul>
      </article>
      <article class="card help-card">
        <span class="help-card-icon" aria-hidden="true"><ClipboardCopy :size="20" /></span>
        <h2>{{ t('Problem report', '问题报告') }}</h2>
        <p>{{ t('Only the app version is prefilled. Add the steps yourself and keep question-bank, answer or chat content out.', '模板仅自动填写应用版本，请自行补充步骤，且不要粘贴题库、答案或聊天正文。') }}</p>
        <div class="help-chip-row">
          <span>{{ t('Steps to reproduce', '复现步骤') }}</span>
          <span>{{ t('Expected vs actual', '预期与实际') }}</span>
          <span>{{ t('No private content', '不含隐私内容') }}</span>
        </div>
        <button class="button secondary" type="button" @click="copyTemplate"><ClipboardCopy :size="16" />{{ t('Copy report template', '复制问题报告模板') }}</button>
      </article>
    </section>

    <section class="card diagnostics-card">
      <header class="help-diagnostics-head">
        <div class="help-diagnostics-title">
          <span class="diagnostic-icon" aria-hidden="true"><FileWarning :size="19" /></span>
          <div>
            <h2>{{ t('Redacted diagnostics', '脱敏诊断') }}</h2>
            <p>{{ t('Up to 50 local entries. Each record keeps only the event, module, version, time, error category and a short symptom.', '最多 50 条本机记录，只保存事件、模块、版本、时间、错误类别和短症状。') }}</p>
          </div>
        </div>
        <strong class="count-pill">{{ countLabel(entries.length) }}</strong>
      </header>
      <div class="diagnostics-privacy">
        <div class="diagnostics-privacy-head">
          <strong>{{ t('Never recorded', '不会记录') }}</strong>
          <span class="local-only-badge"><ShieldCheck :size="13" />{{ t('Local only · no telemetry', '仅本机 · 无遥测') }}</span>
        </div>
        <ul class="privacy-list">
          <li>{{ t('API keys, tokens or URL parameters', 'API Key、令牌或 URL 参数') }}</li>
          <li>{{ t('Full paths, IP addresses or device IDs', '完整路径、IP 或设备标识') }}</li>
          <li>{{ t('Question-bank, answer, chat or study content', '题库、答案、聊天或学习记录内容') }}</li>
        </ul>
      </div>
      <div class="diagnostic-actions">
        <button class="button secondary" type="button" :disabled="!entries.length" @click="copyDiagnostics"><ClipboardCopy :size="16" />{{ t('Copy diagnostics', '复制诊断') }}</button>
        <button class="button" type="button" :disabled="!entries.length" @click="downloadDiagnostics"><Download :size="16" />{{ t('Export JSON', '导出 JSON') }}</button>
        <button class="button ghost" type="button" :disabled="!entries.length" @click="clearDiagnostics"><Trash2 :size="16" />{{ t('Clear', '清空') }}</button>
      </div>
      <div v-if="entries.length" class="diagnostic-list">
        <details v-for="item in entries" :key="`${item.createdAt}:${item.event}`">
          <summary>
            <span><strong>{{ moduleLabel(item.module) }}</strong><small>{{ formatDate(item.createdAt) }} · {{ item.event }}</small></span>
            <code>{{ item.errorCategory }}</code>
          </summary>
          <p>{{ item.symptom }}</p>
          <small>{{ t('App version', '应用版本') }} {{ item.appVersion }}</small>
        </details>
      </div>
      <div v-else class="diagnostic-empty">
        <span class="diagnostic-empty-icon" aria-hidden="true"><FileWarning :size="20" /></span>
        <div><strong>{{ t('No local diagnostics yet', '目前没有本地诊断记录') }}</strong><p>{{ t('When something goes wrong, a short redacted record is kept here on this device for troubleshooting.', '出现异常时，会在本机记录一条脱敏诊断供排查使用。') }}</p></div>
      </div>
    </section>
  </div>
</template>
