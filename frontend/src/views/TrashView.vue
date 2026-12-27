<script setup lang="ts">
import { confirmDialog } from '../platform/dialogs'
import { RotateCcw, Trash2 } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import SettingsSubpageHeader from '../components/SettingsSubpageHeader.vue'
import { del, get, post } from '../api'
import { displayBankName, displayPaperTitle } from '../services/displayLabels'
import { useUiLanguage } from '../services/uiLanguage'

const { t, uiLanguage } = useUiLanguage()
const items = ref<any[]>([])
const error = ref('')

async function load() {
  try { items.value = await get('/trash') } catch (cause) { error.value = String(cause) }
}

function typeLabel(type: string) {
  return ({
    profile: t('Question-bank profile', '题库配置'),
    paper: t('Paper', '试卷'),
    import_job: t('Import draft', '导入草稿'),
    wrong_archive: t('Mistake & analysis record', '错题与分析记录'),
  } as Record<string, string>)[type] || type
}

function resourceName(item: any) {
  if (item.resource_type === 'paper') return displayPaperTitle(item.resource_name)
  if (item.resource_type === 'profile') return displayBankName(item.resource_name)
  return item.resource_name
}

function profileName(item: any) {
  return item.profile_name ? displayBankName(item.profile_name) : t('Deleted profile', '已删除配置')
}

function purgeText(value: string) {
  const date = new Date(String(value).replace(' ', 'T') + 'Z')
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString(uiLanguage.value === 'zh' ? 'zh-CN' : 'en-US')
}

async function restore(item: any) {
  try {
    await post(`/trash/${item.id}/restore`, {})
    await load()
  } catch (cause) { error.value = String(cause) }
}

async function purge(item: any) {
  if (!await confirmDialog({ title:t('Delete permanently?','永久删除'), message:t(`Permanently delete “${resourceName(item)}”? This cannot be undone.`, `永久删除“${resourceName(item)}”？此操作无法恢复。`), confirmLabel:t('Delete forever','永久删除'), danger:true })) return
  try {
    await del(`/trash/${item.id}`)
    await load()
  } catch (cause) { error.value = String(cause) }
}

onMounted(load)
</script>

<template>
  <div class="page trash-page">
    <SettingsSubpageHeader
      :icon="Trash2"
      :title="t('Trash', '回收站')"
      :subtitle="t('Deleted items stay here for seven days. Restore them or delete them early.', '删除的题库配置、试卷和导入草稿会在这里保留七天，可恢复或提前永久删除。')"
    />
    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="items.length" class="trash-list">
      <article v-for="item in items" :key="item.id" class="card trash-row">
        <div class="trash-meta">
          <span class="pill">{{ typeLabel(item.resource_type) }}</span>
          <strong>{{ resourceName(item) }}</strong>
          <small>{{ t(`Original profile: ${profileName(item)} · purges after ${purgeText(item.purge_after)}`, `原配置：${profileName(item)} · 将在 ${purgeText(item.purge_after)} 后清理`) }}</small>
        </div>
        <div class="trash-actions">
          <button class="button secondary compact" type="button" @click="restore(item)"><RotateCcw :size="15" />{{ t('Restore', '恢复') }}</button>
          <button class="button ghost danger compact" type="button" @click="purge(item)"><Trash2 :size="15" />{{ t('Delete forever', '永久删除') }}</button>
        </div>
      </article>
    </div>
    <div v-else class="card empty trash-empty">
      <span class="trash-empty-icon" aria-hidden="true"><Trash2 :size="22" /></span>
      <strong>{{ t('Trash is empty', '回收站是空的') }}</strong>
      <p>{{ t('Deleted question-bank profiles, papers and import drafts stay here for seven days before they are removed.', '删除的题库配置、试卷和导入草稿会在这里保留七天，之后自动清理。') }}</p>
    </div>
  </div>
</template>
