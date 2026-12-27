<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  CheckCircle2,
  Clock3,
  DatabaseBackup,
  Download,
  KeyRound,
  Plus,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Upload,
} from 'lucide-vue-next'
import SettingsSubpageHeader from '../components/SettingsSubpageHeader.vue'
import { confirmDialog } from '../platform/dialogs'
import { api, get, post } from '../api'
import { apiErrorText } from '../services/apiErrorText'
import { useUiLanguage } from '../services/uiLanguage'

type Snapshot = {
  name: string
  kind: string
  size: number
  created_at: string
  scope: string
  includes_api_keys: boolean
  app_version: string
  database_bytes: number
  asset_files: number
}

type Overview = {
  database_path: string
  data_bytes: number
  asset_files: number
  counts: { papers: number; units: number; questions: number; vocabulary: number; subjective: number; conversations: number; ai_profiles: number }
  snapshots: Snapshot[]
  latest_snapshot_at: string | null
  lan_pairing_reset_on_restore: boolean
}

const { t, uiLanguage } = useUiLanguage()
const overview = ref<Overview | null>(null)
const loading = ref(true)
const busy = ref('')
const error = ref('')
const notice = ref('')
const restoreResult = ref<any>(null)
const restoreInput = ref<HTMLInputElement | null>(null)

const snapshots = computed(() => overview.value?.snapshots || [])

function formatBytes(bytes: number) {
  const value = Number(bytes || 0)
  if (value >= 1024 * 1024 * 1024) return `${(value / 1024 / 1024 / 1024).toFixed(2)} GiB`
  if (value >= 1024 * 1024) return `${(value / 1024 / 1024).toFixed(1)} MiB`
  if (value >= 1024) return `${Math.max(1, Math.round(value / 1024))} KiB`
  return `${value} B`
}

function formatDate(value: string | null) {
  if (!value) return t('Never', '暂无')
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(uiLanguage.value === 'zh' ? 'zh-CN' : 'en-US', {
    year: 'numeric', month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit',
  }).format(date)
}

function kindLabel(kind: string) {
  if (kind === 'auto') return t('Auto', '自动')
  if (kind === 'manual') return t('Manual', '手动')
  if (kind === 'pre-restore') return t('Pre-restore', '恢复前')
  if (kind === 'pre-import') return t('Pre-import', '更新前')
  return t('Snapshot', '快照')
}

function triggerDownload(url: string) {
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.rel = 'noopener'
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
}

async function load() {
  loading.value = true
  try {
    overview.value = await get<Overview>('/backup/overview')
    error.value = ''
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    loading.value = false
  }
}

function downloadFull() {
  notice.value = ''
  error.value = ''
  triggerDownload('/api/backup/download?include_keys=1')
}

function downloadWithoutKeys() {
  notice.value = ''
  error.value = ''
  triggerDownload('/api/backup/download?include_keys=0')
}

async function createSnapshot() {
  if (busy.value) return
  busy.value = 'create'
  error.value = ''
  notice.value = ''
  try {
    const created = await post<Snapshot>('/backup/snapshots?include_keys=1', {})
    notice.value = t(`Created snapshot ${created.name}`, `已创建快照 ${created.name}`)
    await load()
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    busy.value = ''
  }
}

function downloadSnapshot(snapshot: Snapshot) {
  triggerDownload(`/api/backup/snapshots/${encodeURIComponent(snapshot.name)}/download`)
}

function restoreWarnings(result: any) {
  const warnings: string[] = []
  for (const code of result?.warnings || []) {
    if (code === 'keys_not_restorable') warnings.push(t('API keys could not be decrypted on this Windows account. Add them again in Models & API.', 'API Key 无法在当前 Windows 帐户解密，请到「模型与 API」重新添加。'))
    else if (code === 'keys_missing_from_backup') warnings.push(t('The backup declared API keys but did not contain the key file.', '备份声明包含 API Key，但未找到密钥文件。'))
    else if (code === 'api_keys_excluded') warnings.push(t('This backup did not include API keys.', '此备份不包含 API Key。'))
    else warnings.push(String(code))
  }
  if (result?.lan_pairing_reset) warnings.push(t('LAN pairing was reset. Pair devices again if you use phone sync.', '局域网配对已重置，如需手机同步请重新配对。'))
  return warnings
}

