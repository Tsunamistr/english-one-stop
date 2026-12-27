<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { RefreshCw, Sparkles } from 'lucide-vue-next'
import { get, post } from '../api'
import { useUiLanguage } from '../services/uiLanguage'

const { t } = useUiLanguage()
const status = ref<any>(null)
const busy = ref(false)
const error = ref('')
const total = computed(() => ['ready','queued','inflight'].reduce((n,key) => n + Number(status.value?.[key] || 0),0))
const progress = computed(() => total.value ? Math.round(100 * (status.value?.ready || 0) / total.value) : 0)
const stateLabel = computed(() => !status.value ? t('Loading', '读取中') : status.value.paused ? t('Paused', '已暂停') : status.value.waiting_configuration ? t('Waiting for model', '等待配置') : status.value.inflight ? t('Backfilling', '补缺中') : status.value.queued ? t('Queued', '等待补缺') : t('Up to date', '已完成'))
let refreshing = false
let disposed = false
async function refresh() {
  if (refreshing || busy.value || disposed) return
  refreshing = true
  try { const next = await get('/vocabulary/enrichment-status'); if (!disposed && !busy.value) { status.value = next; error.value = '' } }
  catch { error.value = t('Could not read backfill status. Please try again.', '无法读取补缺状态，请重试') }
  finally { refreshing = false }
}
async function act(action: string) {
  if (busy.value) return
  busy.value = true
  try { status.value = await post('/vocabulary/enrichment-runs', { action }); error.value = '' }
  catch { error.value = t('Backfill action failed. Please try again.', '补缺操作失败，请重试') }
  finally { busy.value = false }
}
let poll: ReturnType<typeof setInterval> | undefined
onMounted(() => { void refresh(); poll = setInterval(() => { if (!busy.value) void refresh() }, 3000) })
onBeforeUnmount(() => { disposed = true; clearInterval(poll) })
</script>

<template>
  <section class="settings-hub-group vocabulary-maintenance">
    <h2 class="settings-hub-group-title">{{ t('Entry maintenance', '词条维护') }}</h2>
    <div class="card maintenance-card">
      <header class="maintenance-heading">
        <span class="maintenance-icon" aria-hidden="true"><Sparkles :size="18" /></span>
        <div class="maintenance-copy">
          <strong>{{ t('Backfill older entries', '历史词条补缺') }}</strong>
          <p>{{ t('Fill in missing word forms and example sentences for older entries. Manual meanings and notes are kept. Starting a run calls your configured model.', '补全历史词条的词形和例句；手动编辑的释义与笔记会保留。开始后会调用已配置的模型。') }}</p>
        </div>
        <span class="maintenance-state" :class="{ paused: status?.paused, waiting: status?.waiting_configuration }">{{ stateLabel }}</span>
      </header>
      <div v-if="status" class="maintenance-stats">
        <span><strong>{{ status.ready || 0 }}</strong>{{ t('completed', '已完成') }}</span>
        <span><strong>{{ (status.queued || 0) + (status.inflight || 0) }}</strong>{{ t('pending', '待补') }}</span>
        <span :class="{ 'has-failures': status.failed }"><strong>{{ status.failed || 0 }}</strong>{{ t('failed', '失败') }}</span>
      </div>
      <div class="maintenance-progress">
        <progress :value="progress" max="100" :aria-label="t('Entry backfill progress', '词条补缺进度')" />
        <span>{{ progress }}%</span>
      </div>
      <p v-if="status?.waiting_configuration" class="maintenance-note">{{ t('Waiting for a default model to be configured.', '等待配置默认模型。') }}</p>
      <div class="maintenance-actions">
        <button class="button" :disabled="busy || !status" @click="act('start')">{{ t('Scan & backfill', '扫描并补缺') }}</button>
        <button class="button secondary" :disabled="busy || !status" @click="act(status.paused ? 'resume' : 'pause')">{{ status?.paused ? t('Resume', '继续补缺') : t('Pause', '暂停补缺') }}</button>
        <button class="button secondary" :disabled="busy || !status?.failed" @click="act('retry')">{{ t('Retry failed', '重试失败词条') }}</button>
        <RouterLink class="button secondary" to="/settings/model">{{ t('Check model settings', '检查模型配置') }}</RouterLink>
      </div>
      <p v-if="status?.failed" class="maintenance-error" role="alert">{{ t(`${status.failed} entries failed to backfill. Retry failed entries or check the model settings.`, `${status.failed} 个词条补缺失败，可重试失败词条或检查模型配置。`) }}</p>
      <p v-if="error" class="maintenance-error" role="alert">{{ error }} <button class="button ghost compact" type="button" @click="refresh"><RefreshCw :size="14" />{{ t('Retry', '重试') }}</button></p>
    </div>
  </section>
</template>
