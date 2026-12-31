<script setup lang="ts">
import FeedbackButton from '../components/FeedbackButton.vue'
import SettingsSubpageHeader from '../components/SettingsSubpageHeader.vue'
import { focusSheet } from '../services/sheetFocus'
import NamedModelKeys from '../components/NamedModelKeys.vue'
import { displayProfileName } from '../services/displayLabels'
import { useUiLanguage } from '../services/uiLanguage'
import { saveModelVisibility, retryModelVisibility, visibilitySaveStates, intendedModelVisibility } from '../services/profileDrafts'
import '../desktop-settings.css'
import { preferDefaultProfile, profileDrafts, profileSaveStates, saveProfileDraft, flushProfileDraft, forgetProfileDraft, profileHasDraft, serializeProfileOperation } from '../services/profileDrafts'
import OptionSheet, { type OptionSheetItem } from '../components/OptionSheet.vue'
import {
  BookOpen,
  Check,
  ChevronDown,
  ChevronUp,
  CirclePlus,
  Eye,
  EyeOff,
  ExternalLink,
  LoaderCircle,
  MoreHorizontal,
  RefreshCw,
  Save,
  Server,
  Settings2,
  PlugZap,
  Trash2,
  X,
} from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { del, get, post } from '../api'
import { confirmDialog } from '../platform/dialogs'
import { pushOverlayHistory } from '../platform/overlay-history'
import {
  SELECTABLE_ADAPTERS,
  adapterFor,
  normalizeAdapterId,
  type AdapterId,
} from '../services/aiAdapters'

type AiModel = {
  model_id: string
  display_name: string
  owned_by: string
  provider: string
  is_visible: boolean
  is_available: boolean
}

type AiProfile = {
  id: number
  name: string
  adapter: AdapterId
  base_url: string
  api_key?: string
  has_api_key: boolean
  enabled: boolean
  is_default: boolean
  default_model: string
  temperature: number
  max_tokens: number
  reasoning_effort: '' | 'low' | 'medium' | 'high'
  system_prompt: string
  models: AiModel[]
}

const { t } = useUiLanguage()
const profiles = ref<AiProfile[]>([])
const landscape = ref(true)
const adapters = SELECTABLE_ADAPTERS
const expandedProfileId = ref<number | null>(null)
const busy = reactive<Record<string, boolean>>({})
const notices = reactive<Record<number, string>>({})
const message = ref('')
const error = ref('')
const creating = ref(false)
const moreMenuFor = ref<number | null>(null)
const modelListExpanded = reactive<Record<number, boolean>>({})
// 横屏里页内下拉会被卡片裁切，模型显示列表改用弹出层，页内结构只在竖屏保留。
const modelSheetFor = ref<number | null>(null)
const modelQuery = ref('')
let modelOverlayHandle: { close: () => void; dispose: () => void } | null = null
const modelSheetProfile = computed<AiProfile | null>(() => profiles.value.find(profile => profile.id === modelSheetFor.value) || null)
function modelListOpen(profile: AiProfile) {
  return landscape.value ? modelSheetFor.value === profile.id : !!modelListExpanded[profile.id]
}
const modelSheetElement = ref<HTMLElement | null>(null)
let releaseModelFocus: (() => void) | null = null
let modelSheetOpener: HTMLElement | null = null
function openModelSheet(profile: AiProfile) {
  modelSheetOpener = document.activeElement as HTMLElement
  modelQuery.value = ''
  modelSheetFor.value = profile.id
}
function closeModelSheet() {
  modelSheetFor.value = null
  modelQuery.value = ''
}
function modelSheetRows(profile: AiProfile) {
  const query = modelQuery.value.trim().toLowerCase()
  if (!query) return filteredModels(profile)
  return filteredModels(profile).filter(model => [model.display_name, model.model_id, model.owned_by, model.provider]
    .some(value => String(value || '').toLowerCase().includes(query)))
}
function modelSheetVisibleCount(profile: AiProfile) {
  return profile.models.filter(model => model.is_visible).length
}
function modelSheetMeta(profile: AiProfile) {
  const total = profile.models.length
  const shown = modelSheetVisibleCount(profile)
  return t(
    `${total} total · ${shown} shown · Toggle models to show or hide them in pickers`,
    `共 ${total} 个模型 · 已显示 ${shown} 个 · 开关决定是否出现在选择列表`,
  )
}
// 自动保存的「已保存」确认在横屏收起，失败和重试仍然留在页面上可点。
function isSavedState(text?: string) {
  return !landscape.value || !(String(text || '').endsWith('已保存') || String(text || '') === t('Saved', '已保存') || String(text || '') === 'Saved')
}
function onModelSheetKeydown(event: KeyboardEvent) {
  if (event.key !== 'Escape') return
  event.preventDefault()
  closeModelSheet()
}
watch(modelSheetFor, async (current, previous) => {
  if (current !== null && previous === null) {
    modelOverlayHandle = pushOverlayHistory(() => { modelSheetFor.value = null })
    window.addEventListener('keydown', onModelSheetKeydown)
    await nextTick()
    if (modelSheetFor.value !== null) releaseModelFocus = focusSheet(modelSheetElement.value, modelSheetOpener)
  } else if (current === null && previous !== null) {
    modelOverlayHandle?.dispose()
    modelOverlayHandle = null
    releaseModelFocus?.(); releaseModelFocus = null
    window.removeEventListener('keydown', onModelSheetKeydown)
  }
})
onBeforeUnmount(() => {
  releaseModelFocus?.()
  window.removeEventListener('keydown', onModelSheetKeydown)
  modelOverlayHandle?.dispose()
  modelOverlayHandle = null
})

