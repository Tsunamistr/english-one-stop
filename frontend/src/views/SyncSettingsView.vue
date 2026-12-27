<script setup lang="ts">
import SettingsSubpageHeader from '../components/SettingsSubpageHeader.vue'
import LanQuestionBankSharing from '../components/LanQuestionBankSharing.vue'
import LanPairedDevices from '../components/LanPairedDevices.vue'
import { ClipboardCopy, Link2, Maximize2, Minimize2, MonitorSmartphone, Plus, RefreshCw, ScanLine, Server, X } from 'lucide-vue-next'
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { confirmDialog } from '../platform/dialogs'
import { useUiLanguage } from '../services/uiLanguage'
import QRCode from 'qrcode'
import { get, post } from '../api'

const { t, uiLanguage } = useUiLanguage()
const lanSync=reactive({status:'',passcode:'',last_sync_at:'',paired_devices:0,host_urls:[] as string[],enabled:false,listening:false})
const busy=ref(''), notice=ref(''), error=ref(''), loading=ref(false), pairingError=ref('')
const deviceList=ref<InstanceType<typeof LanPairedDevices>|null>(null)
const dialog=ref<HTMLDialogElement|null>(null), dialogMode=ref<'connect'|'pair'>('connect'), expanded=ref(false)
const dialogOpen=ref(false)
const selectedUrl=ref(''), qrCanvas=ref<HTMLCanvasElement|null>(null)
type Pairing={host:string;host_id:string;certificate_pem:string;certificate_pin:string;pairing_code:string;expires_at:number}
const tlsPairing=ref<Pairing|null>(null), pairingBusy=ref(false), expired=ref(false), replacingId=ref('')
let pairingTimer:ReturnType<typeof setTimeout>|undefined, pairingRevision=0
const hostState=computed(()=>loading.value?t('Reading sync status','正在读取同步状态'):lanSync.listening?t('Sync host is on','同步主机已开启'):lanSync.enabled?t('Sync host is not ready','同步主机未就绪'):t('Sync host is off','同步主机未开启'))
function clearPairingCode(){pairingRevision++;clearTimeout(pairingTimer);tlsPairing.value=null;void renderQr()}
function closeDialog(){dialog.value?.close()}
function onDialogClose(){dialogOpen.value=false;clearPairingCode();expanded.value=false;replacingId.value='';pairingError.value=''}
onUnmounted(()=>{clearPairingCode();dialog.value?.close()})
function formatTime(value:string){const date=new Date(value&&!/[Z+]|\d-\d\d:\d\d$/.test(value)?value.replace(' ','T')+'Z':value);return Number.isNaN(date.getTime())?t('No sync yet','暂无记录'):new Intl.DateTimeFormat(uiLanguage.value==='zh'?'zh-CN':'en-US',{month:'short',day:'2-digit',hour:'2-digit',minute:'2-digit'}).format(date)}
async function refreshLanSync(){if(loading.value)return;loading.value=true;error.value='';try{Object.assign(lanSync,await get('/lan-sync/status'))}catch(cause){error.value=t('Could not load sync status: ','同步状态读取失败：')+String(cause)}finally{loading.value=false}}
watch(()=>lanSync.host_urls,urls=>{if(!urls.includes(selectedUrl.value))selectedUrl.value=urls[0]||''},{deep:true})
async function generatePasscode(){
  if(busy.value)return
  busy.value='passcode';error.value='';pairingError.value='';notice.value='';clearPairingCode()
  try{Object.assign(lanSync,await post('/lan-sync/passcode'));notice.value=t('Sync passcode generated','同步口令已生成');if(dialogMode.value==='pair')await refreshPairingCode(replacingId.value)}catch(cause){pairingError.value=String(cause);error.value=String(cause)}finally{busy.value=''}
}
function payload(){const v=tlsPairing.value;return v?'EPM2:'+JSON.stringify([v.host,v.host_id,v.certificate_pem.replace(/-----BEGIN CERTIFICATE-----|-----END CERTIFICATE-----|\s/g,''),v.certificate_pin,v.pairing_code,v.expires_at]):''}
async function refreshPairingCode(replaceDeviceId=replacingId.value){
  if(pairingBusy.value||!lanSync.enabled)return
  pairingBusy.value=true;pairingError.value='';expired.value=false;clearPairingCode();const revision=pairingRevision
  try{const result=await post<Pairing>('/lan-sync/pairing'+(replaceDeviceId?'?replace_device_id='+encodeURIComponent(replaceDeviceId):''));if(revision!==pairingRevision)return;tlsPairing.value=result;pairingTimer=setTimeout(()=>{expired.value=true;clearPairingCode()},Math.max(0,result.expires_at*1000-Date.now()));await renderQr()}catch(cause){if(revision===pairingRevision)pairingError.value=String(cause)}finally{pairingBusy.value=false}
}
async function renderQr(){await nextTick();const canvas=qrCanvas.value;if(!canvas)return;const value=payload();if(!value){canvas.getContext('2d')?.clearRect(0,0,canvas.width,canvas.height);return}try{await QRCode.toCanvas(canvas,value,{scale:5,margin:4,errorCorrectionLevel:'M',color:{dark:'#000000ff',light:'#ffffffff'}})}catch{pairingError.value=t('Could not draw the pairing code. Generate a new one.', '配对码绘制失败，请重新生成')}}
async function openDialog(mode:'connect'|'pair',replaceDeviceId=''){
  dialogMode.value=mode;replacingId.value=replaceDeviceId;notice.value='';pairingError.value='';expired.value=false;expanded.value=false
  await nextTick();if(!dialog.value?.open)dialog.value?.showModal();dialogOpen.value=true
  if(mode==='pair'&&lanSync.enabled&&!tlsPairing.value)await refreshPairingCode(replaceDeviceId)
}
async function copy(value:string,message:string){if(!value)return;try{await navigator.clipboard.writeText(value);notice.value=message}catch{notice.value='';pairingError.value=t('Copy failed. Select the text and copy it manually.', '复制失败，请手动选择并复制')}}
async function revokeAll(){
  if(!lanSync.paired_devices||busy.value)return
  if(!await confirmDialog({title:t('Unpair all devices?','解除全部设备配对'),message:t(`This removes all ${lanSync.paired_devices} paired device(s) and discards unsaved permission changes. Each device will need to scan or enter the passcode again.`, `将解除全部 ${lanSync.paired_devices} 台设备的配对，未保存的权限修改也会放弃。解除后设备需重新扫码或输入口令。`),confirmLabel:t('Unpair all','解除全部配对'),danger:true})){await nextTick();deviceList.value?.focusManagement();return}
  busy.value='revoke';error.value='';notice.value=''
  try{const result=await post<{revoked:number}>('/lan-sync/devices/revoke');clearPairingCode();notice.value=t(`Unpaired ${result.revoked} device(s)`, `已解除 ${result.revoked} 台设备配对`);await refreshLanSync();await deviceList.value?.refresh(0,true)}catch(cause){error.value=String(cause)}finally{busy.value=''}
}
async function deviceChanged(){clearPairingCode();await refreshLanSync()}
onMounted(refreshLanSync)
</script>

