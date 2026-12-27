<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { BookOpen, RefreshCw, Save } from 'lucide-vue-next'
import { get, put } from '../api'
import { useUiLanguage } from '../services/uiLanguage'
import { displayBankName } from '../services/displayLabels'

const { t } = useUiLanguage()
const enabled=ref(false), selected=ref<number[]>([]), choices=ref<{id:number;name:string;papers:number}[]>([])
const busy=ref(false), error=ref(''), notice=ref('')
const selectedCount=computed(()=>selected.value.filter(id=>choices.value.some(c=>c.id===id)).length)
function bankName(name: string) { return displayBankName(name) }
async function load(){busy.value=true;error.value='';notice.value='';try{const state=await get<{enabled:boolean;profileIds:number[];choices:typeof choices.value}>('/lan-sync/question-banks/sharing');enabled.value=state.enabled;selected.value=state.profileIds;choices.value=state.choices}catch(cause){error.value=String(cause)}finally{busy.value=false}}
async function save(){busy.value=true;error.value='';notice.value='';try{await put('/lan-sync/question-banks/sharing',{enabled:enabled.value,profile_ids:selected.value});notice.value=enabled.value?t('Shared snapshot published','共享快照已发布'):t('Sharing turned off','共享已关闭')}catch(cause){error.value=String(cause)}finally{busy.value=false}}
onMounted(load)
</script>
<template>
  <section class="card lan-bank-sharing" aria-labelledby="lan-bank-sharing-title" :aria-busy="busy">
    <header class="sharing-heading">
      <span class="sharing-symbol" aria-hidden="true"><BookOpen :size="21" /></span>
      <div class="sharing-title">
        <h2 id="lan-bank-sharing-title">{{ t('LAN question-bank sharing', '局域网题库共享') }}</h2>
        <p>{{ t('Choose which question banks paired devices can browse and download over the local network.', '选择允许已配对设备在局域网内浏览和下载的题库。') }}</p>
      </div>
      <div class="sharing-tools">
        <label class="sharing-toggle"><input v-model="enabled" type="checkbox" :disabled="busy" role="switch"><span>{{ t('Share on LAN', '开放共享') }}</span></label>
        <button class="icon-button" type="button" :disabled="busy" :title="t('Refresh sharing status', '刷新共享状态')" :aria-label="t('Refresh sharing status', '刷新共享状态')" @click="load"><RefreshCw :size="18" :class="{ spinning: busy }" /></button>
      </div>
    </header>
    <fieldset :disabled="busy">
      <legend class="sr-only">{{ t('Shared question banks', '共享范围') }}</legend>
      <div class="bank-grid">
        <label v-for="item in choices" :key="item.id" :class="{selected:selected.includes(item.id)}">
          <input v-model="selected" type="checkbox" :value="item.id">
          <span><strong>{{ bankName(item.name) }}</strong><small>{{ t(`${item.papers} paper${item.papers === 1 ? '' : 's'}`, `${item.papers} 套试卷`) }}</small></span>
        </label>
      </div>
      <p v-if="!choices.length" class="sharing-state">{{ busy ? t('Loading question banks…', '正在读取题库…') : t('No published question banks yet.', '暂无正式题库') }}</p>
    </fieldset>
    <footer>
      <span class="sharing-state" role="status">{{ notice || (enabled ? t(`${selectedCount} question bank${selectedCount === 1 ? '' : 's'} selected · ready to publish`, `待发布共享范围 · 已选 ${selectedCount} 个题库`) : t(`Sharing is off · ${selectedCount} selected`, `共享已关闭 · 已选 ${selectedCount} 个题库`)) }}</span>
      <button class="button" type="button" :disabled="busy || (enabled && !selectedCount)" @click="save"><Save :size="17" />{{ busy ? t('Working…', '处理中…') : enabled ? t('Publish shared snapshot', '发布共享快照') : t('Save as off', '保存关闭状态') }}</button>
    </footer>
    <p v-if="error" class="warning" role="alert">{{ error }}</p>
  </section>
</template>