function blankProfile(): AiProfile {
  return {
    id: 0,
    name: t('New API profile', '新 API 配置'),
    adapter: 'openai-chat',
    base_url: 'https://api.deepseek.com',
    api_key: '',
    has_api_key: false,
    enabled: true,
    is_default: false,
    default_model: 'deepseek-flash',
    temperature: 0.2,
    max_tokens: 0,
    reasoning_effort: '',
    system_prompt: '',
    models: [],
  }
}

const newProfile = reactive<AiProfile>(blankProfile())

function signalChanged() {
  window.dispatchEvent(new CustomEvent('linjian-ai-config-changed'))
}

function payload(profile: AiProfile) {
  return {
    name: profile.name,
    adapter: profile.adapter,
    base_url: profile.base_url,
    api_key: profile.api_key || null,
    enabled: profile.enabled,
    is_default: profile.is_default,
    default_model: profile.default_model,
    temperature: profile.temperature,
    max_tokens: profile.max_tokens,
    reasoning_effort: profile.reasoning_effort,
    system_prompt: profile.system_prompt,
  }
}

function adapterDefinition(profile: AiProfile) {
  return adapterFor(profile.adapter)
}

function newProfileUrlPlaceholder() {
  return newProfile.adapter === 'openai-chat'
    ? 'https://api.deepseek.com'
    : adapterDefinition(newProfile).baseUrlPlaceholder
}

function endpointPreview(profile: AiProfile) {
  const adapter = adapterDefinition(profile)
  const baseUrl = profile.base_url.trim() || adapter.baseUrlPlaceholder
  return adapter.chatUrl(baseUrl, profile.default_model.trim() || '{model}')
}

/** 列表中的地址摘要：只显示主机和端口，避免长 URL 撑爆列表行。 */
function addressSummary(baseUrl: string) {
  const text = baseUrl.trim()
  if (!text) return t('Address not set', '未填写地址')
  try {
    const url = new URL(text)
    return `${url.host}${url.pathname === '/' ? '' : url.pathname}`
  } catch {
    return text.length > 36 ? `${text.slice(0, 36)}…` : text
  }
}

function adapterItems(): OptionSheetItem[] {
  return adapters.map(adapter => ({ value: adapter.id, label: adapter.label, hint: adapter.description }))
}

function reasoningItems(profile: AiProfile): OptionSheetItem[] {
  return [
    { value: '', label: t('Provider default', '未设置（由接口决定）') },
    { value: 'low', label: t('Low', '低') },
    { value: 'medium', label: t('Medium', '中') },
    { value: 'high', label: t('High', '高') },
    // 协议不支持时保留已选值，但不允许继续更改。
    ...(adapterDefinition(profile).supportsReasoningEffort ? [] : [{ value: '__disabled__', label: t('This protocol does not send reasoning effort', '该协议不发送推理强度'), disabled: true, unavailableNote: t('The saved value is kept', '已选值会保留') }]),
  ]
}

function modelItems(profile: AiProfile): OptionSheetItem[] {
  return profile.models.map(model => ({
    value: model.model_id,
    label: model.display_name || model.model_id,
    hint: model.owned_by || model.provider || t('API model', '接口模型'),
    disabled: !model.is_available,
    unavailableNote: model.is_available ? undefined : t('Not found in the last sync — unavailable', '本次同步未发现，暂不可选'),
  }))
}

function visibleModelCount(profile: AiProfile) {
  return profile.models.filter(model => model.is_visible).length
}

function filteredModels(profile: AiProfile) {
  return profile.models
}

function busyKey(action: string, id: number) {
  return `${action}:${id}`
}

function toggleExpanded(id: number) {
  expandedProfileId.value = expandedProfileId.value === id ? null : id
}

function toggleMoreMenu(id: number) {
  moreMenuFor.value = moreMenuFor.value === id ? null : id
}

async function load() {
  try {
    const result = await get<AiProfile[]>('/ai/profiles')
    profiles.value = result.map(profile => {
      if (!profileDrafts[profile.id]) profileDrafts[profile.id] = { ...profile, adapter: normalizeAdapterId(profile.adapter), api_key: '' }
      else if (!profileHasDraft(profile.id)) Object.assign(profileDrafts[profile.id], profile, { adapter: normalizeAdapterId(profile.adapter), api_key: '' })
      else profileDrafts[profile.id].models = profile.models
      return profileDrafts[profile.id]
    })
    error.value = ''
  } catch (cause) {
    error.value = String(cause)
  }
}

async function createProfile() {
  const key = busyKey('create', 0)
  if (busy[key]) return
  busy[key] = true
  try {
    const created = await post<AiProfile>('/ai/profiles', payload(newProfile))
    Object.assign(newProfile, blankProfile())
    creating.value = false
    message.value = t(`Added “${displayProfileName(created.name)}”`, `已添加“${created.name}”`)
    error.value = ''
    await load()
    signalChanged()
  } catch (cause) {
    error.value = String(cause)
  } finally {
    busy[key] = false
  }
}