<template>
  <div class="page sync-settings-page">
    <SettingsSubpageHeader
      :icon="MonitorSmartphone"
      :title="t('Device sync', '设备同步')"
      :subtitle="t('Sync study data and share question banks with devices on your local network.', '在局域网内同步学习数据，并与手机等设备共享题库。')"
    >
      <template #actions>
        <span class="host-status" :class="{ on: lanSync.listening }"><i aria-hidden="true" />{{ hostState }}</span>
        <button class="icon-button refresh-status-button" type="button" :disabled="loading" :title="t('Refresh sync status', '刷新同步状态')" :aria-label="t('Refresh sync status', '刷新同步状态')" @click="refreshLanSync"><RefreshCw :size="18" :class="{ spinning: loading }" /></button>
        <button class="button" type="button" :disabled="loading" @click="openDialog('pair')"><Plus :size="18" />{{ t('Add device', '添加设备') }}</button>
      </template>
    </SettingsSubpageHeader>

    <p v-if="error" class="warning" role="alert">{{ error }}</p>
    <p v-if="notice && !dialogOpen" class="settings-success" role="status">{{ notice }}</p>

    <section class="card sync-host-bar" aria-labelledby="sync-host-title">
      <div class="host-identity">
        <span class="host-symbol"><Server :size="22" /></span>
        <div>
          <h2 id="sync-host-title">{{ t('LAN sync host', '局域网同步主机') }}</h2>
          <p>{{ t('Last sync', '上次同步') }} · {{ lanSync.last_sync_at ? formatTime(lanSync.last_sync_at) : t('No sync yet', '暂无记录') }}</p>
        </div>
      </div>
      <div class="host-actions">
        <button class="button secondary" type="button" @click="openDialog('connect')"><Link2 :size="17" />{{ t('Connection address & passcode', '连接地址与口令') }}</button>
        <button class="button" type="button" @click="openDialog('pair')"><ScanLine :size="18" />{{ t('Pair with QR', '扫码配对') }}</button>
      </div>
    </section>

    <LanPairedDevices ref="deviceList" :revoking="busy==='revoke'" @changed="deviceChanged" @replace="id=>openDialog('pair',id)" @revoke-all="revokeAll" />
    <LanQuestionBankSharing />

    <dialog ref="dialog" class="sync-host-dialog" :class="{'qr-expanded':expanded}" aria-labelledby="sync-dialog-title" @close="onDialogClose">
      <header class="sync-dialog-heading">
        <div class="sync-dialog-title">
          <span class="sync-dialog-icon" aria-hidden="true"><component :is="dialogMode==='connect'?Link2:ScanLine" :size="18" /></span>
          <h2 id="sync-dialog-title">{{ dialogMode==='connect'?t('Connect to this computer','本机连接'):replacingId?t('Replace a paired device','重装替换配对'):t('Secure HTTPS pairing','HTTPS 安全配对') }}</h2>
        </div>
        <button class="icon-button" type="button" :title="t('Close', '关闭')" :aria-label="t('Close dialog', '关闭弹窗')" @click="closeDialog"><X :size="20" /></button>
      </header>
      <div class="sync-dialog-body">
      <template v-if="dialogMode==='connect'">
        <div class="field">
          <label for="sync-host-address">{{ t('Computer address', '电脑地址') }}</label>
          <select v-if="lanSync.host_urls.length>1" id="sync-host-address" v-model="selectedUrl"><option v-for="url in lanSync.host_urls" :key="url" :value="url">{{ url }}</option></select>
          <code v-if="selectedUrl" class="connection-value">{{ selectedUrl }}</code>
          <p v-else class="host-help">{{ lanSync.listening?t('No LAN IPv4 address was found. Check that this computer is connected to the local network.', '未检测到可用的局域网 IPv4 地址，请确认电脑已连接局域网。'):lanSync.enabled?t('The sync host is not listening. Check the port or generate a new passcode.', '同步主机未监听，请检查同步端口或重新生成口令。'):t('Generate a passcode to turn on LAN sync.', '生成口令后开启局域网同步。') }}</p>
          <button class="button secondary" type="button" :disabled="!selectedUrl" @click="copy(selectedUrl,t('Computer address copied','电脑地址已复制'))"><ClipboardCopy :size="17" />{{ t('Copy address', '复制地址') }}</button>
        </div>
        <div class="field passcode-field">
          <label>{{ t('Sync passcode', '同步口令') }}</label>
          <code class="connection-value passcode" :class="{ placeholder: !lanSync.passcode }">{{ lanSync.passcode || t('Not generated yet', '尚未生成') }}</code>
          <div class="dialog-actions">
            <button class="button secondary" type="button" :disabled="!lanSync.passcode||Boolean(busy)" @click="copy(lanSync.passcode,t('Sync passcode copied','同步口令已复制'))"><ClipboardCopy :size="17" />{{ t('Copy passcode', '复制口令') }}</button>
            <button class="button secondary" type="button" :disabled="Boolean(busy)" @click="generatePasscode">{{ busy==='passcode'?t('Generating…','生成中…'):lanSync.passcode?t('Regenerate','重新生成'):t('Generate passcode','生成口令') }}</button>
          </div>
        </div>
      </template>
      <template v-else>
        <p v-if="replacingId" class="host-help">{{ t(`Replacing device ID · ${replacingId}. The old pairing is removed only after the new device scans successfully.`, `替换设备 ID · ${replacingId}。新设备成功扫码后才解除旧绑定。`) }}</p>
        <div class="pairing-code" :aria-label="t('LAN sync QR code', '局域网同步二维码')">
          <canvas v-show="tlsPairing && !pairingError" ref="qrCanvas" width="380" height="380" role="img" :aria-label="t('Secure pairing QR code', '安全配对二维码')"></canvas>
          <div v-if="!tlsPairing || pairingError" class="qr-placeholder">{{ pairingBusy?t('Generating a secure pairing code…','正在生成安全配对码…'):!lanSync.enabled?t('Sync host is not enabled yet','同步主机尚未开启'):expired?t('Pairing code expired','配对码已过期'):pairingError?t('Pairing code is unavailable','配对码暂不可用'):t('No pairing code yet','尚未生成配对码') }}</div>
        </div>
        <p v-if="tlsPairing" class="pairing-expiry">{{ t('Single use · expires at', '单次有效 · 截止') }} {{ new Date(tlsPairing.expires_at*1000).toLocaleTimeString() }}</p>
        <div class="dialog-actions pairing-actions">
          <button v-if="!lanSync.enabled" class="button" type="button" :disabled="Boolean(busy)" @click="generatePasscode">{{ busy==='passcode'?t('Turning on…','开启中…'):t('Generate passcode & enable','生成口令并开启') }}</button>
          <button v-else class="button secondary" type="button" :disabled="pairingBusy" @click="refreshPairingCode()"><RefreshCw :size="17" />{{ pairingBusy?t('Generating…','生成中…'):tlsPairing?t('Refresh pairing code','刷新配对码'):t('Generate pairing code','生成配对码') }}</button>
          <button v-if="tlsPairing" class="button secondary" type="button" @click="expanded=!expanded"><Minimize2 v-if="expanded" :size="17" /><Maximize2 v-else :size="17" />{{ expanded?t('Restore size','恢复大小'):t('Enlarge QR code','放大二维码') }}</button>
        </div>
      </template>
      <p v-if="pairingError" class="warning" role="alert">{{ pairingError }}</p>
      <p v-if="notice" class="settings-success" role="status">{{ notice }}</p>
      </div>
    </dialog>
  </div>
</template>
