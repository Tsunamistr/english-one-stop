<script setup lang="ts">
import { ArrowRight, BookOpen, Plus, Settings2, Trash2 } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { confirmDialog, promptDialog } from '../platform/dialogs'
import OptionSheet from './OptionSheet.vue'
import { displayBankName } from '../services/displayLabels'
import { useUiLanguage } from '../services/uiLanguage'
import {
  activateQuestionBankProfile,
  createQuestionBankProfile,
  deleteQuestionBankProfile,
  loadQuestionBankProfiles,
  questionBankProfilesState,
  renameQuestionBankProfile,
} from '../services/questionBankProfiles'

const { t } = useUiLanguage()
const emit = defineEmits<{ changed: [] }>()
const props = withDefaults(defineProps<{ showLibraryLink?: boolean; showLabel?: boolean; showManagement?: boolean }>(), { showLibraryLink: false, showLabel: false, showManagement: true })
const managing = ref(false)
const newName = ref('')
const error = ref('')

onMounted(() => {
  if (!questionBankProfilesState.items.length) void loadQuestionBankProfiles()
})

async function activate(id: string | number) {
  const numericId = Number(id)
  if (!numericId || numericId === questionBankProfilesState.activeId) return
  try {
    await activateQuestionBankProfile(numericId)
    emit('changed')
  } catch (cause) { error.value = String(cause) }
}

async function createProfile() {
  const name = newName.value.trim()
  if (!name) return
  try {
    await createQuestionBankProfile(name)
    newName.value = ''
  } catch (cause) { error.value = String(cause) }
}

async function renameProfile(profile: any) {
  const name = (await promptDialog({
    title: t(`Rename “${displayBankName(profile.name)}”`, `重命名“${profile.name}”`),
    message: [t('Enter a new question bank name. Practice history and study data stay unchanged.', '输入新的题库配置名称；练习记录和学习数据保持不变。')],
    confirmLabel: t('Save name', '保存名称'),
    input: { label: t('New name', '新名称'), value: profile.name, required: true },
  }))?.trim()
  if (!name || name === profile.name) return
  try {
    await renameQuestionBankProfile(profile.id, name)
    emit('changed')
  } catch (cause) { error.value = String(cause) }
}

async function removeProfile(profile: any) {
  const confirmed = await confirmDialog({
    title: t(`Move “${displayBankName(profile.name)}” to Trash?`, `将“${profile.name}”移入回收站？`),
    message: [
      t(`${profile.paper_count || 0} papers in this bank will move to Trash too.`, `该配置中现有 ${profile.paper_count || 0} 套试卷将一并移入回收站。`),
      t('Items stay in Trash for seven days and can be restored during that time.', '内容将在回收站保留七天，期间可以恢复。'),
    ],
    confirmLabel: t('Move to Trash', '移入回收站'),
    danger: true,
  })
  if (!confirmed) return
  try {
    await deleteQuestionBankProfile(profile.id)
    emit('changed')
  } catch (cause) { error.value = String(cause) }
}
</script>

<template>
  <div class="bank-switcher">
    <div class="bank-switcher-main">
      <span v-if="props.showLabel" class="bank-switcher-label">{{ t('Question bank', '当前题库') }}</span>
      <OptionSheet
        :model-value="questionBankProfilesState.activeId"
        :items="questionBankProfilesState.items.map(profile => ({ value: profile.id, label: displayBankName(profile.name) }))"
        :title="t('Switch question bank', '切换当前题库配置')"
        :disabled="questionBankProfilesState.loading"
        @update:model-value="activate"
      />
      <div v-if="props.showManagement" class="bank-manage-anchor">
        <button class="button ghost compact" type="button" :aria-expanded="managing" @click="managing = !managing"><Settings2 :size="15" />{{ t('Manage', '管理') }}</button>
        <div v-if="managing" class="bank-manager card">
          <div class="bank-manager-create">
            <input v-model="newName" maxlength="80" :placeholder="t('New question bank name', '新题库配置名称')" @keyup.enter="createProfile">
            <button class="button compact bank-manager-create-button" type="button" :disabled="!newName.trim()" @click="createProfile"><Plus :size="14" />{{ t('Create', '新建') }}</button>
          </div>
          <div v-for="profile in questionBankProfilesState.items" :key="profile.id" class="bank-manager-row">
            <span><strong>{{ displayBankName(profile.name) }}</strong><small>{{ profile.paper_count || 0 }} {{ t('papers', '套试卷') }} · {{ profile.question_count || 0 }} {{ t('questions', '题') }}</small></span>
            <span class="bank-manager-actions">
              <button class="button ghost compact" type="button" @click="renameProfile(profile)">{{ t('Rename', '重命名') }}</button>
              <button class="button ghost danger compact" type="button" @click="removeProfile(profile)">{{ t('Delete', '删除') }}</button>
            </span>
          </div>
          <p v-if="error" class="warning">{{ error }}</p>
        </div>
      </div>
      <RouterLink v-if="props.showManagement" class="button ghost compact" to="/trash"><Trash2 :size="15" />{{ t('Trash', '回收站') }}</RouterLink>
      <RouterLink v-if="props.showLibraryLink" class="button ghost compact bank-library-link" to="/library"><BookOpen :size="17" />{{ t('Browse all papers', '查看全部题库') }}<ArrowRight :size="16" /></RouterLink>
      <slot name="actions" />
    </div>
  </div>
</template>

<style scoped>
.bank-switcher-label {
  flex: none;
  color: var(--muted);
  font-family: var(--font-ui);
  font-size: .8rem;
  font-weight: 550;
  letter-spacing: .01em;
  white-space: nowrap;
}
</style>