async function saveProfile(profile: AiProfile) {
  if (!saveProfileDraft(profile.id, payload(profile), true)) return false
  return flushProfileDraft(profile.id)
}
function editProfile(profile: AiProfile, immediate = false) { saveProfileDraft(profile.id, payload(profile), immediate) }
function chooseDefault(profile: AiProfile) {
  preferDefaultProfile(profile.id)
  // 页内立即翻转：不能只改其它配置，否则被点的那条要等下次进入页面才显示为默认。
  profile.is_default = true
  for (const other of profiles.value) {
    if (other.id !== profile.id && other.is_default) { other.is_default = false; editProfile(other, true) }
  }
  editProfile(profile, true)
}

async function toggleProfile(profile: AiProfile) {
  profile.enabled = !profile.enabled
  await saveProfile(profile)
}

async function syncModels(profile: AiProfile) {
  if (!await saveProfile(profile)) return
  const key = busyKey('sync', profile.id)
  if (busy[key]) return
  busy[key] = true
  notices[profile.id] = ''
  try {
    const result = await post<{ models: unknown[] }>(`/ai/profiles/${profile.id}/models/sync`)
    notices[profile.id] = t(`Synced ${result.models.length} models`, `已同步 ${result.models.length} 个模型`)
    error.value = ''
    await load()
    signalChanged()
  } catch (cause) {
    notices[profile.id] = t(`Sync failed: ${String(cause)}`, `同步失败：${String(cause)}`)
  } finally {
    busy[key] = false
  }
}

async function testProfile(profile: AiProfile) {
  if (!await saveProfile(profile)) return
  const key = busyKey('test', profile.id)
  if (busy[key]) return
  busy[key] = true
  notices[profile.id] = ''
  try {
    const result = await post<{ message: string }>(`/ai/profiles/${profile.id}/test`, {
      model: profile.default_model || null,
    })
    notices[profile.id] = result.message || t('Connection succeeded', '连接成功')
    error.value = ''
  } catch (cause) {
    notices[profile.id] = String(cause)
  } finally {
    busy[key] = false
  }
}

async function setModelVisible(profile: AiProfile, model: AiModel) {
  await saveModelVisibility(profile.id, !intendedModelVisibility(profile.id, model), model.model_id)
}

async function setAllVisible(profile: AiProfile, visible: boolean) {
  await saveModelVisibility(profile.id, visible)
}

function toggleModelList(profile: AiProfile) {
  if (landscape.value) {
    if (modelSheetFor.value === profile.id) closeModelSheet()
    else openModelSheet(profile)
    return
  }
  modelListExpanded[profile.id] = !modelListExpanded[profile.id]
}

async function removeProfile(profile: AiProfile) {
  moreMenuFor.value = null
  const confirmed = await confirmDialog({
    title: t(`Delete API profile “${displayProfileName(profile.name)}”?`, `删除 API 配置“${profile.name}”？`),
    message: [
      t(`Profile address: ${addressSummary(profile.base_url)}.`, `该配置的地址：${addressSummary(profile.base_url)}。`),
      t('It will no longer be used for grading, translation or labeling.', '删除后该配置不再参与判分、翻译和标注。'),
      t('Saved conversations stay; the API key is removed with the profile.', '已保存的对话不会被删除；API Key 随配置一并移除。'),
    ],
    confirmLabel: t('Delete profile', '删除配置'),
    cancelLabel: t('Cancel', '取消'),
    danger: true,
  })
  if (!confirmed) return
  try {
    await flushProfileDraft(profile.id)
    await serializeProfileOperation(() => del(`/ai/profiles/${profile.id}`))
    forgetProfileDraft(profile.id)
    message.value = t(`Deleted “${displayProfileName(profile.name)}”`, `已删除“${profile.name}”`)
    error.value = ''
    await load()
    signalChanged()
  } catch (cause) {
    error.value = String(cause)
  }
}

onMounted(() => {
  load()
})
</script>

