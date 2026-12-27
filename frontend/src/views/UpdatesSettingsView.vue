<script setup lang="ts">
import CommunityLinks from '../components/CommunityLinks.vue'
import RemoteQuestionBanksPanel from '../components/RemoteQuestionBanksPanel.vue'
import SettingsSubpageHeader from '../components/SettingsSubpageHeader.vue'
import { Download, FolderOpen, PackageCheck, RefreshCw, ShieldCheck } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { confirmDialog } from '../platform/dialogs'
import { useUiLanguage } from '../services/uiLanguage'
import { get, post } from '../api'

type UpdateStatus = {
  currentVersion: string
  currentVersionCode: number
  source: string
  manifestUrl: string
}

type UpdateCheck = {
  available: boolean
  currentVersion: string
  currentVersionCode: number
  latest: {
    versionName: string
    versionCode: number
    packageSize: number
    packageType: string
    releaseNotes: string
  }
}

type DownloadReceipt = {
  fileName: string
  versionName: string
  versionCode: number
  packageType: string
  packageSize: number
  packageSha256: string
  verifiedAt: string
}

const { t } = useUiLanguage()
const status = ref<UpdateStatus | null>(null)

const checked = ref<UpdateCheck | null>(null)
const downloaded = ref<DownloadReceipt | null>(null)
const busy = ref('')
const notice = ref('')
const error = ref('')

function formatBytes(bytes: number) {
  return bytes >= 1024 * 1024
    ? `${(bytes / 1024 / 1024).toFixed(1)} MiB`
    : `${Math.ceil(bytes / 1024)} KiB`
}

async function loadStatus() {
  try {
    status.value = await get<UpdateStatus>('/updates/status')
  } catch (cause) {
    error.value = String(cause)
  }
}

async function checkUpdate() {
  busy.value = 'check'
  error.value = ''
  notice.value = ''
  downloaded.value = null
  try {
    checked.value = await post<UpdateCheck>('/updates/check')
    notice.value = checked.value.available ? t('An update is available', '检测到可用更新') : t('You are on the latest version', '当前已经是最新版本')
  } catch (cause) {
    error.value = String(cause)
  } finally {
    busy.value = ''
  }
}

async function downloadUpdate() {
  busy.value = 'download'
  error.value = ''
  notice.value = ''
  try {
    downloaded.value = await post<DownloadReceipt>('/updates/download')
    notice.value = t('Update downloaded and verified with size and SHA-256 checks.', '更新包已下载，并通过大小与 SHA-256 校验')
  } catch (cause) {
    error.value = String(cause)
  } finally {
    busy.value = ''
  }
}

async function openUpdate() {
  if (!downloaded.value || !await confirmDialog({ title:t('Open verified installer?','打开已校验安装包'), message:t('This opens the verified installer. The app may need to close during installation. Continue?', '将打开已校验的安装包。安装过程中程序可能需要关闭，是否继续？'), confirmLabel:t('Open','打开') })) return
  busy.value = 'open'
  error.value = ''
  try {
    await post('/updates/open', { file_name: downloaded.value.fileName })
    notice.value = t('Handed the update package to Windows. Follow the prompts to finish.', '已交给 Windows 打开更新包，请按系统提示继续')
  } catch (cause) {
    error.value = String(cause)
  } finally {
    busy.value = ''
  }
}

onMounted(loadStatus)
</script>

<template>
  <div class="page updates-page">
    <SettingsSubpageHeader
      :icon="Download"
      :title="t('Updates & remote banks', '更新与远程题库')"
      :subtitle="t('Keep the app up to date and browse shared question-bank packages.', '保持程序更新，并浏览可下载的共享题库包。')"
    >
      <template #actions>
        <span v-if="status" class="version-pill"><span>{{ t('Version', '当前') }}</span><strong>{{ status.currentVersion }}</strong><em>({{ status.currentVersionCode }})</em></span>
        <CommunityLinks />
      </template>
    </SettingsSubpageHeader>

    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="notice" class="settings-success" role="status"><PackageCheck :size="17" />{{ notice }}</div>

    <section id="question-banks" class="card update-source-card" aria-labelledby="remote-banks-title">
      <header class="update-section-heading">
        <span class="update-icon" aria-hidden="true"><PackageCheck :size="20" /></span>
        <div><h2 id="remote-banks-title">{{ t('Remote question-bank catalog', '远程题库目录') }}</h2><p>{{ t('Browse trusted ESQ packages, then create import drafts for the ones you choose.', '浏览可信的 ESQ 题库包，为选中的题库建立导入草稿。') }}</p></div>
      </header>
      <RemoteQuestionBanksPanel embedded />
    </section>

    <section class="card update-card" data-update-section="update">
      <header class="update-section-heading">
        <span class="update-icon" aria-hidden="true"><Download :size="20" /></span>
        <div><h2>{{ t('App updates', '程序更新') }}</h2><p>{{ t('Check the official update manifest for a newer signed package.', '从官方更新地址检查并下载经过校验的新版本安装包。') }}</p></div>
      </header>
      <div class="official-update-source">
        <span>{{ t('Update manifest', '版本更新地址') }}</span>
        <a :href="status?.manifestUrl" target="_blank" rel="noopener noreferrer">{{ status?.manifestUrl || t('Loading…', '读取中…') }}</a>
      </div>
      <div class="update-actions">
        <button class="button secondary" type="button" :disabled="Boolean(busy)" @click="checkUpdate">
          <RefreshCw :size="16" :class="{ spinning: busy === 'check' }" />{{ busy === 'check' ? t('Checking…', '检查中…') : t('Check for updates', '检查更新') }}
        </button>
        <button v-if="checked?.available" class="button" type="button" :disabled="Boolean(busy)" @click="downloadUpdate">
          <Download :size="16" />{{ busy === 'download' ? t('Downloading & verifying…', '下载并校验中…') : t('Download & verify', '下载并校验') }}
        </button>
        <button v-if="downloaded" class="button" type="button" :disabled="Boolean(busy)" @click="openUpdate">
          <FolderOpen :size="16" />{{ busy === 'open' ? t('Opening…', '正在打开…') : t('Open installer', '打开安装包') }}
        </button>
      </div>
      <div v-if="checked" class="update-result" :class="{ available: checked.available }">
        <div class="update-result-head">
          <strong>{{ checked.available ? t(`Update available · ${checked.latest.versionName}`, `可更新至 ${checked.latest.versionName}`) : t('You are on the latest version', '已是最新版本') }}</strong>
          <span>{{ checked.latest.packageType.toUpperCase() }} · {{ formatBytes(checked.latest.packageSize) }}</span>
        </div>
        <p v-if="checked.latest.releaseNotes">{{ checked.latest.releaseNotes }}</p>
      </div>
      <div v-if="downloaded" class="verified-receipt">
        <ShieldCheck :size="18" /><span>{{ t(`Verified ${downloaded.fileName} · SHA-256 ${downloaded.packageSha256.slice(0, 12)}…`, `已验证 ${downloaded.fileName} · SHA-256 ${downloaded.packageSha256.slice(0, 12)}…`) }}</span>
      </div>
    </section>
  </div>
</template>