function applyRestoreResult(result: any) {
  restoreResult.value = result
  const count = result?.counts || {}
  notice.value = t(
    `Restored ${count.papers || 0} papers and ${count.questions || 0} questions. Reload the app to continue.`,
    `已恢复 ${count.papers || 0} 套试卷与 ${count.questions || 0} 道题，请刷新应用后继续使用。`,
  )
}

async function restoreSnapshot(snapshot: Snapshot) {
  if (busy.value) return
  const confirmed = await confirmDialog({
    title: t('Restore this snapshot?', '恢复此快照？'),
    message: [
      t(`This replaces all current study data with snapshot ${snapshot.name}.`, `将用快照 ${snapshot.name} 替换当前全部学习数据。`),
      t('A pre-restore safety snapshot is created first. LAN pairing is reset and you must reload the app.', '系统会先自动创建恢复前安全快照；局域网配对会重置，恢复后需要刷新应用。'),
    ],
    confirmLabel: t('Restore snapshot', '恢复快照'),
    cancelLabel: t('Cancel', '取消'),
    danger: true,
  })
  if (!confirmed) return
  busy.value = 'restore'
  error.value = ''
  notice.value = ''
  try {
    const result = await post<any>(`/backup/snapshots/${encodeURIComponent(snapshot.name)}/restore`, {})
    applyRestoreResult(result)
    await load()
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    busy.value = ''
  }
}

function chooseRestoreFile() {
  if (busy.value) return
  restoreInput.value?.click()
}

async function restoreUpload(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  const confirmed = await confirmDialog({
    title: t('Restore from this backup?', '从此备份恢复？'),
    message: [
      t(`File: ${file.name} (${formatBytes(file.size)})`, `文件：${file.name}（${formatBytes(file.size)}）`),
      t('This replaces all current study data. A pre-restore safety snapshot is created first, LAN pairing is reset and the app must reload afterwards.', '将替换当前全部学习数据。系统会先创建恢复前安全快照；局域网配对会重置，恢复后需要刷新应用。'),
    ],
    confirmLabel: t('Restore backup', '恢复备份'),
    cancelLabel: t('Cancel', '取消'),
    danger: true,
  })
  if (!confirmed) return
  busy.value = 'restore'
  error.value = ''
  notice.value = ''
  try {
    const form = new FormData()
    form.append('file', file)
    const result = await api<any>('/backup/restore', { method: 'POST', body: form })
    applyRestoreResult(result)
    await load()
  } catch (cause) {
    error.value = apiErrorText(cause)
  } finally {
    busy.value = ''
  }
}

function reloadApp() {
  window.location.reload()
}

onMounted(load)
</script>