<template>
  <div class="page ai-settings-page">
    <SettingsSubpageHeader
      :icon="Settings2"
      :title="t('Models & API', '模型与 API')"
      :subtitle="t('Connect providers and choose which models appear across English One-Stop.', '连接模型服务商，管理在英语一站式各功能中可选用的模型。')"
    >
      <template #actions>
        <button class="button" type="button" @click="creating=!creating">
          <CirclePlus :size="17" />{{ t('Add API profile', '添加 API 配置') }}
        </button>
      </template>
    </SettingsSubpageHeader>

    <div v-if="error" class="warning" role="alert">{{ error }}</div>
    <div v-if="message" class="settings-success"><Check :size="17" />{{ message }}</div>

    <section v-if="creating" class="api-profile-card new-profile">
      <div class="api-profile-heading">
        <span class="api-profile-icon"><CirclePlus :size="20" /></span>
        <div><h2>{{ t('Add a new API profile', '添加新的 API') }}</h2></div>
      </div>
      <div class="api-profile-body">
        <div class="grid grid-2">
          <div class="field"><label for="new-profile-name">{{ t('Profile name', '配置名称') }}</label><input id="new-profile-name" v-model.trim="newProfile.name" :placeholder="t('e.g. DeepSeek Official · V4.1 Flash', '例如：DeepSeek 官方 · V4.1 Flash')"></div>
          <div class="field">
            <label id="new-profile-adapter-label">{{ t('API protocol', '接口协议') }}</label>
            <OptionSheet v-model="newProfile.adapter" :items="adapterItems()" :title="t('Choose API protocol', '选择接口协议')" searchable :placeholder="t('Choose API protocol', '选择接口协议')" aria-labelledby="new-profile-adapter-label" />
          </div>
        </div>
        <div class="grid grid-2">
          <div class="field"><label for="new-profile-model">{{ t('Default model (you can sync later)', '默认模型（可稍后同步选择）') }}</label><input id="new-profile-model" v-model.trim="newProfile.default_model" placeholder="deepseek-flash"></div>
          <div class="field"><label for="new-profile-url">API Base URL</label><input id="new-profile-url" v-model.trim="newProfile.base_url" :placeholder="newProfileUrlPlaceholder()"><small>{{ t('Request endpoint', '请求端点') }}: {{ endpointPreview(newProfile) }}</small></div>
        </div>
        <div class="grid grid-2">
          <div class="field"><label for="new-profile-key">API Key</label><input id="new-profile-key" v-model="newProfile.api_key" type="password" :placeholder="t('Paste your DeepSeek API key (sk-…)', '粘贴 DeepSeek API Key（sk- 开头）')"></div>
          <div class="field">
            <label>{{ t('Default reasoning effort', '默认推理强度') }}</label>
            <OptionSheet v-model="newProfile.reasoning_effort" :disabled="!adapterDefinition(newProfile).supportsReasoningEffort" :items="reasoningItems(newProfile)" :title="t('Choose reasoning effort', '选择推理强度')" />
          </div>
        </div>
        <div class="api-create-actions">
          <button class="button secondary" type="button" @click="creating=false">{{ t('Cancel', '取消') }}</button>
          <button class="button" type="button" :disabled="busy[busyKey('create',0)]" @click="createProfile">
            <LoaderCircle v-if="busy[busyKey('create',0)]" :size="16" class="spinning" />
            <Save v-else :size="16" />{{ t('Save API profile', '保存 API') }}
          </button>
        </div>
      </div>
    </section>

    <div class="api-profile-list">
      <article
        v-for="profile in profiles"
        :key="profile.id"
        class="api-profile-card"
        :class="{ 'api-profile-card-overlay-open': expandedProfileId === profile.id || moreMenuFor === profile.id }"
      >
        <header class="api-profile-summary">
          <button class="api-profile-expand" type="button" :aria-expanded="expandedProfileId === profile.id" @click="toggleExpanded(profile.id)">
            <span class="api-profile-icon"><Server :size="20" /></span>
            <span class="api-profile-copy">
              <span><strong>{{ displayProfileName(profile.name) }}</strong><small v-if="profile.is_default">{{ t('Default', '默认') }}</small></span>
              <small>{{ addressSummary(profile.base_url) }}</small>
            </span>
            <span class="api-profile-stats">
              <small>{{ t(`${visibleModelCount(profile)} ${visibleModelCount(profile) === 1 ? 'model' : 'models'} shown`, `${visibleModelCount(profile)} 个模型显示`) }}<template v-if="profile.enabled && visibleModelCount(profile) === 0"> · {{ t('No models available — expand to check', '未检测到可用模型，请展开检查') }}</template></small>
              <span v-if="!profile.enabled">{{ t('Disabled', '已停用') }}</span>
            </span>
            <ChevronDown v-if="expandedProfileId !== profile.id" :size="19" />
            <ChevronUp v-else :size="19" />
          </button>
          <button
            class="api-enable"
            type="button"
            role="switch"
            :aria-checked="profile.enabled"
            :aria-label="profile.enabled ? t(`Disable ${profile.name}`, `停用 ${profile.name}`) : t(`Enable ${profile.name}`, `启用 ${profile.name}`)"
            :class="{ active: profile.enabled }"
            @click="toggleProfile(profile)"
          ><span /></button>
          <div v-if="!landscape" class="api-more">
            <button class="icon-button" type="button" :aria-label="t(`${profile.name} more actions`, `${profile.name} 更多操作`)" :aria-expanded="moreMenuFor === profile.id" @click="toggleMoreMenu(profile.id)">
              <MoreHorizontal :size="18" />
            </button>
            <div v-if="moreMenuFor === profile.id" class="api-more-menu" role="menu">
              <button class="api-more-item danger-text" type="button" role="menuitem" @click="removeProfile(profile)">
                <Trash2 :size="15" />{{ t('Delete profile', '删除配置') }}
              </button>
            </div>
          </div>
          <button v-else class="icon-button api-delete-button" type="button" :aria-label="t(`Delete profile ${profile.name}`, `删除配置 ${profile.name}`)" @click="removeProfile(profile)"><Trash2 :size="18" /></button>
        </header>

        <div v-if="expandedProfileId === profile.id" class="api-profile-body">
          <button v-if="profileSaveStates[profile.id] && isSavedState(profileSaveStates[profile.id])" class="api-save-status" role="status" type="button" @click="saveProfile(profile)">{{ profileSaveStates[profile.id] }}</button>
          <button v-if="visibilitySaveStates[profile.id] && isSavedState(visibilitySaveStates[profile.id]?.message)" class="api-save-status visibility-save-status" role="status" type="button" :disabled="visibilitySaveStates[profile.id]?.busy" @click="retryModelVisibility(profile.id)">{{ visibilitySaveStates[profile.id]?.message }}</button>
          <p v-if="notices[profile.id]" class="api-profile-notice" role="status">{{ notices[profile.id] }}</p>

          <section class="api-detail-section api-connection-section" aria-labelledby="api-conn-title">
            <h3 v-if="!landscape" id="api-conn-title">{{ t('Connection & key', '连接与密钥') }}</h3>
            <div class="api-connection-grid">
              <div class="field">
                <label for="profile-name">{{ t('Profile name', '配置名称') }}</label>
                <input id="profile-name" v-model="profile.name" @input="editProfile(profile)" @blur="editProfile(profile,true)">
              </div>
              <div class="field">
                <label>{{ t('API protocol', '接口协议') }}</label>
                <OptionSheet v-model="profile.adapter" @update:model-value="editProfile(profile,true)" :items="adapterItems()" :title="t('Choose API protocol', '选择接口协议')" searchable />
              </div>
              <div class="field api-connection-url">
                <label for="profile-url">API Base URL</label>
                <input id="profile-url" v-model="profile.base_url" @input="editProfile(profile)" @blur="editProfile(profile,true)" :placeholder="adapterDefinition(profile).baseUrlPlaceholder">
                <small v-if="!landscape">{{ t('Request endpoint', '请求端点') }}: {{ endpointPreview(profile) }}</small>
              </div>
              <NamedModelKeys class="api-connection-key" :profile="profile" @changed="signalChanged" />
            </div>
            <button class="default-config-switch-row" type="button" role="switch" :aria-checked="profile.is_default" :class="{ active: profile.is_default }" @click="!profile.is_default && chooseDefault(profile)">
              <span>{{ t('Set as default profile', '设置为默认配置') }}</span><i aria-hidden="true"><b /></i>
            </button>
          </section>

          <div class="api-model-setup-grid">
            <section class="api-detail-section api-model-default-section" aria-labelledby="api-model-title">
              <h3 v-if="!landscape" id="api-model-title">{{ t('Default model', '默认模型') }}</h3>
              <div class="field">
                <label>{{ t('Default model', '默认模型') }}</label>
                <OptionSheet
                  v-model="profile.default_model" @update:model-value="editProfile(profile,true)"
                  :items="modelItems(profile)"
                  :title="t('Choose default model', '选择默认模型')"
                  searchable
                  :placeholder="profile.models.length ? t('Choose a default model', '请选择默认模型') : t('No models yet — sync models first', '还没有模型，请先同步模型')"
                />
                <small v-if="!profile.models.length">{{ t('Click “Sync models” below to load the list.', '点击下方“同步模型”获取模型列表。') }}</small>
              </div>
            </section>

            <section class="api-detail-section api-advanced-section">
              <h3 v-if="!landscape">{{ t('Reasoning', '推理设置') }}</h3>
              <div class="grid grid-2">
                <div class="field">
                  <label>{{ t('Default reasoning effort', '默认推理强度') }}</label>
                  <OptionSheet v-model="profile.reasoning_effort" @update:model-value="editProfile(profile,true)" :disabled="!adapterDefinition(profile).supportsReasoningEffort" :items="reasoningItems(profile)" :title="t('Choose reasoning effort', '选择推理强度')" />
                  <small v-if="!adapterDefinition(profile).supportsReasoningEffort">{{ t('This protocol does not send reasoning effort; the saved value is kept.', '该协议不发送推理强度，已选值会保留。') }}</small>
                </div>
              </div>
            </section>
          </div>

