<script setup lang="ts">
import { ArrowRight, BookOpen, Plus, Settings2, Trash2 } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { confirmDialog, promptDialog } from '../platform/dialogs'
import OptionSheet from './OptionSheet.vue'
import { displayBankName } from '../services/displayLabels'
import {
  activateQuestionBankProfile,
  createQuestionBankProfile,
  deleteQuestionBankProfile,
  loadQuestionBankProfiles,
  questionBankProfilesState,
  renameQuestionBankProfile,
} from '../services/questionBankProfiles'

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
    title: `Rename “${profile.name}”`,
    message: ['Enter a new question bank name. Practice history and study data stay unchanged.'],
    confirmLabel: 'Save name',
    input: { label: 'New name', value: profile.name, required: true },
  }))?.trim()
  if (!name || name === profile.name) return
  try {
    await renameQuestionBankProfile(profile.id, name)
    emit('changed')
  } catch (cause) { error.value = String(cause) }
}

async function removeProfile(profile: any) {
  const confirmed = await confirmDialog({
    title: `Move “${profile.name}” to Trash?`,
    message: [
      `${profile.paper_count || 0} papers in this bank will move to Trash too.`,
      'Items stay in Trash for seven days and can be restored during that time.',
    ],
    confirmLabel: 'Move to Trash',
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
      <span v-if="props.showLabel" class="bank-switcher-label">Question bank</span>
      <OptionSheet
        :model-value="questionBankProfilesState.activeId"
        :items="questionBankProfilesState.items.map(profile => ({ value: profile.id, label: displayBankName(profile.name) }))"
        title="Switch question bank"
        :disabled="questionBankProfilesState.loading"
        @update:model-value="activate"
      />
      <button v-if="props.showManagement" class="button ghost compact" type="button" @click="managing = !managing"><Settings2 :size="15" />Manage</button>
      <RouterLink v-if="props.showManagement" class="button ghost compact" to="/trash"><Trash2 :size="15" />Trash</RouterLink>
      <RouterLink v-if="props.showLibraryLink" class="button ghost compact bank-library-link" to="/library"><BookOpen :size="17" />Browse all papers<ArrowRight :size="16" /></RouterLink>
      <slot name="actions" />
    </div>
    <div v-if="managing && props.showManagement" class="bank-manager card">
      <div class="bank-manager-create">
        <input v-model="newName" maxlength="80" placeholder="New question bank name" @keyup.enter="createProfile">
        <button class="button compact" type="button" :disabled="!newName.trim()" @click="createProfile"><Plus :size="15" />Create</button>
      </div>
      <div v-for="profile in questionBankProfilesState.items" :key="profile.id" class="bank-manager-row">
        <span><strong>{{ displayBankName(profile.name) }}</strong><small>{{ profile.paper_count || 0 }} papers · {{ profile.question_count || 0 }} questions</small></span>
        <span class="bank-manager-actions">
          <button class="button ghost compact" type="button" @click="renameProfile(profile)">Rename</button>
          <button class="button ghost danger compact" type="button" @click="removeProfile(profile)">Delete</button>
        </span>
      </div>
      <p v-if="error" class="warning">{{ error }}</p>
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