<template>
  <div class="page backup-page">
    <SettingsSubpageHeader
      :icon="DatabaseBackup"
      :title="t('Backup & restore', '备份与恢复')"
      :subtitle="t('Export a complete private backup, create local snapshots, or restore study data from a backup file.', '导出完整私人备份、创建本地快照，或从备份文件恢复学习数据。')"
    >
      <template #actions>
        <button class="button secondary" type="button" :disabled="Boolean(busy) || loading" @click="createSnapshot">
          <RefreshCw :size="16" :class="{ spinning: busy === 'create' }" />{{ busy === 'create' ? t('Creating…', '创建中…') : t('Create snapshot', '创建快照') }}
        </button>
      </template>
    </SettingsSubpageHeader>

    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="notice" class="settings-success" role="status"><CheckCircle2 :size="17" />{{ notice }}</div>

    <section v-if="restoreResult" class="card backup-restore-result" role="status">
      <div class="backup-restore-heading">
        <span class="backup-restore-icon"><CheckCircle2 :size="21" /></span>
        <div>
          <h2>{{ t('Restore complete', '恢复完成') }}</h2>
          <p>{{ t('The database and media were replaced. Reload the app so every page reads the restored data.', '数据库与媒体文件已替换，请刷新应用让所有页面读取恢复后的数据。') }}</p>
        </div>
        <button class="button" type="button" @click="reloadApp"><RefreshCw :size="16" />{{ t('Reload app', '刷新应用') }}</button>
      </div>
      <div v-if="restoreResult.safety_backup" class="backup-note">
        <Clock3 :size="15" />
        <span>{{ t(`Safety snapshot saved as ${restoreResult.safety_backup}`, `恢复前安全快照已保存为 ${restoreResult.safety_backup}`) }}</span>
      </div>
      <div v-if="restoreWarnings(restoreResult).length" class="backup-feedback warning">
        <strong>{{ t('Notes', '说明') }}</strong>
        <ul><li v-for="line in restoreWarnings(restoreResult)" :key="line">{{ line }}</li></ul>
      </div>
    </section>

    <div class="backup-grid">
      <section class="card backup-card">
        <header class="backup-card-head">
          <span class="backup-card-icon"><Download :size="20" /></span>
          <div>
            <h2>{{ t('Export a backup', '导出备份') }}</h2>
            <p>{{ t('A backup contains papers, progress, mistakes, vocabulary, writing, chats and media in one zip file.', '备份会将试卷、练习记录、错题本、单词本、写作、对话和媒体文件打包为一个 zip。') }}</p>
          </div>
        </header>
        <div class="backup-stats">
          <div><small>{{ t('Study data', '学习数据') }}</small><strong>{{ formatBytes(overview?.data_bytes || 0) }}</strong></div>
          <div><small>{{ t('Papers', '试卷') }}</small><strong>{{ overview?.counts.papers ?? '—' }}</strong></div>
          <div><small>{{ t('Questions', '题目') }}</small><strong>{{ overview?.counts.questions ?? '—' }}</strong></div>
          <div><small>{{ t('Words', '单词') }}</small><strong>{{ overview?.counts.vocabulary ?? '—' }}</strong></div>
        </div>
        <div class="backup-export-row">
          <div class="backup-export-copy">
            <strong><KeyRound :size="15" />{{ t('Full backup', '完整备份') }}</strong>
            <p>{{ t('Includes the Windows DPAPI-protected API-key file. Keep it private; it can only be decrypted by the same Windows account.', '包含 Windows DPAPI 加密的 API Key 文件。请妥善保管，仅同一 Windows 帐户可解密。') }}</p>
            <button class="button" type="button" :disabled="Boolean(busy)" @click="downloadFull"><Download :size="16" />{{ t('Download full backup', '下载完整备份') }}</button>
          </div>
          <div class="backup-export-copy">
            <strong><ShieldCheck :size="15" />{{ t('Without API keys', '不含 API Key') }}</strong>
            <p>{{ t('Strips API keys and device-local LAN pairing. Better for moving or sharing study data safely.', '移除 API Key 与本机局域网配对信息，适合安全迁移或分享学习数据。') }}</p>
            <button class="button secondary" type="button" :disabled="Boolean(busy)" @click="downloadWithoutKeys"><ShieldCheck :size="16" />{{ t('Download without keys', '下载不含密钥备份') }}</button>
          </div>
        </div>
      </section>

      <section class="card backup-card">
        <header class="backup-card-head">
          <span class="backup-card-icon"><Upload :size="20" /></span>
          <div>
            <h2>{{ t('Restore from a file', '从文件恢复') }}</h2>
            <p>{{ t('Choose a zip exported by English One-Stop. The archive is validated and checksum-checked before anything changes.', '选择由英语一站式导出的备份 zip。恢复前会先校验格式、数据库完整性与文件校验和。') }}</p>
          </div>
        </header>
        <div class="backup-note">
          <ShieldCheck :size="15" />
          <span>{{ t('A safety snapshot of current data is created first. LAN pairing resets and API keys may need to be re-entered on another Windows account.', '恢复前会自动保存当前数据的安全快照；局域网配对会重置；跨 Windows 帐户恢复时 API Key 可能需要重新填写。') }}</span>
        </div>
        <ul class="backup-restore-points">
          <li>{{ t('Study data: papers, practice history, mistakes, vocabulary, writing and chats', '学习数据：试卷、练习记录、错题本、单词本、写作与对话') }}</li>
          <li>{{ t('Media: question-bank assets, writing images and original uploads', '媒体文件：题库资源、写作配图与原始上传文件') }}</li>
          <li>{{ t('API keys only when the backup includes them and this Windows account can decrypt them', 'API Key：仅在备份包含且当前 Windows 帐户可解密时恢复') }}</li>
        </ul>
        <div class="backup-restore-actions">
          <input ref="restoreInput" class="sr-only" type="file" accept=".zip,application/zip" @change="restoreUpload">
          <button class="button" type="button" :disabled="Boolean(busy)" @click="chooseRestoreFile"><Upload :size="16" />{{ busy === 'restore' ? t('Restoring…', '正在恢复…') : t('Choose backup file…', '选择备份文件…') }}</button>
          <span>{{ t('Restore replaces all current study data after confirmation.', '确认后会替换当前全部学习数据。') }}</span>
        </div>
      </section>
    </div>

    <section class="backup-snapshots" aria-labelledby="backup-snapshots-title">
      <header class="backup-list-head">
        <div>
          <h2 id="backup-snapshots-title">{{ t('Local snapshots', '本地快照') }}</h2>
          <p>{{ t('Automatic snapshots are created at most once a day. Keep up to 7 auto, 10 manual, 5 pre-restore and 5 pre-import snapshots.', '自动快照每天最多创建一次；最多保留 7 份自动、10 份手动、5 份恢复前和 5 份试卷更新前快照。') }}</p>
        </div>
        <span class="count-pill">{{ t(`${snapshots.length} saved`, `已保存 ${snapshots.length} 份`) }}</span>
      </header>
      <div v-if="snapshots.length" class="card snapshot-list">
        <article v-for="snapshot in snapshots" :key="snapshot.name" class="snapshot-row">
          <span class="snapshot-kind" :class="`kind-${snapshot.kind}`">{{ kindLabel(snapshot.kind) }}</span>
          <div class="snapshot-copy">
            <strong>{{ snapshot.name }}</strong>
            <span>
              <span><Clock3 :size="13" />{{ formatDate(snapshot.created_at) }}</span>
              <span>{{ formatBytes(snapshot.size) }}</span>
              <span :class="{ 'snapshot-sensitive': snapshot.includes_api_keys }"><KeyRound :size="13" />{{ snapshot.includes_api_keys ? t('Includes API keys', '包含 API Key') : t('No API keys', '不含密钥') }}</span>
            </span>
          </div>
          <div class="snapshot-actions">
            <button class="button secondary compact" type="button" :disabled="Boolean(busy)" @click="downloadSnapshot(snapshot)"><Download :size="15" />{{ t('Download', '下载') }}</button>
            <button class="button secondary compact" type="button" :disabled="Boolean(busy)" @click="restoreSnapshot(snapshot)"><RotateCcw :size="15" />{{ t('Restore', '恢复') }}</button>
          </div>
        </article>
      </div>
      <div v-else class="card snapshot-empty">
        <span class="snapshot-empty-icon"><Clock3 :size="20" /></span>
        <div>
          <strong>{{ loading ? t('Loading snapshots…', '正在读取快照…') : t('No local snapshots yet', '还没有本地快照') }}</strong>
          <p>{{ t('Use “Create snapshot” above or wait for the next automatic snapshot.', '点击上方「创建快照」，或等待下一次自动快照。') }}</p>
        </div>
      </div>
    </section>
  </div>
</template>