<section class="api-detail-section api-model-management">
  <div class="api-model-toolbar">
    <div class="api-model-list-control">
      <button class="api-model-list-toggle" type="button" :aria-expanded="modelListOpen(profile)" @click="toggleModelList(profile)">
        <span>{{ t('Visible models', '模型显示列表') }} · {{ profile.models.length }}</span><ChevronDown v-if="!modelListOpen(profile)" :size="18" /><ChevronUp v-else :size="18" />
      </button>
      <div v-if="!landscape && modelListExpanded[profile.id]" class="api-model-list" role="listbox" :aria-label="t('Visible models', '模型显示列表')">
        <div v-for="model in filteredModels(profile)" :key="model.model_id" class="api-model-row" :class="{ unavailable: !model.is_available }">
          <div><strong>{{ model.display_name || model.model_id }}</strong><small>{{ model.owned_by || model.provider || t('API model', '接口模型') }}<template v-if="!model.is_available"> · {{ t('Not found in last sync', '本次同步未发现') }}</template></small></div>
          <button type="button" role="switch" :aria-checked="model.is_visible" :disabled="!model.is_available" :class="{ active:model.is_visible }" @click="setModelVisible(profile,model)">
            <Eye v-if="model.is_visible" :size="15" /><EyeOff v-else :size="15" />{{ model.is_visible ? t('Shown', '显示') : t('Hidden', '隐藏') }}
          </button>
        </div>
        <div v-if="!filteredModels(profile).length" class="api-model-empty">{{ t('No models.', '没有模型。') }}</div>
      </div>
    </div>
    <div class="api-model-toolbar-actions">
      <button class="button secondary compact api-sync-models" type="button" :disabled="busy[busyKey('sync',profile.id)]" @click="syncModels(profile)"><RefreshCw :size="15" :class="{spinning:busy[busyKey('sync',profile.id)]}" />{{ t('Sync models', '同步模型') }}</button>
      <button class="button secondary compact" type="button" @click="setAllVisible(profile,true)"><Eye :size="15" />{{ t('Show all', '全部显示') }}</button>
      <button class="button secondary compact" type="button" @click="setAllVisible(profile,false)"><EyeOff :size="15" />{{ t('Hide all', '全部隐藏') }}</button>
      <button v-if="landscape" class="button secondary compact api-test-connection" type="button" :disabled="busy[busyKey('test',profile.id)] || !profile.default_model" @click="testProfile(profile)"><PlugZap :size="15" />{{ t('Test connection', '测试连接') }}</button>
    </div>
  </div>
