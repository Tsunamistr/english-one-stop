<script setup lang="ts">
import { ChevronLeft, ChevronRight, RefreshCw, Unplug, Replace, Save, Smartphone, Pencil, MoreHorizontal } from 'lucide-vue-next'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { del, get, put } from '../api'
import { confirmDialog, promptDialog } from '../platform/dialogs'
import { useUiLanguage } from '../services/uiLanguage'

type Device = { device_id: string; paired_at: string; last_seen_at: string; display_name?: string; device_model?: string }
type Permission = { categories: string[]; effective_categories: string[] }
const props = defineProps<{ revoking?: boolean }>()
const emit = defineEmits<{ changed: []; replace: [deviceId: string]; 'revoke-all': [] }>()
const { t, uiLanguage } = useUiLanguage()
const managementMenu = ref<HTMLDetailsElement | null>(null)
function closeManagementMenu(event?: Event) {
  if (event && managementMenu.value?.contains(event.target as Node)) return
  if (managementMenu.value) managementMenu.value.open = false
}
function escapeManagementMenu() {
  closeManagementMenu()
  managementMenu.value?.querySelector('summary')?.focus()
}
function requestRevokeAll() {
  if (busy.value || props.revoking) return
  closeManagementMenu()
  emit('revoke-all')
}
const devices = ref<Device[]>([])
const total = ref(0), offset = ref(0), selectedId = ref(''), busy = ref(false), error = ref(''), notice = ref('')
const pageSize = 10
const labels = computed<Record<string, string>>(() => ({
  practice: t('Practice history', '做题记录'),
  question_bank: t('Question banks (computer → Android)', '题库（电脑到安卓）'),
  vocabulary: t('Vocabulary', '单词本'),
  wrong: t('Mistakes', '错题本'),
  models: t('Model profiles (including keys)', '模型配置（含密钥）'),
}))
const permissions = ref<Record<string, Permission>>({})
const saved = ref<Record<string, string[]>>({})
const current = computed(() => devices.value.find(d => d.device_id === selectedId.value))
const currentPermissions = computed(() => permissions.value[selectedId.value])
const dirty = (id: string) => JSON.stringify([...(permissions.value[id]?.categories || [])].sort()) !== JSON.stringify([...(saved.value[id] || [])].sort())
const name = (d: Device) => d.display_name || d.device_model || t('Unnamed Android device', '未命名 Android 设备')
function time(value: string) {
  const date = new Date(value && !/[Z+]|\d-\d\d:\d\d$/.test(value) ? value.replace(' ', 'T') + 'Z' : value)
  return Number.isNaN(date.getTime()) ? t('No record yet', '暂无记录') : new Intl.DateTimeFormat(uiLanguage.value === 'zh' ? 'zh-CN' : 'en-US', { month:'short', day:'2-digit', hour:'2-digit', minute:'2-digit' }).format(date)
}
async function load(nextOffset = offset.value) {
  let result = await get<{ items: Device[]; total: number }>('/lan-sync/devices?limit=' + pageSize + '&offset=' + nextOffset)
  if (!result.items.length && nextOffset > 0) {
    nextOffset = Math.max(0, Math.floor((result.total - 1) / pageSize) * pageSize)
    result = await get('/lan-sync/devices?limit=' + pageSize + '&offset=' + nextOffset)
  }
  const entries = await Promise.all(result.items.map(async d => [d.device_id, await get<Permission>('/lan-sync/devices/' + encodeURIComponent(d.device_id) + '/permissions')] as const))
  devices.value = result.items; total.value = result.total; offset.value = nextOffset
  permissions.value = Object.fromEntries(entries)
  saved.value = Object.fromEntries(entries.map(([id, p]) => [id, [...p.categories]]))
  if (!result.items.some(d => d.device_id === selectedId.value)) selectedId.value = result.items[0]?.device_id || ''
}
async function refresh(delta = 0, discard = false) {
  if (busy.value) return
  if (!discard && Object.keys(permissions.value).some(dirty) && !await confirmDialog({ title:t('Discard unsaved permission changes?','放弃未保存的权限修改？'), message:t('Refreshing or changing pages reloads each device’s permissions.', '刷新或翻页将重新读取设备权限。'), confirmLabel:t('Reload','重新读取') })) return
  busy.value = true; error.value = ''; notice.value = ''
  try { await load(Math.max(0, offset.value + delta)) } catch { error.value = t('Could not load paired devices. Refresh and try again.', '无法读取绑定设备，请刷新重试') }
  finally { busy.value = false }
}
async function savePermissions(device: Device) {
  if (busy.value) return
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const id = device.device_id
    await put('/lan-sync/devices/' + encodeURIComponent(id) + '/permissions', { categories: permissions.value[id]!.categories })
    const result = await get<Permission>('/lan-sync/devices/' + encodeURIComponent(id) + '/permissions')
    permissions.value[id] = result; saved.value[id] = [...result.categories]
    notice.value = t('Permissions saved', '权限已保存')
  } catch { error.value = t('Could not save sync permissions. Please try again.', '同步权限保存失败，请重试') }
  finally { busy.value = false }
}
async function rename(device: Device) {
  const value = await promptDialog({ title:t('Rename device','修改设备名称'), message:t('Leave blank to use the model report from the device.', '留空时使用设备上报的型号。'), confirmLabel:t('Save name','保存名称'), input:{ label:t('Device name (up to 80 characters)','设备名称（最多80字）'), value:device.display_name || '', placeholder:device.device_model || t('e.g. Daily study phone','例如：日常复习手机') } })
  if (value === null || busy.value) return
  if (Array.from(value).length > 80) { error.value = t('Device names cannot exceed 80 characters.', '设备名称不能超过80字'); return }
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const result = await put<{display_name:string}>('/lan-sync/devices/' + encodeURIComponent(device.device_id) + '/name', { display_name:value })
    device.display_name = result.display_name; notice.value = t('Device name saved', '设备名称已保存')
  } catch { error.value = t('Could not save the device name. Please try again.', '设备名称保存失败，请重试') }
  finally { busy.value = false }
}
async function revoke(device: Device) {
  if (busy.value || !await confirmDialog({ title:t('Unpair this device?','解除设备配对'), message:t(`Unpair “${name(device)}” (${device.device_id}). It will need to scan or enter the passcode again to sync.`, `将解除“${name(device)}”（${device.device_id}）的配对。该设备需要重新扫码或输入口令才能同步。`), confirmLabel:t('Unpair','解除配对'), danger:true })) return
  if (Object.keys(permissions.value).some(id => id !== device.device_id && dirty(id)) && !await confirmDialog({ title:t('Unsaved permission changes','存在未保存的权限修改'), message:t('Unpairing reloads the device list. Unsaved changes will be discarded.', '解除后将刷新设备列表，未保存的修改会被放弃。'), confirmLabel:t('Continue and unpair','继续解除'), danger:true })) return
  busy.value = true; error.value = ''; notice.value = ''
  try { await del('/lan-sync/devices/' + encodeURIComponent(device.device_id)); await load(); emit('changed') }
  catch { error.value = t('Could not unpair the device. Refresh and try again.', '解除配对失败，请刷新重试') } finally { busy.value = false }
}
async function replace(device: Device) {
  if (busy.value) return
  if (await confirmDialog({ title:t('Replace a reinstalled device?','重装设备替换'), message:t(`Generate a replacement code for “${name(device)}” (${device.device_id})? The old pairing is removed only after the new device scans successfully.`, `为“${name(device)}”（${device.device_id}）生成替换码？新设备成功扫码后才解除旧绑定。`), confirmLabel:t('Generate replacement code','生成替换码') })) emit('replace', device.device_id)
}
function choose(id: string) { selectedId.value = id; notice.value = '' }
onMounted(() => { void refresh(); document.addEventListener('click', closeManagementMenu) })
onUnmounted(() => document.removeEventListener('click', closeManagementMenu))
defineExpose({ refresh, focusManagement: escapeManagementMenu })
</script>

