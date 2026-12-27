<script setup lang="ts">
import { ClipboardCopy, Download, FileWarning, ShieldCheck, Trash2 } from 'lucide-vue-next'
import { ref } from 'vue'
import SettingsSubpageHeader from '../components/SettingsSubpageHeader.vue'
import { confirmDialog } from '../platform/dialogs'
import {
  clearDiagnosticEntries,
  copyText,
  downloadDiagnosticEntries,
  listDiagnosticEntries,
  serializeDiagnosticPayload,
  type DiagnosticEntry,
} from '../platform/diagnostics'
import { useUiLanguage } from '../services/uiLanguage'

const { t, uiLanguage } = useUiLanguage()
const diagnostics = ref<DiagnosticEntry[]>(listDiagnosticEntries())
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

async function copyDiagnostics() {
  if (!diagnostics.value.length) return
  try {
    await copyText(serializeDiagnosticPayload(diagnostics.value))
    notice.value = t(`Copied ${countLabel(diagnostics.value.length)}`, `已复制 ${diagnostics.value.length} 条脱敏诊断`)
    error.value = ''
  } catch (cause) {
    error.value = t(`Could not copy diagnostics: ${String(cause)}`, `复制诊断失败：${String(cause)}`)
  }
}

function exportDiagnostics() {
  const count = downloadDiagnosticEntries()
  notice.value = count ? t(`Exported ${countLabel(count)}`, `已导出 ${count} 条脱敏诊断`) : t('No diagnostics to export yet', '暂无可导出的诊断')
}

async function clearDiagnostics() {
  if (!diagnostics.value.length) return
  if (!await confirmDialog({ title:t('Clear local diagnostics?','清空本地诊断'), message:t('This removes all local diagnostics. It cannot be undone.', '确认清空全部本地诊断吗？清空后不可恢复。'), confirmLabel:t('Clear','清空'), danger:true })) return
  clearDiagnosticEntries()
  diagnostics.value = []
  notice.value = t('Local diagnostics cleared', '本地诊断已清空')
}
</script>

<template>
  <div class="page updates-page diagnostics-page">
    <SettingsSubpageHeader
      :icon="FileWarning"
      :title="t('Diagnostics', '诊断日志')"
      :subtitle="t('Review and export local redacted diagnostics for troubleshooting.', '查看并导出本机脱敏诊断记录，用于排查问题。')"
    />

    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="notice" class="settings-success" role="status">{{ notice }}</div>

    <section class="card update-diagnostics">
      <header class="diagnostics-head">
        <div class="diagnostics-title">
          <span class="diagnostic-icon" aria-hidden="true"><FileWarning :size="20" /></span>
          <div>
            <h2>{{ t('Local diagnostics', '本地脱敏诊断') }}</h2>
            <p>{{ t('Up to 50 entries. Each record contains only the event, module, app version, time, error category and a short symptom.', '最多 50 条，只含事件、模块、应用版本、时间、错误类别和短症状。') }}</p>
          </div>
        </div>
        <strong class="count-pill">{{ countLabel(diagnostics.length) }}</strong>
      </header>
      <div class="update-actions">
        <button class="button secondary" type="button" :disabled="!diagnostics.length" @click="copyDiagnostics"><ClipboardCopy :size="16" />{{ t('Copy diagnostics', '复制诊断') }}</button>
        <button class="button" type="button" :disabled="!diagnostics.length" @click="exportDiagnostics"><Download :size="16" />{{ t('Export JSON', '导出 JSON') }}</button>
        <button class="button ghost" type="button" :disabled="!diagnostics.length" @click="clearDiagnostics"><Trash2 :size="16" />{{ t('Clear', '清空') }}</button>
      </div>
      <div v-if="diagnostics.length" class="diagnostic-list">
        <details v-for="item in diagnostics" :key="`${item.createdAt}:${item.event}`">
          <summary>
            <span><strong>{{ moduleLabel(item.module) }}</strong><small>{{ formatDate(item.createdAt) }} · {{ item.event }}</small></span>
            <code>{{ item.errorCategory }}</code>
          </summary>
          <p>{{ item.symptom }}</p>
          <small>{{ t('App version', '应用版本') }} {{ item.appVersion }}</small>
        </details>
      </div>
      <div v-else class="diagnostic-empty">
        <span class="diagnostic-empty-icon" aria-hidden="true"><ShieldCheck :size="20" /></span>
        <div><strong>{{ t('No local diagnostics yet', '暂无本地脱敏诊断') }}</strong><p>{{ t('Errors and warnings will appear here for troubleshooting. Nothing is uploaded automatically.', '出现错误或异常时会记录在这里，所有内容只保存在本机，不会自动上传。') }}</p></div>
      </div>
    </section>
  </div>
</template>