</section>

          <div v-if="!landscape" class="api-actions">
            <button class="button" type="button" :disabled="busy[busyKey('save',profile.id)]" @click="saveProfile(profile)">
              <LoaderCircle v-if="busy[busyKey('save',profile.id)]" :size="16" class="spinning" />
              <Save v-else :size="16" />{{ t('Save profile', '保存配置') }}
            </button>
            <button class="button secondary" type="button" :disabled="busy[busyKey('test',profile.id)] || !profile.default_model" @click="testProfile(profile)">
              <PlugZap :size="16" />{{ t('Test connection', '测试连接') }}
            </button>
          </div>
        </div>
      </article>
    </div>

    <section class="settings-about card" aria-labelledby="settings-about-title">
      <div class="settings-about-heading">
        <span class="api-profile-icon"><BookOpen :size="20" /></span>
        <div><h2 id="settings-about-title">{{ t('Help & about', '帮助与关于') }}</h2></div>
      </div>
      <div class="settings-about-actions">
        <RouterLink class="button secondary" to="/help"><BookOpen :size="16" />{{ t('Help guide', '使用帮助') }}</RouterLink>
        <FeedbackButton />
      </div>
    </section>
  </div>

  <Teleport to="body">
    <template v-if="modelSheetProfile">
      <section class="app-sheet-overlay" role="presentation" @click.self="closeModelSheet">
        <section ref="modelSheetElement" class="app-sheet model-sheet" role="dialog" aria-modal="true" aria-labelledby="model-sheet-title">
          <header class="app-sheet-head">
            <h3 id="model-sheet-title">{{ t('Visible models', '模型显示列表') }}</h3>
            <button class="app-sheet-close" type="button" :aria-label="t('Close', '关闭')" @click="closeModelSheet"><X :size="20" /></button>
          </header>
          <p class="model-sheet-meta">{{ modelSheetMeta(modelSheetProfile) }}</p>
          <label class="app-sheet-search"><input v-model="modelQuery" type="search" :placeholder="t('Search models', '搜索模型')" :aria-label="t('Search models', '搜索模型')"></label>
          <div class="app-sheet-list" role="listbox" :aria-label="t('Visible models', '模型显示列表')">
            <div v-for="model in modelSheetRows(modelSheetProfile)" :key="model.model_id" class="app-sheet-option api-model-row" :class="{ unavailable: !model.is_available }">
              <div><strong>{{ model.display_name || model.model_id }}</strong><small>{{ model.owned_by || model.provider || t('API model', '接口模型') }}<template v-if="!model.is_available"> · {{ t('Not found in last sync', '本次同步未发现') }}</template></small></div>
              <button type="button" role="switch" :aria-checked="model.is_visible" :disabled="!model.is_available" :class="{ active:model.is_visible }" @click="setModelVisible(modelSheetProfile,model)">
                <Eye v-if="model.is_visible" :size="15" /><EyeOff v-else :size="15" />{{ model.is_visible ? t('Shown', '显示') : t('Hidden', '隐藏') }}
              </button>
            </div>
            <div v-if="!modelSheetRows(modelSheetProfile).length" class="app-sheet-empty">{{ t('No matching models.', '没有匹配的模型。') }}</div>
          </div>
          <footer class="model-sheet-foot">
            <button type="button" @click="setAllVisible(modelSheetProfile,false)"><EyeOff :size="15" />{{ t('Hide all', '全部隐藏') }}</button>
            <button type="button" @click="setAllVisible(modelSheetProfile,true)"><Eye :size="15" />{{ t('Show all', '全部显示') }}</button>
            <button class="model-sheet-done" type="button" @click="closeModelSheet">{{ t('Done', '完成') }}</button>
          </footer>
        </section>
      </section>
    </template>
  </Teleport>
</template>