<template>
  <section class="card lan-devices" :class="{'no-devices':!devices.length}" aria-labelledby="lan-devices-title" :aria-busy="busy">
    <div class="device-master">
      <header>
        <div class="device-master-title"><h2 id="lan-devices-title">{{ t('Paired devices', '绑定设备') }}</h2><span class="device-count">{{ total }}</span></div>
        <div class="device-header-actions">
          <button class="icon-button" type="button" :disabled="busy || props.revoking" :title="t('Refresh paired devices', '刷新绑定设备')" :aria-label="t('Refresh paired devices', '刷新绑定设备')" @click="refresh()"><RefreshCw :size="18" :class="{ spinning: busy }" /></button>
          <details v-if="total > 0" ref="managementMenu" class="device-more device-management" @keydown.esc.stop.prevent="escapeManagementMenu">
            <summary class="icon-button" :aria-label="t('Manage paired devices', '绑定设备管理')" :title="t('Manage paired devices', '绑定设备管理')" :aria-disabled="busy || props.revoking" @click="(busy || props.revoking) && $event.preventDefault()"><MoreHorizontal :size="19" /></summary>
            <div class="device-menu management-menu"><button class="danger" type="button" :disabled="busy || props.revoking" @click="requestRevokeAll"><Unplug :size="17" />{{ props.revoking ? t('Unpairing…','解除中…') : t('Unpair all devices','解除全部设备配对') }}</button></div>
          </details>
        </div>
      </header>
      <div v-if="!devices.length" class="device-empty">
        <span class="device-empty-icon" aria-hidden="true"><Smartphone :size="22" /></span>
        <div>
          <strong>{{ busy ? t('Loading devices…', '正在读取…') : error ? t('Could not load devices', '设备读取失败') : t('No paired devices yet', '暂无绑定设备') }}</strong>
          <p v-if="!busy && !error">{{ t('Use “Add device” above to pair your first device.', '点击上方“添加设备”完成首次配对。') }}</p>
        </div>
      </div>
      <div v-else class="device-list" :aria-label="t('Paired device list', '绑定设备列表')">
        <button v-for="device in devices" :key="device.device_id" class="device-choice" type="button" :aria-pressed="selectedId === device.device_id" :disabled="busy" @click="choose(device.device_id)">
          <Smartphone :size="20" aria-hidden="true" /><span><strong>{{ name(device) }}</strong><small><template v-if="!device.display_name && !device.device_model">{{ device.device_id.slice(-8) }} · </template>{{ time(device.last_seen_at) }}<span v-if="dirty(device.device_id)"> · {{ t('Unsaved', '未保存') }}</span></small></span>
        </button>
      </div>
      <nav v-if="total > pageSize" class="lan-device-pages" :aria-label="t('Device pages', '设备分页')">
        <button class="icon-button" type="button" :disabled="busy || offset === 0" :title="t('Previous page','上一页')" :aria-label="t('Previous page','上一页')" @click="refresh(-pageSize)"><ChevronLeft :size="18" /></button><span>{{ Math.floor(offset / pageSize) + 1 }} / {{ Math.ceil(total / pageSize) }}</span><button class="icon-button" type="button" :disabled="busy || offset + pageSize >= total" :title="t('Next page','下一页')" :aria-label="t('Next page','下一页')" @click="refresh(pageSize)"><ChevronRight :size="18" /></button>
      </nav>
    </div>
    <div class="device-detail">
      <template v-if="current">
        <header class="detail-heading">
          <span class="device-symbol"><Smartphone :size="22" /></span>
          <div class="identity"><h3>{{ name(current) }}</h3><p>{{ t('Last connected', '上次连接') }} · {{ time(current.last_seen_at) }}</p></div>
          <div class="device-actions">
            <button class="icon-button" type="button" :disabled="busy" :title="t('Rename device', '修改设备名称')" :aria-label="t('Rename device', '修改设备名称')" @click="rename(current)"><Pencil :size="18" /></button>
            <details class="device-more">
              <summary class="icon-button" :aria-label="t('More device actions', '更多设备操作')" :title="t('More device actions', '更多设备操作')"><MoreHorizontal :size="19" /></summary>
              <div class="device-menu">
                <button type="button" :disabled="busy" @click="replace(current)"><Replace :size="17" />{{ t('Replace device', '重装替换') }}</button>
                <button class="danger" type="button" :disabled="busy" @click="revoke(current)"><Unplug :size="17" />{{ t('Unpair', '解除配对') }}</button>
              </div>
            </details>
          </div>
        </header>
        <p class="device-id"><span>{{ t('Device ID', '设备 ID') }}</span><code>{{ current.device_id }}</code></p>
        <fieldset v-if="currentPermissions" class="lan-permissions" :disabled="busy">
          <legend>{{ t('Allow sync', '允许同步') }}</legend>
          <div class="permissions-grid">
            <label v-for="(label, category) in labels" :key="category" :class="{ models: category === 'models', checked: currentPermissions.categories.includes(category) }">
              <input v-model="currentPermissions.categories" type="checkbox" :value="category">
              <span>{{ label }}<small v-if="currentPermissions.effective_categories.includes(category)" class="effective">{{ t('Enabled in the last negotiation', '最近协商已启用') }}</small></span>
            </label>
          </div>
        </fieldset>
        <footer class="device-footer">
          <span role="status">{{ notice || (dirty(current.device_id) ? t('Permission changes are not saved yet', '权限有未保存的修改') : t('Saved sync scope', '已保存的同步范围')) }}</span>
          <button class="button" type="button" :disabled="busy" @click="savePermissions(current)"><Save :size="17" />{{ busy ? t('Working…', '处理中…') : t('Save permissions', '保存权限') }}</button>
        </footer>
      </template>
      <p v-if="error" class="warning" role="alert">{{ error }}</p>
    </div>
  </section>
</template>