<style scoped>
.api-save-status { border:0; background:transparent; color:var(--muted); min-height:32px; padding:0; text-align:left; }
.api-connection-layout { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:18px; }
.api-connection-layout,.api-connection-fields { display:contents; }
/* 横屏连接区：左列三行依次是配置名称 / 接口协议 / base url，右列上方是密钥、
   第三行是「设置为默认配置」，所以 base url 和默认开关落在同一条水平线上。 */
.api-connection-layout { position:relative; display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); grid-template-rows:repeat(3,auto); column-gap:24px; row-gap:12px; align-items:stretch; }
.api-connection-layout > .api-connection-fields,
.api-connection-layout > .api-connection-fields > .grid { display:contents; }
.api-connection-layout .api-connection-fields .field { grid-column:1; display:grid; grid-template-columns:100px minmax(0,1fr); gap:12px; align-items:center; margin:0; }
.api-connection-layout > :deep(.named-keys) { grid-area:1 / 2 / 3 / 3; margin:0; }
.api-connection-layout > .default-config-switch-row { grid-area:3 / 2 / 4 / 3; width:100%; min-height:44px; margin:0; padding:7px 0; border:0; }
.api-connection-layout > .default-config-switch-row > span { font-size:0.9375rem; font-weight:600; }
.api-connection-layout::after { content:""; position:absolute; top:0; bottom:0; left:calc(50% - 12px); width:1px; background:var(--line); pointer-events:none; }
.api-model-setup-grid { grid-template-columns:minmax(0,1.2fr) minmax(0,.85fr) auto; align-items:start; gap:12px; margin-top:12px; padding-top:12px; }
.api-model-setup-grid .field { display:grid; grid-template-columns:auto minmax(0,1fr); gap:8px; align-items:center; margin:0; }
.api-advanced-section .grid { display:block; }
.api-model-setup-grid small { grid-column:1 / -1; }
.api-model-management { margin-top:12px; padding-top:0; border:0; }
.api-model-setup-grid { display:grid; grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr); gap:14px; margin-top:19px; padding-top:17px; border-top:1px solid var(--line); }
.api-model-setup-grid > .api-detail-section { min-width:0; margin-top:0; padding-top:0; border-top:0; align-content:start; }
.api-advanced-section .api-profile-hints { margin-bottom:0; }
.default-config-switch-row { width:100%; min-height:44px; padding:7px 0; display:flex; align-items:center; justify-content:space-between; gap:14px; border:0; color:var(--ink); background:transparent; font:inherit; text-align:left; }
.default-config-switch-row > i { flex:0 0 auto; width:44px; height:26px; padding:3px; border-radius:999px; background:var(--line-strong); transition:background-color .2s ease; }
.default-config-switch-row > i > b { display:block; width:20px; height:20px; border-radius:50%; background:white; box-shadow:0 2px 7px rgba(30,45,37,.2); transition:transform .2s ease; }
.default-config-switch-row.active > i { background:var(--primary); }
.default-config-switch-row.active > i > b { transform:translateX(18px); }
.api-model-toolbar { position:relative; flex-wrap:nowrap; align-items:flex-start; }
.api-model-list-control { position:relative; z-index:30; flex:1 1 auto; min-width:0; }
.api-model-list-toggle { width:100%; min-height:42px; padding:8px 12px; display:flex; align-items:center; justify-content:space-between; gap:12px; border:1px solid var(--line); border-radius:10px; color:var(--ink); background:var(--surface-solid); font:inherit; text-align:left; }
.api-model-list-toggle span { min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.api-model-list { position:absolute; z-index:40; top:calc(100% + 6px); left:0; width:100%; max-width:none; box-shadow:var(--shadow-md); }
.api-model-toolbar-actions { position:relative; z-index:1; display:flex; flex:0 0 auto; flex-wrap:wrap; align-items:center; gap:6px; }
.api-test-connection { position:relative; z-index:1; }
@media (max-width:720px) {
  .api-connection-layout { grid-template-columns:minmax(0,1fr); }
  .api-model-setup-grid { grid-template-columns:minmax(0,1fr); gap:0; }
  .api-model-setup-grid > .api-detail-section + .api-detail-section { margin-top:14px; padding-top:14px; border-top:1px solid var(--line); }
  .api-model-toolbar { flex-wrap:wrap; }
  .api-model-list-control { flex-basis:100%; }
}

/* 横屏卡片排版：字号统一并整体加粗，只在横屏生效，竖屏保持原样。 */
.api-profile-body { font-size:0.9375rem; }
.api-profile-body .field > label { font-size:0.9375rem; font-weight:600; color:var(--ink); }
.api-profile-body .field input,
.api-profile-body .field select,
.api-profile-body :deep(.option-sheet-trigger),
.api-profile-body :deep(.named-keys input) { font-size:0.9375rem; font-weight:600; }
.api-profile-body .field small { font-size:0.8125rem; font-weight:500; }
.api-profile-copy > span > strong { font-size:1.0625rem; font-weight:700; }
.api-profile-copy > small { font-size:0.8125rem; font-weight:600; }
.api-profile-copy > span > small { font-size:0.78125rem; font-weight:700; }
.api-model-toolbar-actions button { min-height:44px; padding:8px 12px; font-size:0.9375rem; font-weight:600; }
.api-model-list-toggle { min-height:48px; }
.api-model-list-toggle > span { font-size:0.9375rem; font-weight:600; }
.api-profile-summary { grid-template-columns:minmax(0,1fr) 48px 48px; }
.api-profile-stats { flex-wrap:wrap; row-gap:5px; }
.api-profile-stats > small { white-space:normal; line-height:1.5; }
@media (max-width: 720px) {
  .api-profile-expand { grid-template-rows:auto auto; }
  .api-profile-expand > .api-profile-icon { grid-column:1; grid-row:1; }
  .api-profile-expand > .api-profile-copy { grid-column:2; grid-row:1; min-width:0; }
  .api-profile-expand > .api-profile-stats { grid-column:2 / -1; grid-row:2; }
  .api-profile-expand > svg { grid-column:3; grid-row:1; }
}
@media (max-width: 420px) {
  .api-profile-summary { grid-template-columns:minmax(0,1fr) 44px 40px; }
  .api-profile-expand { grid-template-columns:36px minmax(0,1fr) 16px; column-gap:9px; padding:12px 8px 12px 10px; }
  .api-profile-expand > .api-profile-icon { width:36px; height:36px; border-radius:11px; }
  .api-profile-expand > .api-profile-copy > span { flex-wrap:wrap; gap:3px 6px; }
  .api-profile-expand > .api-profile-copy > span > strong { flex:0 1 auto; max-width:100%; font-size:.94rem; white-space:normal; overflow-wrap:anywhere; }
  .api-profile-expand > .api-profile-copy > span > small { flex:none; padding:2px 5px; font-size:.7rem; }
  .api-profile-expand > .api-profile-copy > small { white-space:normal; overflow-wrap:anywhere; line-height:1.5; }
  .api-profile-stats { margin-top:4px; }
  .api-enable { width:40px; height:24px; }
  .api-enable span { width:18px; height:18px; }
  .api-enable.active span { transform:translateX(16px); }
  .api-delete-button { width:38px; height:38px; border-radius:11px; }
}
.api-delete-button { width:44px; height:44px; border:1px solid var(--line); border-radius:13px; background:var(--surface-solid); color:var(--muted); }
.api-delete-button:hover { border-color:color-mix(in srgb, var(--danger) 36%, var(--line)); background:var(--danger-soft); color:var(--danger); }

/* 横屏模型显示列表弹层：复用全局 .app-sheet 结构，行内保留「显示 / 隐藏」开关。 */
.model-sheet-meta { padding: 10px 2px 0; color: var(--muted); font-family: var(--font-ui); font-size: 0.76rem; line-height: 1.55; }
.model-sheet.model-sheet { width: min(500px, 100%); padding: 16px 16px 12px; }
.model-sheet .app-sheet-head { padding-bottom: 8px; }
.model-sheet .app-sheet-head h3 { font-size: 1rem; font-weight: 650; letter-spacing: -0.01em; }
.model-sheet .app-sheet-close { width: 32px; height: 32px; margin: 0 -4px 0 0; border-radius: 8px; }
.model-sheet .app-sheet-close svg { width: 16px; height: 16px; }
.model-sheet .app-sheet-search { padding: 8px 0; }
.model-sheet .app-sheet-search input { min-height: 36px; padding: 6px 11px; border-radius: 8px; font-family: var(--font-ui); font-size: 0.82rem; }
.model-sheet .app-sheet-list { padding-top: 4px; gap: 2px; }
.model-sheet .api-model-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 10px; min-height: 50px; padding: 7px 6px 7px 10px; border: 0; border-bottom: 1px solid var(--line); border-radius: 8px; }
.model-sheet .api-model-row:last-child { border-bottom: 0; }
.model-sheet .api-model-row > div { min-width: 0; }
.model-sheet .api-model-row strong { font-family: var(--font-ui); font-size: 0.84rem; font-weight: 600; line-height: 1.35; }
.model-sheet .api-model-row small { margin-top: 2px; font-family: var(--font-ui); font-size: 0.72rem; line-height: 1.35; }
.model-sheet .api-model-row > button { min-width: 80px; min-height: 32px; padding: 5px 9px; gap: 4px; border-radius: 8px; font-family: var(--font-ui); font-size: 0.74rem; font-weight: 600; }
.model-sheet .api-model-row > button svg { width: 13px; height: 13px; }
.model-sheet-foot { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; padding-top: 10px; border-top: 1px solid var(--line); }
.model-sheet-foot button { min-height: 34px; padding: 6px 10px; display: flex; align-items: center; gap: 5px; border: 0; border-radius: 8px; background: transparent; color: var(--muted); font-family: var(--font-ui); font-size: 0.78rem; font-weight: 600; }
.model-sheet-foot button:hover { background: var(--primary-faint); color: var(--ink); }
.model-sheet-foot .model-sheet-done { margin-left: auto; padding: 6px 16px; color: var(--primary); background: var(--primary-soft); }
@media(max-width:900px){.api-connection-layout{display:block}.api-connection-layout::after{display:none}.api-connection-layout .api-connection-fields .field{display:flex;flex-direction:column;align-items:stretch}.api-model-setup-grid{grid-template-columns:1fr}}
</style>
